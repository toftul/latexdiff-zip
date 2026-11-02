"""Usage statistics for the web app: one JSON line per event, totals on /stats.

Off unless LDZ_STATS_DIR names a folder. Then every file pick (POST /inspect)
and every finished build appends one line to LDZ_STATS_DIR/stats.jsonl, kept
forever, and /stats shows the totals. The folder has to be a volume, or a
container restart loses the history.

What a row holds is listed in pick_row() and build_row(). What it never holds:
IPs or anything derived from them, file names, arXiv ids, .tex names, or any
text from the build log -- the log is reduced to the fixed tags in FAILURES
and FALLBACKS. The page and /stats.json show totals only, never rows.

A build learns why it failed or fell back by matching the engine's own
`error:`/`warning:` lines, not from a summary the engine writes, so the engine
stays untouched. tests/test_stats.py checks every pattern against the
engine's real message strings: a reworded message fails the test instead of
quietly turning into "other".

Pure stdlib and no Flask, so the tests import it directly.
"""

import json
import os
import re
import statistics
import sys
import threading
import time
from collections import Counter
from datetime import datetime, timezone

import countries

FILE_NAME = "stats.jsonl"

# Why a build failed: the first of these its log contains. Labels are what the
# page prints. A failed build matching none of them counts as "other".
FAILURES = [
    ("no-main", "no main file",
     r"^error: no \.tex file with \\documentclass found in "),
    ("multiple-mains", "several main files",
     r"^error: multiple candidate main \.tex files in "),
    ("main-not-found", "main file not found",
     r"^error: .+ not found in (old|new) project root "),
    ("not-main", "not a main file",
     r"^error: .+ has no \\documentclass line, so it is not a main file"),
    ("arxiv-download", "arXiv download failed",
     r"^error: could not download https://arxiv\.org/e-print/"),
    ("arxiv-pdf-only", "arXiv: PDF only",
     r"^error: arXiv:\S+ has no LaTeX source \(pdf-only submission\)"),
    ("arxiv-format", "arXiv: unknown format",
     r"^error: unrecognised e-print format for arXiv:"),
    ("unsupported-archive", "unsupported archive",
     r"^error: unsupported archive type: "),
    ("missing-tool", "missing tool",
     r"^error: missing dependency: "),
    ("latexdiff-failed", "latexdiff failed",
     r"^latexdiff failed \(status "),
    ("pdf-failed", "PDF build failed",
     r"^error: PDF build failed\."),
]

# What the engine had to give up on to finish: counted over all builds.
FALLBACKS = [
    ("bib-retry", "bibliography retry",
     r"^warning: build failed with expanded bibliographies; retrying without them"),
    ("figmarkup-retry", "figure markup retry",
     r"^warning: build failed with deleted-figure markup; retrying without it"),
    ("no-bbl", "no .bbl",
     r"^warning: could not generate a \.bbl; "),
    ("missing-files", "missing files",
     r"^warning: the document uses files that are missing: "),
    ("appendix-png", "figures as PNG",
     r"^warning: figure appendix fell back to the 'png' style"),
    ("appendix-minimal", "plain figure appendix",
     r"^warning: figure appendix fell back to the 'minimal' style"),
    ("no-appendix", "no figure appendix",
     r"^warning: could not typeset the figure comparisons; "),
]

_PATTERNS = [(tag, re.compile(rx, re.M)) for tag, _label, rx in FAILURES + FALLBACKS]
_FAILURE_TAGS = [tag for tag, _label, _rx in FAILURES]
_FALLBACK_TAGS = {tag for tag, _label, _rx in FALLBACKS}
FAILURE_LABELS = {tag: label for tag, label, _rx in FAILURES}
FAILURE_LABELS.update({"timeout": "timed out", "other": "other"})
FALLBACK_LABELS = {tag: label for tag, label, _rx in FALLBACKS}

# app._build writes this line when its watchdog kills a build.
TIMEOUT_MARK = "!! build timed out after "

INPUT_NAMES = {"zip": "zip", "tar": "tar", "tex": "tex", "arxiv": "arXiv"}
TOP_COUNTRIES = 10

_lock = threading.Lock()
_COUNTRY_RE = re.compile(r"[A-Z]{2}|T1")


# ---- recording ------------------------------------------------------------

def stats_path():
    """The JSONL file, or "" when stats are off (LDZ_STATS_DIR unset)."""
    d = os.environ.get("LDZ_STATS_DIR", "").strip()
    return os.path.join(d, FILE_NAME) if d else ""


