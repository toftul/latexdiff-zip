# Changelog

All notable changes to latexdiff-zip are in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html). The version applies to the
CLI options and the outputs: the PDF, the log lines, and the `-c` PNG files.

`latexdiff-zip.py -V` prints the version. The web page shows it in the footer, and the
diff PDF names it in its Creator field.

## [Unreleased]

## [2.6.0] - 2026-11-03

### Added

- The web app can count its use. Set `LDZ_STATS_DIR` to a folder, and each file pick and each
  build adds one line to `stats.jsonl` in that folder. A "Stats" link in the page footer
  opens `/stats`, a page of totals: builds and success rate, build time, input types, diff
  styles, options, upload size, why builds failed, fallbacks and countries. `/stats.json`
  gives the same totals as JSON. The stats keep no IPs, no file names, no arXiv ids and no
  text from the build log. Without `LDZ_STATS_DIR`, the app records nothing and shows no
  link. `DEPLOY.md` shows the volume to add.

### Changed

- The web app's server log no longer shows the names of uploaded files, the `.tex` files in
  an archive, the main files chosen by hand, or arXiv ids. It shows the input type and size.

## [2.5.0] - 2026-10-15

### Added

- Each side can be a single `.tex` file. The folder that holds it is the project, so
  `./latexdiff-zip.py old.tex new.tex` uses the figures, `.bib` files and `\input` files next
  to them, and writes `diff.pdf` into that folder. A `.tex` file without `\documentclass`
  stops the run with an error. `-m` and `-M` are not needed for a `.tex` side. If you give
  one, it must name that same file.
- Each side can be a project folder: `./latexdiff-zip.py v1/ v2/`. A folder that holds only
  one subfolder is the same as that subfolder, as in an archive. `diff.pdf` goes beside the
  NEW folder, not into it.
- The engine copies a folder input, or the folder of a `.tex` input, into a temporary folder,
  and never writes into your project. The copy skips dot-files and dot-folders such as
  `.git`. Above 150 MB, the run stops with an error.
- One log line names the files that the document uses but the project does not have:
  `warning: the document uses files that are missing: fig1, refs.bib`. Before, the PDF had
  gaps where these files go, and the log did not say why. The exit status stays 0.
- The web page takes one `.tex` file in each drop zone. It refuses a `.tex` file without
  `\documentclass`, and a file of the wrong type, when you choose the file, and shows why on
  the drop zone. When files are missing, a notice above the PDF names them.

### Fixed

- A `diff.tex` or `diff.aux` in the NEW project, for example from an earlier manual run of
  latexdiff, no longer gets into the build. Before, it could replace the new diff, and the PDF
  showed the old one.

## [2.4.1] - 2026-10-15

### Changed

- The dark theme of the web page uses neutral grays, as in macOS dark mode, in place of dark
  navy. The page is lighter. All text keeps a contrast of at least 4.5:1.

### Fixed

- In the dark theme, the drop-down lists and text boxes in Options are dark. Before, they
  stayed white.

## [2.4.0] - 2026-10-15

### Added

- `-L` / `--no-label` removes the "Made with latexdiff-zip" label from every page of the diff
  PDF and the figure appendix. The label is still on by default. The web page has a "Credit
  footer" checkbox in Options for the same setting, and the browser remembers it.

## [2.3.3] - 2026-10-14

### Added

- Each page of the diff PDF has a small gray label at the bottom right: "Made with
  latexdiff-zip vX.Y.Z · latexdiff.toftul.net · github.com/toftul/latexdiff-zip". Both
  addresses are links. A page too narrow for the label shows the website only. Beamer slides
  get no label, because their own navigation fills that corner.

### Changed

- The "Figure changes" footer of the appendix moves down to the line of the page label.

## [2.3.2] - 2026-10-14

### Changed

- Figure comparisons: the label of each panel is only OLD or NEW. The archive name or arXiv ID
  next to it is gone, so the panels are easier to read.
- Figure comparisons: the caption is cut at 100 characters (was 150).

### Fixed

- Web UI: a long main `.tex` file name made its list wider than the page. The list now keeps
  its half of the row and ends a long name with "…". Hover over it to see the full name.
- Web UI: after a release, browsers could show the old example picture for up to four hours.
  Its URL now includes the version, so a new release loads the new picture.

## [2.3.1] - 2026-10-14

### Fixed

- Web UI: the page in the container showed no version in the footer. The web app could not
  import the installed engine (a file without the `.py` suffix), so it also used its fallback
  copy of the arXiv ID parser. It now imports the engine.

## [2.3.0] - 2026-10-14

### Added

- A version number. `-V` / `--version` prints it, each run logs it on the first line, the
  web page footer shows it, and the diff PDF names it in its Creator field.
- This changelog.
- The figure appendix starts with an overview table. Each row gives the status, the figure,
  its page in the diff, and its page in the appendix, and links to the comparison.
- The figure appendix adds a "Figure changes" bookmark with one entry per comparison.
- Each comparison names its figure: "Figure N", the page in the diff, and the caption as
  plain text. A panel of a multi-image figure says "panel i of n".
- Each panel names its source: the archive file name or the arXiv id.

### Changed

- LaTeX typesets the figure appendix. Before, ImageMagick drew it as image collages. The
  labels are now real text that you can search and copy, and vector figures stay vector.
