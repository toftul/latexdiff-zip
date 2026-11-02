"""Tests for the web app's usage statistics (webapp/stats.py).

No Flask, no LaTeX; instant:

    python3 tests/test_stats.py

Three things are pinned here:

* the drift guard: every failure/fallback tag matches a line the engine can
  really print. The tags come from matching the engine's log text, so a
  reworded message in latexdiff-zip.py would otherwise turn into "other"
  without anyone noticing;
* privacy: a row has exactly the agreed fields, so a file name or an IP cannot
  slip in by accident;
* the totals and the exact text the /stats page prints.
"""

import ast
import json
import os
import re
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = os.path.join(ROOT, "latexdiff-zip.py")
sys.path.insert(0, os.path.join(ROOT, "webapp"))

import stats  # noqa: E402

MiB = 1024 * 1024

# One line per tag, written as the engine prints it (paths and ids made up).
EXAMPLES = {
    "no-main": "error: no .tex file with \\documentclass found in /tmp/ldz/new",
    "multiple-mains": "error: multiple candidate main .tex files in /tmp/ldz/new:",
    "main-not-found": "error: paper.tex not found in old project root (/tmp/ldz/old)",
    "not-main": "error: notes.tex has no \\documentclass line, so it is not a main file",
    "arxiv-download": "error: could not download https://arxiv.org/e-print/2401.12345v1",
    "arxiv-pdf-only": "error: arXiv:2401.12345v1 has no LaTeX source (pdf-only submission)",
    "arxiv-format": "error: unrecognised e-print format for arXiv:2401.12345v1",
    "unsupported-archive": "error: unsupported archive type: /tmp/paper.rar",
    "missing-tool": "error: missing dependency: latexpand",
    "latexdiff-failed": "latexdiff failed (status 255). Log:",
    "pdf-failed": "error: PDF build failed. Tail of diff.log:",
    "bib-retry": "warning: build failed with expanded bibliographies; retrying without them",
    "figmarkup-retry": "warning: build failed with deleted-figure markup; retrying without it",
    "no-bbl": "warning: could not generate a .bbl; bibliography changes will not show "
              "in the diff",
    "missing-files": "warning: the document uses files that are missing: fig1, refs.bib",
    "appendix-png": "warning: figure appendix fell back to the 'png' style",
    "appendix-minimal": "warning: figure appendix fell back to the 'minimal' style",
    "no-appendix": "warning: could not typeset the figure comparisons; the PDF has none",
}


def _render(node):
    """A regex for the strings a warn()/die() argument can produce, or None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return re.escape(node.value)
    if isinstance(node, ast.JoinedStr):
        return "".join(re.escape(v.value) if isinstance(v, ast.Constant) else ".+?"
                       for v in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return (_render(node.left) or ".+?") + (_render(node.right) or ".+?")
    return None                     # warn(msg), warn(line): not a message of its own


def _engine_tree():
    with open(ENGINE, encoding="utf-8") as f:
        return ast.parse(f.read())


def engine_messages():
    """Every message the engine prints through warn() or die(), as regexes."""
    out = []
    for node in ast.walk(_engine_tree()):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id in ("warn", "die") and node.args):
            rx = _render(node.args[0])
            if rx:
                out.append(re.compile(rx, re.S))
    return out


def engine_constant(name):
    for node in ast.walk(_engine_tree()):
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"{name} not found in the engine")


class DriftGuardTest(unittest.TestCase):
    def test_every_tag_has_an_example(self):
        tags = {t for t, _l, _r in stats.FAILURES + stats.FALLBACKS}
        self.assertEqual(tags, set(EXAMPLES))

    def test_each_example_is_a_line_the_engine_prints(self):
        """Fails when an engine message is reworded: update the tag with it."""
        messages = engine_messages()
        self.assertGreater(len(messages), 20)
        for tag, line in EXAMPLES.items():
            with self.subTest(tag=tag):
                self.assertTrue(any(m.fullmatch(line) for m in messages),
                                f"no warn()/die() in the engine prints: {line}")

    def test_each_example_gets_exactly_its_own_tag(self):
        for tag, line in EXAMPLES.items():
            log = f"stage: unpacking...\n{line}\nmore output\n"
            with self.subTest(tag=tag):
                self.assertEqual(stats.log_tags(log), [tag])

    def test_appendix_levels_exist(self):
        """The engine prints the level name; the tags assume these two."""
        levels = engine_constant("APPENDIX_LEVELS")
        self.assertIn("png", levels)
        self.assertIn("minimal", levels)

    def test_tags_need_the_start_of_a_line(self):
        """A message quoted inside a TeX log line is not the engine's verdict."""
        self.assertEqual(stats.log_tags("l.12 % error: PDF build failed. oops"), [])


