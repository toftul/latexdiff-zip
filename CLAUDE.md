# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A tool that produces a `latexdiff` track-changes PDF between two LaTeX project archives
(typically Overleaf history `.zip` exports or arXiv `.tar.gz` source downloads), including
side-by-side OLD/NEW comparisons of any changed figures. Each side may be a `.zip` or a tar
archive (`.tar`, `.tar.gz`/`.tgz`, `.tar.bz2`/`.tbz2`, `.tar.xz`/`.txz`), dispatched on the
filename extension, and the two sides may differ. A side may also be a main `.tex` file (its
folder is the project) or a project folder, or an arXiv id or URL (`normalize_arxiv`
recognises it; `fetch_arxiv` downloads `arxiv.org/e-print/<id>` and handles all three e-print
shapes: tarball, gzipped single `.tex`, and pdf-only which errors).
It is delivered at three layers, each wrapping the one below:

1. **`latexdiff-zip.py`** — the engine. A single self-contained, **stdlib-only** Python
   program (unpacks archives with `zipfile`/`tarfile`, fetches arXiv over HTTPS with
   `urllib`); everything else just packages or invokes it. (It was originally a bash script,
   `latexdiff-zip.sh`, removed once the port reached parity; the `v1-bash` tag preserves it.)
2. **`Containerfile`** + **`latexdiff-zip-podman.sh`** — bundle all dependencies so the
   engine runs anywhere via Podman. The `Containerfile` COPYs `latexdiff-zip.py` to
   `/usr/local/bin/latexdiff-zip`.
3. **`Containerfile.web`** + **`webapp/`** + **`latexdiff-zip-web.sh`** — a drag-and-drop
   web UI whose backend shells out to the CLI inside the container. `webapp/app.py` imports
   `normalize_arxiv` from the engine (one implementation, no mirrored copy).

## Commands

```sh
# Run the engine directly (needs host deps: python3, latexdiff, latexpand,
# pdflatex, bibtex/biber, + optional: ImageMagick, pdfunite/gs)
./latexdiff-zip.py [-m old-main.tex] [-M new-main.tex] [-o out.pdf] [-t TYPE] [-F] [-L] [-c DIR] OLD NEW

# Containerized CLI (builds image on first use; --build forces rebuild)
./latexdiff-zip-podman.sh old.zip new.zip

# Web UI (builds both images on first use; serves on :8080)
./latexdiff-zip-web.sh [PORT]
./latexdiff-zip-web.sh --build      # force rebuild after editing script/app

# Syntax sanity checks
python3 -m py_compile latexdiff-zip.py  # engine syntax
python3 -m py_compile webapp/*.py      # web app syntax

# Figure-appendix helpers (page size, side-by-side vs stacked, labels, escaping,
# document order, the generated LaTeX). No LaTeX, no ImageMagick; instant.
python3 tests/test_figpage.py

# Version: -V, the first log line, CHANGELOG.md and the web footer all agree
# with the engine's __version__. Instant.
python3 tests/test_version.py

# Input planning (what each OLD/NEW argument is, which files a folder input
# copies, the 150 MB cap) and the missing-files scan of the build log. Instant.
python3 tests/test_inputs.py

# Web-only unit tests for the main-.tex scan (no Flask, no LaTeX, ~1s). Includes
# the drift guard tying webapp/mains.py to the engine's detect_main.
python3 tests/test_mains.py

# Web backend: every build ends in a DONE/FAIL status (so the SSE stream can't
# leave the page spinning), plus the staged-upload contract POST /jobs resolves
# its two sides from. Flask is stubbed; instant.
python3 tests/test_webjob.py

# Web usage stats: the failure/fallback tags against every message the engine
# can print (drift guard), the fields a row may hold, the totals, the page text.
python3 tests/test_stats.py

# Behaviour oracle: runs the engine over tests/cases/ fixtures and asserts on
# the observable contract (exit code, stage/warning log lines, PDF page count,
# pdftotext probes). Runs latexdiff-zip.py by default; LDZ_SCRIPT can point it
# at any other engine build.
python3 tests/test_parity.py            # full offline suite (real pdflatex builds)
python3 tests/test_parity.py -k fast    # fast CLI-contract cases only, no LaTeX
LDZ_NETWORK=1 python3 tests/test_parity.py       # + real arXiv-fetch cases
```