def enabled():
    return bool(stats_path())


def utc_stamp(t=None):
    t = time.time() if t is None else t
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def record(row):
    """Append one event. Never raises: stats must not cost anyone their diff."""
    path = stats_path()
    if not path:
        return
    try:
        line = json.dumps(row, separators=(",", ":"), sort_keys=True) + "\n"
        with _lock:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write(line)
    except Exception as exc:
        print(f"[latexdiff-zip-web] stats: cannot record an event: {exc!r}",
              file=sys.stderr, flush=True)


def input_kind(ext):
    """zip / tar / tex for an upload suffix (app.UPLOAD_EXTS), None if unknown."""
    if not ext:
        return None
    if ext == ".zip":
        return "zip"
    if ext == ".tex":
        return "tex"
    return "tar"


def country(header):
    """The CF-IPCountry code, or None when absent or unknown ("XX")."""
    code = (header or "").strip().upper()
    return code if _COUNTRY_RE.fullmatch(code) and code != "XX" else None


def pick_row(*, input, size, outcome, reason=None, mains=None, country=None,
             upload=None):
    """One file pick. outcome is "staged" or "rejected"; reason is "type" or
    "no-documentclass" for a rejection; mains is "0" / "1" / "2+" (the main
    .tex files found in an archive) or None for a single .tex."""
    return {"event": "pick", "t": utc_stamp(), "input": input, "size": size,
            "outcome": outcome, "reason": reason, "mains": mains,
            "country": country, "upload": upload}


def mains_found(candidates):
    n = len(candidates)
    return "2+" if n >= 2 else str(n)


def build_row(*, inputs, sizes, style, figures, footer, main_by_hand, country,
              uploads):
    """A build as it starts. finish_build() adds result, seconds and tags.

    inputs/sizes/uploads are [OLD, NEW]: the kind of each side, its size in
    bytes (None for arXiv), and the staged upload id it came from (None if it
    was not staged), which is what links picks to builds."""
    return {"event": "build", "t": utc_stamp(), "inputs": list(inputs),
            "sizes": list(sizes), "style": style, "figures": bool(figures),
            "footer": bool(footer), "main_by_hand": bool(main_by_hand),
            "country": country, "uploads": list(uploads)}


def log_tags(text):
    """The fixed tags for the engine's failure and fallback lines in a log."""
    return [tag for tag, rx in _PATTERNS if rx.search(text or "")]


def build_result(status, log_text):
    """done / failed / timeout, from the job's DONE/FAIL status and its log."""
    if status == "DONE":
        return "done"
    return "timeout" if TIMEOUT_MARK in (log_text or "") else "failed"


def finish_build(row, status, log_text, seconds):
    return dict(row, result=build_result(status, log_text),
                seconds=round(seconds, 1), tags=log_tags(log_text))


# ---- reading --------------------------------------------------------------

def read_rows(path=None):
    path = path or stats_path()
    rows = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue          # a line cut short by a crash mid-write
                if isinstance(row, dict):
                    rows.append(row)
    except OSError:
        pass
    return rows


def _yes_no(values):
    values = list(values)
    yes = sum(1 for v in values if v)
    return {"yes": yes, "no": len(values) - yes}


def _median(values):
    values = [v for v in values if isinstance(v, (int, float))]
    return statistics.median(values) if values else None


def _ranked(counter):
    """[name, count] pairs, largest first, ties by name, zeros dropped."""
    return [[k, n] for k, n in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))
            if n > 0]


