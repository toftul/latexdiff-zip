# TODO

Problems found while making a marked manuscript with `-t BLUE`. The most important item is first.

## 1. BLUE mode drops figures

`BLUE_PREAMBLE` defines `\DIFdelbegin` as a delimited macro. It deletes everything up to the
next `\DIFdelend`. latexdiff sometimes opens a deleted block with `\DIFdelbegin` and closes it
with `\DIFdelendFL`, or the reverse, for example when the block ends inside a float. The macro
then deletes all text up to the next plain `\DIFdelend`. Whole figures disappear from the body,
and the `\ref` to each of them gives "??".

- **Fix:** in `hide_deletions()`, change each end marker to the variant of the begin marker
  before it. Do not change comments, because TeX removes them before it looks for the
  delimiter. A 25-line version of this fix works on a real paper.
- **Test:** find a small input that makes latexdiff write mixed markers, and add it to
  `tests/cases/`. Check that every figure is in the PDF and that the text has no "??".

## 2. Detect more figure commands

`_IG_RE` does not match these forms, so the engine does not compare these figures:

- `\includegraphics*[...]{file}`
- `\begin{overpic}[...]{file}`

The engine also misses figures inside custom macros, for example `\myfig{a.png}{caption}`
where `\myfig` calls `\includegraphics{#1}`. A general solution: get the list of image files
that pdflatex loaded (`-recorder` writes it to the `.fls` file), and map each file back to its
place in the source.

## 3. Pair renamed figures by content

The engine pairs figures by `\label`, then by file path, then by document order for figures
without a label. If a new version renames all figure files and has no labels, only document
order is left. Document order can pair unrelated images.

Before document order, pair:

1. files with identical bytes or pixels (the engine then drops them as unchanged),
2. figures with similar captions (`_parse_refs` already reads the captions).

## 4. Podman wrapper

- **Stale image:** `latexdiff-zip-podman.sh` builds the image only when it does not exist.
  After `git pull`, the old image runs the old engine and gives no warning. Add the version as
  an image `LABEL`, and rebuild (or warn) when it differs from `__version__` in the checkout.
- **Inputs outside the current folder:** the wrapper mounts only `$PWD`. Mount the folder of
  each input path, so that `../v1/main.tex` works.
- **SELinux:** `:Z` relabels the full current folder. In a large or synced folder this is
  slow, and other containers and confined services can lose access to it. Use `:z` or
  `--security-opt label=disable`.

## 5. Continuous integration

The repository has no GitHub Actions workflow. The fast tests take seconds.
`tests/test_parity.py` can run inside the CLI image. With the test case from item 1, CI finds
that bug. A weekly image build also does the "rebuild the image periodically" step from
`DEPLOY.md`.

## 6. Optional: label on every page

The "Made with latexdiff-zip" label is on every page by default (`-L` removes it). Marked
manuscripts often go to journals and co-authors. Consider the appendix pages only as the
default place for the label.
