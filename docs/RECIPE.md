# The Inkweave v1 recipe

## Re-run the exact document

Install with Python 3.12 and Git. The original verified runtime used Penpad at
the commit in `pyproject.toml`, PyMuPDF 1.26.6, fontTools 4.61.1,
NumPy 2.3.5, SciPy 1.17.0, resvg-py 0.5.0 and skia-pathops 0.9.2.
Run the commands below from the repository root:

```bash
python -m pip install . -c reproduction/constraints.txt
inkweave replay reproduction replay.pdf --stats replay-stats.json
inkweave compare reproduction/reference.pdf replay.pdf
```

Look for 10 matching pages by both checks and 110 equation rows. This checks
visual output and page drawing geometry, not creation timestamps, IDs, or
compressed PDF bytes. Do not edit the source or layout manifest when replaying.

## How the rendering works

1. **Isolated alphabet.** Extract black vector ink from each grid cell, assign
   the intended character, and map the contour to a Unicode OpenType glyph.
   Set baseline, ascender, descender, and punctuation sizing explicitly.
2. **Connected handwriting.** Optically label *individual* letters in the
   four connected samples. Measure their shapes, baseline-relative sizes, and
   the signed horizontal gap to the next letter. Mark selected joins where the
   pen actually touches or transitions. Do not store whole words as glyphs.
3. **Prose.** Choose letter variants using the neighboring characters, word
   position, and seeded randomness. Preserve holes and descenders during
   bounded geometry transforms. Apply only short connectors between compatible
   contour points. Add a little weight to thin strokes and maintain pressure
   variation instead of applying one stroke width to all letters.
4. **Math.** Convert LaTeX into Penpad layout objects separately, including
   fractions, scripts and alignment. The replay uses the original math outline
   variants, seed, row order and fixed layout widths.
5. **Frozen layout.** Replay uses five scalars per accepted prose span:
   width, top, bottom, baseline and x-height reference. These were measured
   from the previous pen-trajectory experiment. They constrain wrapping and
   equation placement, but the final prose is drawn with the calibrated
   outlines, not those neural trajectories. Neither the neural model nor the
   raw trajectories are required for an exact replay. The `span-metrics`
   command documents and reproduces the measurement for new stroke sequences
   containing `strokes`, `text`, `baseline` and `xh`.
6. **Verification.** Re-render held-out lines and novel text when assessing
   style. For the frozen document, compare drawing lists and rasterized pages
   to the checked-in reference. A geometric match is not a general handwriting
   identity score.

## Rebuild the fixture profile

These are regeneration tools for this sheet's particular three-page grid and
the connected examples on its third page. They can write into a disposable
directory without changing the shipped replay fixture.

```bash
mkdir -p rebuilt
python tools/trace_alphabet.py reproduction/letter-sheet.pdf rebuilt/letters.otf --metrics rebuilt/sheet-geometry.json
python tools/build_variants.py rebuilt/letters.otf rebuilt/math.otf rebuilt/math-variants.json
python tools/calibrate_fixture.py reproduction/letter-sheet.pdf rebuilt/context.json
```

For another writer, supply a custom base font and use `inkweave ink-map`,
`inkweave calibrate` and optionally `inkweave build-font` with that writer's
labeled vector data. Use `inkweave render` for new notes rather than editing
the frozen example. Styles A, B and C provide selectable joining behavior;
the original balanced-ink fixture uses B.