class RowTest(unittest.TestCase):
    def test_pick_row_has_only_the_agreed_fields(self):
        row = stats.pick_row(input="zip", size=10, outcome="staged", mains="1",
                             country="DE", upload="a" * 32)
        self.assertEqual(set(row), {"event", "t", "input", "size", "outcome", "reason",
                                    "mains", "country", "upload"})

    def test_build_row_has_only_the_agreed_fields(self):
        row = stats.build_row(inputs=["zip", "arxiv"], sizes=[10, None],
                              style="UNDERLINE", figures=True, footer=True,
                              main_by_hand=False, country=None, uploads=["a" * 32, None])
        row = stats.finish_build(row, "DONE", "", 12.345)
        self.assertEqual(set(row), {"event", "t", "inputs", "sizes", "style", "figures",
                                    "footer", "main_by_hand", "country", "uploads",
                                    "result", "seconds", "tags"})
        self.assertEqual(row["seconds"], 12.3)
        self.assertRegex(row["t"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_input_kind(self):
        self.assertEqual(stats.input_kind(".zip"), "zip")
        self.assertEqual(stats.input_kind(".tex"), "tex")
        for ext in (".tar", ".tar.gz", ".tgz", ".tar.bz2", ".txz"):
            self.assertEqual(stats.input_kind(ext), "tar")
        self.assertIsNone(stats.input_kind(""))

    def test_country_takes_only_a_code(self):
        self.assertEqual(stats.country("de"), "DE")
        self.assertEqual(stats.country("T1"), "T1")
        for bad in (None, "", "XX", "Germany", "D1", "<b>"):
            self.assertIsNone(stats.country(bad), bad)

    def test_mains_found(self):
        self.assertEqual([stats.mains_found(["a"] * n) for n in range(4)],
                         ["0", "1", "2+", "2+"])

    def test_result(self):
        self.assertEqual(stats.build_result("DONE", ""), "done")
        self.assertEqual(stats.build_result("FAIL", "error: PDF build failed."), "failed")
        self.assertEqual(stats.build_result("FAIL", "\n!! build timed out after 300s\n"),
                         "timeout")


class RecordTest(unittest.TestCase):
    def setUp(self):
        self.saved = os.environ.pop("LDZ_STATS_DIR", None)
        self.dir = tempfile.mkdtemp(prefix="ldz-test-stats-")

    def tearDown(self):
        os.environ.pop("LDZ_STATS_DIR", None)
        if self.saved is not None:
            os.environ["LDZ_STATS_DIR"] = self.saved

    def test_off_without_the_variable(self):
        self.assertFalse(stats.enabled())
        stats.record({"event": "pick"})
        self.assertEqual(os.listdir(self.dir), [])

    def test_appends_one_line_per_event(self):
        os.environ["LDZ_STATS_DIR"] = os.path.join(self.dir, "new")  # made on demand
        stats.record({"event": "pick", "t": "2026-11-03T00:00:00Z"})
        stats.record({"event": "build", "t": "2026-11-03T00:00:01Z"})
        with open(stats.stats_path()) as f:
            lines = f.read().splitlines()
        self.assertEqual([json.loads(x)["event"] for x in lines], ["pick", "build"])

    def test_a_write_error_never_raises(self):
        blocker = os.path.join(self.dir, "a-file")
        open(blocker, "w").close()
        os.environ["LDZ_STATS_DIR"] = blocker          # not a folder
        stats.record({"event": "pick"})                # logs, does not raise

    def test_reading_skips_a_cut_line(self):
        path = os.path.join(self.dir, "stats.jsonl")
        with open(path, "w") as f:
            f.write('{"event":"pick"}\n{"event":"bui\n[1,2]\n{"event":"build"}\n')
        self.assertEqual([r["event"] for r in stats.read_rows(path)], ["pick", "build"])


def _pick(t, upload, size, input="zip", outcome="staged", country="DE"):
    return {"event": "pick", "t": t, "input": input, "size": size, "outcome": outcome,
            "reason": None if outcome == "staged" else "no-documentclass",
            "mains": "1", "country": country, "upload": upload}


def _build(t, result, inputs, style, figures, footer, by_hand, country, uploads,
           seconds, tags):
    return {"event": "build", "t": t, "inputs": inputs, "sizes": [None, None],
            "style": style, "figures": figures, "footer": footer,
            "main_by_hand": by_hand, "country": country, "uploads": uploads,
            "result": result, "seconds": seconds, "tags": tags}


A, B, C = "a" * 32, "b" * 32, "c" * 32
ROWS = [
    _pick("2026-11-01T09:00:00Z", A, 2 * MiB),
    _pick("2026-11-01T09:01:00Z", B, 6 * MiB),
    _pick("2026-11-02T09:00:00Z", C, 10 * 1024, input="tex"),        # never built
    _pick("2026-11-02T09:05:00Z", None, 500, input="tex", outcome="rejected"),
    _build("2026-11-01T09:02:00Z", "done", ["zip", "zip"], "UNDERLINE", True, True,
           False, "DE", [A, B], 40.0, ["missing-files"]),
    _build("2026-11-02T10:00:00Z", "done", ["arxiv", "arxiv"], "CFONT", False, True,
           True, "US", [None, None], 60.0, []),
    _build("2026-11-02T11:00:00Z", "failed", ["arxiv", "zip"], "UNDERLINE", True, False,
           False, None, [None, A], 5.0, ["bib-retry", "pdf-failed"]),
    _build("2026-11-03T08:00:00Z", "timeout", ["zip", "zip"], "UNDERLINE", True, True,
           False, "DE", [A, B], 600.0, []),
]


class SummaryTest(unittest.TestCase):
    def test_totals(self):
        s = stats.summarize(ROWS)
        self.assertEqual(s["since"], "2026-11-01")
        self.assertEqual((s["builds"], s["done"]), (4, 2))
        self.assertEqual(s["median_seconds"], 50.0)          # done builds only
        self.assertEqual(s["inputs"], [["zip", 5], ["arxiv", 3]])
        self.assertEqual(s["upload_median_bytes"], 2 * MiB)  # staged picks only
        self.assertEqual((s["picks"], s["picks_built"], s["picks_rejected"]), (3, 2, 1))
        # One reason per failed build: the first failure tag, not the fallback.
        self.assertEqual(s["failures"], [["pdf-failed", 1], ["timeout", 1]])
        self.assertEqual(s["fallbacks"], [["bib-retry", 1], ["missing-files", 1]])
        self.assertEqual(s["countries"], [["DE", 2], ["US", 1], ["unknown", 1]])

    def test_the_page_text(self):
        s = stats.summarize(ROWS)
        self.assertEqual(stats.since_text(s), "since 1 Nov 2026")
        self.assertEqual(stats.page_items(s), [
            ("total builds", "4 (50% success)"),
            ("median build time", "50 s"),
            ("inputs", "zip 62% · arXiv 38%"),
            ("diff styles", "UNDERLINE 75% · CFONT 25%"),
            ("figures embedded", "75% yes / 25% no"),
            ("credit footer kept", "75% yes / 25% no"),
            ("main file picked by hand", "25% of builds"),
            ("upload sizes", "median 2.0 MB"),
            ("files picked", "3 (67% built)"),
            ("why builds failed", "PDF build failed 1 · timed out 1"),
            ("fallbacks used", "bibliography retry 1 · missing files 1"),
            ("countries", "Germany 50% · United States 25% · unknown 25%"),
        ])

    def test_a_failure_with_no_known_line_is_other(self):
        rows = [_build("2026-11-03T08:00:00Z", "failed", ["zip", "zip"], "BOLD", True,
                       True, False, None, [None, None], 3.0, ["no-bbl"])]
        self.assertEqual(stats.summarize(rows)["failures"], [["other", 1]])

    def test_no_failures_reads_none(self):
        rows = [r for r in ROWS if r.get("result") in (None, "done")]
        items = dict(stats.page_items(stats.summarize(rows)))
        self.assertEqual(items["why builds failed"], "none")

    def test_empty(self):
        s = stats.summarize([])
        self.assertEqual((stats.since_text(s), stats.page_items(s)), ("", []))

    def test_picks_but_no_builds_yet(self):
        items = stats.page_items(stats.summarize(ROWS[:4]))
        self.assertEqual([label for label, _v in items],
                         ["total builds", "upload sizes", "files picked"])
        self.assertEqual(items[0][1], "0")

    def test_countries_beyond_the_top_ten_are_other(self):
        codes = ["DE", "US", "FR", "GB", "JP", "CN", "IN", "BR", "IT", "ES", "NL", "SE"]
        rows = []
        for i, code in enumerate(codes):
            for _ in range(len(codes) - i):              # DE 12, US 11, ... SE 1
                rows.append(_build("2026-11-03T08:00:00Z", "done", ["zip", "zip"],
                                   "BOLD", True, True, False, code, [None, None], 1.0, []))
        top = stats.summarize(rows)["countries"]
        self.assertEqual([c for c, _n in top], codes[:10] + ["other"])
        self.assertEqual(top[-1], ["other", 3])           # NL 2 + SE 1

    def test_summary_is_json(self):
        json.dumps(stats.summarize(ROWS))


class FormatTest(unittest.TestCase):
    def test_pct_never_rounds_to_all_or_none(self):
        self.assertEqual(stats.pct(0, 5), "0%")
        self.assertEqual(stats.pct(5, 5), "100%")
        self.assertEqual(stats.pct(1, 3), "33%")
        self.assertEqual(stats.pct(1, 1000), "<1%")
        self.assertEqual(stats.pct(999, 1000), ">99%")
        self.assertEqual(stats.pct(1, 0), "0%")

    def test_duration(self):
        self.assertEqual(stats.duration(48.4), "48 s")
        self.assertEqual(stats.duration(125), "2 min 5 s")
        self.assertEqual(stats.duration(120), "2 min")

    def test_size(self):
        self.assertEqual(stats.size(500), "1 KB")
        self.assertEqual(stats.size(10 * 1024), "10 KB")
        self.assertEqual(stats.size(int(7.3 * MiB)), "7.3 MB")
        self.assertEqual(stats.size(15 * MiB), "15 MB")


if __name__ == "__main__":
    unittest.main(verbosity=2)