`test_for_diff_old.zip`/`test_for_diff_new.zip` in the repo root are real sample fixtures —
use them to smoke-test changes end-to-end. `examples/make-example.sh` regenerates
`examples/diff_example.png` (plain white, the landing page) and
`examples/diff_example_readme.png` (grey canvas, the README) from
`tests/cases/dirac-diff` with the working-tree engine — rerun it after changing the appendix
design. See `tests/README.md` for the oracle's cases and
knobs.

### Versions and the changelog

SemVer, with **one source of truth: `__version__` in `latexdiff-zip.py`**. `-V`, the first
log line (`latexdiff-zip X.Y.Z`), the arXiv User-Agent and the PDF's Creator field read it;
`webapp/app.py` imports it for the page footer. `_engine_module` passes a `SourceFileLoader`
explicitly: the installed engine, `/usr/local/bin/latexdiff-zip`, has no `.py` suffix, and
without it the import fails silently. `tests/test_version.py` checks that, and fails if
`CHANGELOG.md`'s newest dated release is not `__version__`.

- `__version__` is a plain module-level string near the top of the engine (not a separate
  file: the engine ships as one file, via `curl` or the container's `COPY`, with no `.git`).
- Every user-visible change adds a line under `## [Unreleased]` in `CHANGELOG.md`, **in the
  same commit as the change** (Keep a Changelog sections: Added / Changed / Fixed / Removed),
  written to `RULES-DOCS.md`. Do **not** bump `__version__` per change: entries pile up under
  `[Unreleased]`, and a release happens only when the user asks for one.
- To release: bump `__version__`, rename `[Unreleased]` to `[X.Y.Z] - YYYY-MM-DD`, add a new
  empty `[Unreleased]`, update the link references at the bottom, rerun
  `examples/make-example.sh` (the picture shows the version in the page label), commit, then run
  `./tag-release.sh`. It names the tag from `__version__` (never type a tag by hand: a tag
  lives in git, not in a file, and could drift), refuses a dirty tree or a version with no
  changelog section, and uses that section as the tag message. It does not push.
  `test_version.py` also fails if a `v*` tag on HEAD differs from `__version__`. A changed
  CLI option or output contract is a major bump, a new feature minor, a fix patch.
- Publishing is the user's call: `git push origin main vX.Y.Z`. There are no GitHub releases
  yet; if wanted, `gh release create vX.Y.Z --notes-from-tag` reuses the tag's changelog
  section. Tags `v1.0.0`–`v2.2.0` were back-filled by hand onto older commits (they predate
  `__version__`); `v1-bash` is the same commit as `v1.0.0`.
- **pdflatex's command line carries TeX ahead of `\input{diff.tex}`**: `_creator_hook` and
  `stamp_hook`. Keep both there, never in `diff.tex` (latexdiff's output is fragile). The
  stamp is the page label ("Made with latexdiff-zip vX.Y.Z · site · repo", both links). It
  draws in the kernel's `shipout/foreground` hook, so it cannot move anything. It measures
  itself and drops the repository address on narrow pages, and skips beamer
  (`\usebeamertemplate`), whose navigation fills that corner. The appendix includes the same
  hook, and its `footskip` puts "Figure changes · A1" on the label's baseline
  (`STAMP_BASELINE`). The `-c` PNGs have no label. `-L`/`--no-label` (web: "Credit
  footer") drops the label from the diff and the appendix; the appendix footer and the
  Creator field stay. The oracle checks one label per page in every PDF, none with `-L`.
- The PDF's Creator is set twice on purpose: `_creator_hook` (a `\AtBeginDocument` hook
  passed on pdflatex's command line, via `\hypersetup` when hyperref is loaded) for a diff
  with no appendix, and a `DOCINFO` pdfmark in the gs merge, because gs lets the later file's
  Info fields win. For the same reason the appendix disables `\pdfinfo`: hyperref's empty
  `/Title` and `/Author` would otherwise erase the paper's (oracle case
  `figure_hyperref_outline` checks the title).

### Testing constraint

Rootless Podman **cannot be built or run from inside some sandboxed sessions** (fails with
"cannot re-exec process to join the existing user namespace"). When that happens, the
container layers can only be validated by the user running the build on their own machine;
the engine itself can still be exercised directly on the host.

## Architecture & non-obvious design decisions

**`latexdiff-zip.py` pipeline:** check both inputs first (`plan_side`: kind, a `.tex`'s
`\documentclass`, `-m`/`-M` against a named `.tex`, folder size) → extract both
(`extract_archive` dispatches on extension — `zipfile` for `.zip`, `tarfile` for tar archives,
which auto-detects gzip/bzip2/xz; arXiv sides are fetched by `fetch_arxiv` over HTTPS with
`urllib`; `.tex` and folder sides are copied) → descend into a single top-level dir if
present (not for a `.tex`: its folder is fixed) → auto-detect the main `.tex` (the one with
`\documentclass`) → `latexpand` each into one flat file → for BibTeX docs, compile each side
once + `bibtex` and re-flatten with `latexpand --expand-bbl` so bibliography changes get
diffed → copy the **new** project's assets into a build dir → `latexdiff` the two → compile →
compare figures → typeset the figure appendix and merge it into the PDF.

- **Bibliography expansion is all-or-nothing and has a fallback ladder.** If any side that
  needs a `.bbl` can't produce one, *both* sides stay unexpanded (expanding one side only
  would mark the entire bibliography as changed). If the expanded diff fails to compile,
  `build_diff_pdf` is rerun on a diff of the unexpanded flats. biblatex is deliberately
  skipped: its `.bbl` is driver code, and latexpand's `--biber` embeds it verbatim in a
  `filecontents*` block where latexdiff markup would corrupt it, not display it.
  Two traps once the bibliography is inline: `latexpand --keep-comments --expand-bbl` also
  expands a *commented* `\bibliography` and comments only its first line
  (`_comment_out_commented_bbls` comments the rest); and REVTeX still writes
  `\bibdata{diffNotes}` and reads `diff.bbl` at the end of the inline `thebibliography`, so
  `build_diff_pdf(bib_inline=True)` must not adopt the shipped `<main>.bbl` there.

- **A `.tex` or folder side is copied, never built in place.** `make_bbl` compiles each side
  in its project root, which would leave `.aux`/`.bbl` files in the user's folder. The copy
  (`folder_files`) skips dot-files and dot-folders, does not follow directory symlinks, and
  stops at `FOLDER_LIMIT_MB` (150, no override by design: `old.tex new.tex` in `~/Downloads`
  must not copy gigabytes three times). One folder on both sides is copied once and shared:
  the two mains have different jobnames, so their `.aux`/`.bbl` don't collide. The default
  output is beside `NEW` (`dirname(abspath(NEW))`, so `v2/` means beside `v2`); the engine
  never writes into a project folder, and the oracle's `unchanged` check enforces that.
- **The build dir is filled before latexdiff writes `diff.tex`**, and the copy skips
  `DIFF_BYPRODUCTS` (a stale `diff.tex`/`diff.aux`/… from a hand-run latexdiff in the
  project folder would otherwise be read as this build's; oracle case `tex_same_folder`).
- **Missing files are named, not fatal.** After the build ladder, `missing_files` reads
  `diff.log` (unwrapped at TeX's 79-byte line breaks) and `diff.blg` for files pdflatex,
  bibtex or biber could not find, and prints one `warning: the document uses files that are
  missing: …` line. The web page matches that exact line to show a notice above the PDF, so
  keep its wording.
- **Manual pdflatex sequence, deliberately not latexmk.** latexdiff markup routinely makes
  pdflatex exit non-zero (e.g. amsmath "Multiple \label's"), and latexmk's rerun heuristics
  then stop too early, leaving `??` refs. The fixed `pdflatex → bib backend → pdflatex ×2`
  sequence ignores non-zero exits and always converges. Don't "simplify" this back to latexmk
  — there's a long code comment explaining why (commit history shows latexmk was tried and reverted).
- **The diff compiles against the NEW project's assets, plus old-only figures.** latexdiff
  runs with `--graphics-markup=both` so a deleted `\includegraphics` stays live (drawn at
  half scale, crossed out) instead of being commented into a `%DIFDELCMD` line — the default
  `new-only` level makes a dropped figure vanish from the diff entirely. `copy_old_figures`
  then fills in every old reference the build dir cannot already resolve, filed under the
  path the deleted command asks for; a NEW asset of the same name always wins. The build
  ladder has a third rung for this: if the deleted-figure markup makes a document unbuildable
  (latexdiff's manual warns about "Misplaced \noalign" in tables), the diff is redone without
  it.
- **`-t BLUE` is the engine's own style, not a latexdiff type.** It runs latexdiff with
  `CFONT`, then `hide_deletions` inserts `BLUE_PREAMBLE` before `\begin{document}`: `\DIFadd`
  is plain blue and `\DIFdelbegin … \DIFdelend` swallows the whole deleted block. An empty
  `\DIFdel` is not enough, because a deleted `\section` stays live and prints a bare numbered
  heading. It does not use latexdiff's `--preamble`, because in the `texlive/texlive` image
  that option fails on a missing Perl module (`Encode::Locale`). BLUE also turns off
  `--graphics-markup=both` and `copy_old_figures` on purpose, so deleted figures vanish. Do not
  "fix" this. The figure appendix (removed figures included) is unchanged.
- **Stdlib only, no pip deps.** The engine imports nothing outside the standard library; keep
  it that way. The LaTeX toolchain and the figure tooling (ImageMagick, pdfunite/gs) are the
  only external programs, all invoked via `subprocess`.

**Figure comparison (`compare_figures` and helpers):** all of it degrades gracefully when the
optional deps are missing — never make these hard requirements.

- Figures are matched between versions by **`\label` first, then the same file path,
  then document order for unlabelled figures only** (`match_figures`). The label pass is
  what lets a renamed image file (`plot_v1.pdf` → `plot_v2.pdf`) still be paired. A
  labelled leftover is added/removed, never paired by position with an unrelated image.
  `_parse_refs` strips comments first (the flats keep them), so commented-out figures are
  not counted. `match_figures` returns one list of entries (status **changed**, **added**
  or **removed**) in **document order**: changed and added figures where they sit in NEW, a
  removed one right after the figure that preceded it in OLD. `_resolve` honours
  `\graphicspath` (document dir first, then each entry, so both a bare name and an explicit
  `figs/plot` resolve), and tries extensions in pdflatex's own order (`.pdf` before `.png`),
  so the file compared is the file the paper draws.
- **Two-stage change detection avoids false positives.** `match_figures` drops byte-identical
  pairs by md5; then, after rasterising, `compare_figures` drops pairs that are pixel-identical
  via `_visually_identical` (`magick compare -metric AE`). This is what stops a regenerated
  PDF whose only change is a `/CreationDate` from producing a spurious comparison.
- `_im`/`_im_identify` wrap ImageMagick, preferring v7 `magick` over v6 `convert`/`identify`.
- **The appendix is typeset by LaTeX, then merged** — never injected into the fragile
  latexdiff source, and no longer drawn as ImageMagick collages. `appendix_tex` writes a
  standalone document: labels are real text (searchable, sharp), and pdflatex includes the
  original `.pdf/.png/.jpg/.eps` figures, so vector stays vector; other formats go in as the
  rasterised PNG. Accessibility rules it keeps, don't regress them: colour is never the only
  cue (OLD/NEW are words, OLD always left or on top, statuses are a word plus a symbol); the
  side colours are latexdiff's red/blue darkened to 7.5:1 on white; `\pdfgentounicode` so
  copied text is right.
- **Layout.** Each comparison is one unbreakable block; LaTeX packs them in document order and
  breaks the page when the next one doesn't fit. Every panel is fitted into the same box,
  capped at `PANEL_H` of the text height; `choose_layout` puts OLD and NEW side by side or
  stacked, whichever shows them larger (wide figures stack). A one-sided figure keeps both
  slots, the missing one a dashed "Not in … version" placeholder (full size side by side, a
  strip when stacked). The page size follows the diff PDF (`pdf_page_size` reads the
  `/MediaBox`, inflating pdfTeX's object streams) between A5 and A3; anything else gets A4 in
  the paper's orientation (`appendix_page_size`). A panel's label is only OLD or NEW: the
  archive names that 2.3.x printed next to it were removed as clutter, so don't add them back.
- **What a comparison says about its figure.** Page A1 opens with an overview table (status,
  figure, page in the diff, appendix page; rows link to their comparison), and the appendix
  adds a "Figure changes" bookmark with one child per comparison — hyperref and links
  survive only because the merge is `gs`. Each heading is `entry_ident` ("Figure N", else
  the `\label`, else the file; plus "panel i of n" for one image of a multi-image figure),
  "p. N in the diff", and the caption as **plain text** (`caption_segments`: commands
  dropped, maths kept as TeX source) — typesetting the real caption would need the paper's
  macros. Numbers and pages come from the diff build's `.aux` (`read_aux_labels`), and only
  where they can be trusted: a label `diff.log` reports as multiply defined is ignored
  (latexdiff can merge two float environments, and the last definition wins); a number is
  shown only when the `\label` follows the `\caption`, and never for a removed figure (its
  label sits in deleted markup and picks up the section number). The page is always the
  printed `\thepage`.
- **The appendix has its own fallback ladder** (`build_fig_appendix`): `full` (designed page,
  original files) → `png` (same design, rasterised figures: one file pdflatex chokes on) →
  `minimal` (base LaTeX only, same macro names: a missing font or TikZ). A level passes only
  if the log has no `!` error, since nonstopmode produces a PDF past most errors.
  `tex_escape` turns everything outside Latin-1/Latin Extended-A into `?` for the same
  reason. `-F` disables embedding; `-c DIR` (`export_fig_pngs`) typesets each comparison on a
  page of its own and trims it to a `<name>_diff.png`, so the PNGs match the PDF.
- **The merge is `gs` first, `pdfunite` only as a fallback.** pdfunite drops the outline and
  sends every internal link to page 1 — a hyperref paper's own links too — while `gs` keeps
  both documents' bookmarks and links (oracle case `figure_hyperref_outline`). `GS_LOSSLESS`
  is not optional: by default gs re-encodes every image, the paper's figures included, as
  JPEG. gs costs about 12 s on a 100-page paper; don't swap the order back for speed.

**Container layering:** `Containerfile` is based on `texlive/texlive` (already has
latexdiff/latexpand/biber) and only adds the figure tooling; it also strips the Debian
ImageMagick `policy.xml` lines that block PDF/PS/EPS (required to rasterise figure PDFs).
`Containerfile.web` is `FROM latexdiff-zip:latest` and **resets `ENTRYPOINT []`** (the CLI
image sets `ENTRYPOINT ["latexdiff-zip"]`) so its `CMD` can launch gunicorn instead.

**Web backend (`webapp/app.py`):** a job model, not a single blocking request.
`POST /jobs` starts the build in a background thread and returns a job id; `GET /jobs/<id>/events`
streams the live log via Server-Sent Events; `GET /jobs/<id>/pdf` serves the result. Job state
(uploads, `log.txt`, `status`, `diff.pdf`) lives on the filesystem under `JOBS_ROOT`. The build
has its own `LDZ_TIMEOUT` watchdog (default 600s). gunicorn therefore runs **one threaded worker
with `--timeout 0`** so the stream, the build, and the download share process state and long
builds don't trip the worker watchdog — keep it single-worker.

**One upload per archive (`POST /inspect` → staged id → `POST /jobs`).** Picking a file
uploads it *once*, to `/inspect`, which stages it under `UPLOADS_ROOT` and returns an id; the
later `POST /jobs` names the two staged archives and carries no archive bytes (~800 bytes
instead of the sum of both). This is not an optimisation but a correctness fix: sending both
sides in one request made their sizes add up against the **reverse proxy's body cap** — 100 MB
on the Cloudflare free plan the deployment uses — so two 55 MB projects, each fine on its own,
were rejected at the edge with a 413 the app never saw, leaving the page on an empty log. The
browser checks each file against `MAX_UPLOAD_MB` (`LDZ_MAX_UPLOAD_MB`, default 100) before
uploading, and reports upload progress — hence `XMLHttpRequest` rather than `fetch` in
`scanArchive`, since only XHR exposes `upload.onprogress`. Staged files are cleaned up by age
like job dirs, so `POST /jobs` must keep treating an unknown id as "expired, pick the file
again"; posting the archives directly still works as a fallback.

**A single `.tex` upload** is staged like an archive, alone in its uuid directory, which the
engine then takes as the project. `/inspect` rejects one without `\documentclass`
(`mains.is_main_tex`, the engine's rule) when the file is picked, and answers `kind: "tex"`
so the page disables that side's main-file picker. A `.tex` posted straight to `/jobs` is
saved in `job_dir/<old|new>/`, not in `job_dir`, which also holds `log.txt`, `status` and
`diff.pdf`. Folders cannot be uploaded: directory inputs are CLI only.

**Main-.tex suggestions (`webapp/mains.py` + `POST /inspect`):** the same `/inspect` call fills
each side's main-.tex dropdown (`candidates()` reads the entry list and the top-level `.tex`
members), so an archive with several `\documentclass` files is resolved by clicking rather than
by a failed build and a typed filename. Two rules to keep:

- **It is not a call into the engine, deliberately.** `detect_main` takes an extracted directory,
  returns exactly one name, and `die()`s on ambiguity; the UI needs an un-extracted archive and
  treats "several" as the answer worth showing. `latexdiff-zip.py` stays untouched by this
  feature — the mirrored rule is pinned instead by `test_agrees_with_engine` in
  `tests/test_mains.py`, which asserts the two agree over every fixture.
- **Never be more permissive than the engine.** Suggesting a file the engine can't then use is
  worse than suggesting nothing, so `candidates()` returns `[]` on anything it can't read and
  the UI silently falls back to auto-detect plus the free-text box ("Other…").

**Usage statistics (`webapp/stats.py`, `/stats`, `/stats.json`):** off unless
`LDZ_STATS_DIR` is set; then `/inspect` and every finished build append one JSON line to
`$LDZ_STATS_DIR/stats.jsonl` (a volume in `DEPLOY.md`), kept forever. Unset, nothing is
written, the footer has no "Stats" link and both routes 404. Decisions to keep:

- **Privacy is the design, not a setting.** `pick_row`/`build_row` list every field a row may
  hold, and `tests/test_stats.py` pins that set: no IPs or anything derived from them, no
  file, `.tex` or arXiv names, no log text. Users are not counted at all (the owner's choice;
  a daily-salted IP hash was the option on the table). The country is Cloudflare's
  `CF-IPCountry` code. The page and the JSON show totals only, never rows, and countries
  only as the top 10 plus "other". The journal lines from `/inspect` and `/jobs` carry
  kinds and sizes, never names — keep it that way.
- **Stats never cost a build.** `stats.record` and `app._record_build` swallow every error;
  sizes go through `app._size`. A build row is made in `create_job` (request data: style,
  flags, country, staged upload ids, which link picks to builds) and finished in
  `_run_build` once the status is known.
- **Why a build failed is read from `log.txt`, not reported by the engine**, so the engine
  stays untouched. `FAILURES`/`FALLBACKS` are line-anchored regexes over the engine's own
  `error:`/`warning:` lines, stored as fixed tags; a failed build counts once, under the
  first failure tag in list order, else "other". `timeout` is a result, from app `_build`'s
  watchdog line (`stats.TIMEOUT_MARK`). The drift guard parses the engine with `ast`, turns
  every `warn()`/`die()` message into a regex, and requires each tag's example line to be one
  of them: **rewording an engine message means updating its tag in the same change.**

## Constraints to respect

- The web UI compiles untrusted uploaded LaTeX (shell-escape is off by default but still a
  code-execution surface). It is intended for trusted/personal use, not public hosting.
- Keep the optional figure-diff dependencies optional everywhere — the CLI must still produce
  a text diff PDF when ImageMagick/python3/pdfunite are absent.