def summarize(rows):
    """Totals for the page and /stats.json: counts only, never a row.

    Countries are cut to the top TOP_COUNTRIES, with the rest as "other", in
    the JSON as on the page."""
    builds = [r for r in rows if r.get("event") == "build"]
    picks = [r for r in rows if r.get("event") == "pick"]
    staged = [p for p in picks if p.get("outcome") == "staged"]
    done = [b for b in builds if b.get("result") == "done"]
    used = {u for b in builds for u in (b.get("uploads") or []) if u}

    failures = Counter()
    for b in builds:
        result = b.get("result")
        if result == "done":
            continue
        if result == "timeout":
            failures["timeout"] += 1
            continue
        tags = b.get("tags") or []
        failures[next((t for t in _FAILURE_TAGS if t in tags), "other")] += 1

    fallbacks = Counter(t for b in builds for t in (b.get("tags") or [])
                        if t in _FALLBACK_TAGS)

    places = Counter(b.get("country") or "unknown" for b in builds)
    unknown = places.pop("unknown", 0)
    ranked = _ranked(places)
    top = ranked[:TOP_COUNTRIES]
    other = sum(n for _k, n in ranked[TOP_COUNTRIES:])
    if other:
        top.append(["other", other])
    if unknown:
        top.append(["unknown", unknown])

    stamps = [r["t"] for r in rows if isinstance(r.get("t"), str)]
    return {
        "since": min(stamps)[:10] if stamps else None,
        "builds": len(builds),
        "done": len(done),
        "median_seconds": _median(b.get("seconds") for b in done),
        "inputs": _ranked(Counter(k for b in builds for k in (b.get("inputs") or [])
                                  if k)),
        "styles": _ranked(Counter(b.get("style") for b in builds if b.get("style"))),
        "figures_embedded": _yes_no(b.get("figures") for b in builds),
        "footer_kept": _yes_no(b.get("footer") for b in builds),
        "main_by_hand": _yes_no(b.get("main_by_hand") for b in builds),
        "upload_median_bytes": _median(p.get("size") for p in staged),
        "picks": len(staged),
        "picks_built": sum(1 for p in staged if p.get("upload") in used),
        "picks_rejected": len(picks) - len(staged),
        "failures": _ranked(failures),
        "fallbacks": _ranked(fallbacks),
        "countries": top,
    }


# ---- the page -------------------------------------------------------------

def pct(n, total):
    """A whole percent that never claims all or none when that is not true."""
    if not total or not n:
        return "0%"
    if n >= total:
        return "100%"
    p = 100 * n / total
    if p < 1:
        return "<1%"
    if p > 99:
        return ">99%"
    return f"{round(p)}%"


def duration(seconds):
    s = round(seconds)
    if s < 60:
        return f"{s} s"
    m, s = divmod(s, 60)
    return f"{m} min {s} s" if s else f"{m} min"


def size(n):
    kb = n / 1024
    if kb < 1024:
        return f"{max(1, round(kb))} KB"
    mb = kb / 1024
    return f"{mb:.1f} MB" if mb < 10 else f"{round(mb)} MB"


def since_text(summary):
    day = summary.get("since")
    if not day:
        return ""
    d = datetime.strptime(day, "%Y-%m-%d")
    return f"since {d.day} {d:%b %Y}"


def _shares(pairs, total, name=lambda k: k):
    return " · ".join(f"{name(k)} {pct(n, total)}" for k, n in pairs)


def _counts(pairs, labels):
    return " · ".join(f"{labels.get(k, k)} {n:,}" for k, n in pairs)


def _yes_no_text(d):
    total = d["yes"] + d["no"]
    return f"{pct(d['yes'], total)} yes / {pct(d['no'], total)} no"


def _place(code):
    return code if code in ("other", "unknown") else countries.name(code)


def page_items(s):
    """(label, value) pairs for /stats, in the page's order; [] when empty."""
    if not s.get("since"):
        return []
    n = s["builds"]
    items = [("total builds",
              f"{n:,} ({pct(s['done'], n)} success)" if n else "0")]
    if n:
        if s["median_seconds"] is not None:
            items.append(("median build time", duration(s["median_seconds"])))
        sides = sum(c for _k, c in s["inputs"])
        items += [
            ("inputs", _shares(s["inputs"], sides, lambda k: INPUT_NAMES.get(k, k))),
            ("diff styles", _shares(s["styles"], n)),
            ("figures embedded", _yes_no_text(s["figures_embedded"])),
            ("credit footer kept", _yes_no_text(s["footer_kept"])),
            ("main file picked by hand",
             f"{pct(s['main_by_hand']['yes'], n)} of builds"),
        ]
    if s["upload_median_bytes"] is not None:
        items.append(("upload sizes", f"median {size(s['upload_median_bytes'])}"))
    if s["picks"]:
        items.append(("files picked",
                      f"{s['picks']:,} ({pct(s['picks_built'], s['picks'])} built)"))
    if n:
        items += [
            ("why builds failed", _counts(s["failures"], FAILURE_LABELS) or "none"),
            ("fallbacks used", _counts(s["fallbacks"], FALLBACK_LABELS) or "none"),
            ("countries", _shares(s["countries"], n, _place)),
        ]
    return items