- OLD is dark red and NEW is dark blue, the colors of the text diff (was red and green). The
  words OLD and NEW label every panel, and each status is a word and a symbol: Δ Changed,
  \+ Added, − Removed.
- Comparisons follow the order of the paper, and several share a page when they fit. OLD is
  on the left, or on top for wide figures. The engine scales both images to the same box.
- An added or removed figure keeps both slots. The empty slot is a dashed placeholder.
- The appendix uses the page size of the diff PDF. A size outside A5 to A3 gets A4.
- `-c DIR` PNGs have the same design as the appendix. A panel of a multi-image figure is saved
  as `<label>-p<i>_diff.png` (before, each panel overwrote the same file).
- Ghostscript adds the appendix to the PDF. `pdfunite` is now only the fallback.

### Fixed

- Adding the figure appendix removed the paper's bookmarks, title and author, and sent its
  internal links to page 1. Now all of them stay.
- A figure that the project ships as both `.pdf` and `.png` is compared as the `.pdf`, the file
  that pdflatex draws. Before, an edit to the PDF showed no figure change.
- REVTeX with a `.bib` printed each reference two or more times, and citations pointed into
  the extra copy. Each reference is now printed once.
- Commented-out figures were compared. They are now ignored.
- A new labeled figure was paired with an unrelated deleted figure. Now a labeled figure
  pairs only by label or by file, else it is reported as added or removed.

### Removed

- The collage pages with red OLD and green NEW banners, and the NEW ONLY / OLD ONLY panels.

## [2.2.0] - 2026-09-30

### Added

- `-t BLUE`: additions in blue, deletions not shown at all. The web page offers it too.

## [2.1.0] - 2026-09-04

### Added

- Web UI: picking or dropping an archive fills a list of its main `.tex` candidates. A click
  resolves an archive with several `\documentclass` files.
- A figure that the new version deleted or renamed is drawn in the diff body, crossed out.

### Changed

- Web UI: each archive uploads once, in its own request. Two large projects no longer pass the
  proxy's size limit together.
- Web UI: the markup style list describes what each style looks like.
- Web UI: the page title links to the home page.

### Fixed

- A figure with several panels under one `\label` compared unrelated images. The panels now
  pair one to one.
- Web UI: a job that failed before the build started left the page spinning. Each job now
  ends with a status.

## [2.0.0] - 2026-07-09

### Changed

- `latexdiff-zip.py` is the only engine. It is a Python program that uses only the standard
  library. The CLI options and the outputs are the same as those of the bash script.

### Added

- The figure comparison skips a figure whose file changed but whose pixels did not
  (Matplotlib and Inkscape write a new timestamp into every export).
- The figure comparison supports `\graphicspath`.
- A figure only in one version gets its own page in the appendix.

### Removed

- `latexdiff-zip.sh`, the bash engine. The `v1-bash` tag keeps it.

## [1.0.0] - 2026-07-08

The first release, with the bash engine `latexdiff-zip.sh` (tag `v1-bash`).

### Added

- One track-changes PDF from two Overleaf `.zip` exports, with OLD/NEW collages of the
  changed figures after the text diff.
- A container image with all dependencies (`latexdiff-zip-podman.sh`).
- A drag-and-drop web UI (`latexdiff-zip-web.sh`) with a live build log and dark mode.
- Each side finds its own main `.tex`. `-m` and `-M` choose it when there are several.
- Tar archives (`.tar`, `.tar.gz`, `.tar.bz2`, `.tar.xz`) as inputs, and arXiv ids and URLs.
- Bibliography changes in BibTeX documents show in the diff. This includes arXiv sources that
  ship a `.bbl` without the `.bib`.
- `latexdiff-zip.py`, a Python port of the engine. The container and the web UI use it.
- `tests/test_parity.py`, a test suite that runs the engine over fixture projects.

[Unreleased]: https://github.com/toftul/latexdiff-zip/compare/v2.6.0...HEAD
[2.6.0]: https://github.com/toftul/latexdiff-zip/compare/v2.5.0...v2.6.0
[2.5.0]: https://github.com/toftul/latexdiff-zip/compare/v2.4.1...v2.5.0
[2.4.1]: https://github.com/toftul/latexdiff-zip/compare/v2.4.0...v2.4.1
[2.4.0]: https://github.com/toftul/latexdiff-zip/compare/v2.3.3...v2.4.0
[2.3.3]: https://github.com/toftul/latexdiff-zip/compare/v2.3.2...v2.3.3
[2.3.2]: https://github.com/toftul/latexdiff-zip/compare/v2.3.1...v2.3.2
[2.3.1]: https://github.com/toftul/latexdiff-zip/compare/v2.3.0...v2.3.1
[2.3.0]: https://github.com/toftul/latexdiff-zip/compare/v2.2.0...v2.3.0
[2.2.0]: https://github.com/toftul/latexdiff-zip/compare/v2.1.0...v2.2.0
[2.1.0]: https://github.com/toftul/latexdiff-zip/compare/v2.0.0...v2.1.0
[2.0.0]: https://github.com/toftul/latexdiff-zip/compare/v1.0.0...v2.0.0
[1.0.0]: https://github.com/toftul/latexdiff-zip/releases/tag/v1.0.0
