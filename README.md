# Inkweave

Inkweave turns Russian prose in Markdown, with inline and display LaTeX math, into an offline vector PDF. Use the bundled demonstration font without providing a sample, or supply your own handwritten glyph font and a local context profile. The demo is not modeled on a private writer.

```bash
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install .
inkweave render examples/demo.md demo.pdf
```

A custom run:

```bash
inkweave render notes.md notes.pdf --style B --font profile/letters.otf \
  --context profile/context.json --math-font profile/math.otf --seed 617 --stats stats.json
```

The position and neighboring letters select candidate shapes. A seeded deformation changes each occurrence; short joins are selective, and thin glyphs get a larger ink adjustment without flattening all pressure. Styles A, B and C offer selective, mixed and more continuous joins respectively. Math is laid out separately through [Penpad](https://github.com/felipefrf/penpad); changing the cursive mode does not modify the equation construction. Overall pagination can change with prose width. No model or GPU is required.

## Make a private profile

- **Font:** A Unicode OpenType or TrueType font with your isolated letters. Start with the font alone; any missing character in a word falls back to Penpad. Use a distinct math font if desired.
- **Optional connected examples:** Give `inkweave calibrate` a PDF containing flattened **black filled vector paths** and a JSON map assigning paths to individual letters in connected words. Raster scans, live PDF annotations, and paths spanning multiple letters are not supported by this calibration input. Do not select printed labels or guide lines.
- This program reads profile data locally. Keep the font, source sheet, mappings, context JSON and generated documents private unless their owner explicitly approves sharing them.

```bash
inkweave ink-map profile/sheet.pdf profile/path-map.json
inkweave calibrate profile/sheet.pdf profile/annotations.json profile/context.json
```

The map returns page numbers and drawing IDs with bounding boxes in PDF points (origin at the top left). Inspect it alongside the sheet. Label each glyph's paths individually. Split the annotation into rows and words; specify the baseline and approximate lowercase body height in PDF points. `joins_previous` records a visually confirmed join. An individual glyph may optionally override the row baseline.

```json
{"rows":[{"page":1,"baseline":204,"x_height":12,
  "words":[[{"char":"д","paths":[7]},{"char":"а","paths":[8,9],"joins_previous":true}]]}]}
```

The algorithm derives normalized outlines and signed neighboring gaps; it does not save whole-word images. New combinations are approximations. Consistent rendering and geometric checks are not a handwriting identity score.

## Inputs and limits

Use UTF-8 text, one Markdown paragraph or heading per line, `$` for inline math, `$$` or `\[ ... \]` for display math, and `---` for a page break. Supports a simple LaTeX `aligned` environment; this is not a full TeX or Markdown engine. Render to review mathematical notation before sharing, especially unknown macros. Input profile fonts and contextual paths should be trusted local files. The self-contained reproduction fixture is in `reproduction/`. The general demo uses Bad Script from the Penpad installation, not the fixture's handwriting.

```bash
python -m unittest discover -s tests -v
```

You can also turn calibrated glyphs into a base OTF with
`inkweave build-font profile/alphabet-context.json profile/letters.otf`.
For a full alphabet, label isolated glyphs as one-letter words. Keep the
connected examples in a separate context file for use with `--context`.
Installing pulls Penpad from a pinned GitHub commit; Git is required for
installation. Rendering after installation does not need the internet.

## Reproduce the original v1 document

```bash
inkweave replay reproduction replay.pdf --stats replay-stats.json
inkweave compare reproduction/reference.pdf replay.pdf
```

The repository contains the exact source, lettering fonts, contextual glyphs,
layout measurements and original reference PDF in `reproduction/`. The tested
replay matches all 10 pages' vector drawing lists and rasterized pixels and
retains 110 equation rows. This is a visual and vector match, not a byte-for-byte
comparison of PDF metadata. See [the full recipe](docs/RECIPE.md).
