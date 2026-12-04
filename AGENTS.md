# Inkweave working instructions

- Install with `python -m pip install .`. Keep dependencies and the Penpad commit pinned as appropriate.
- Run `python -m unittest discover -s tests -v` and render `examples/demo.md` before submitting changes.
- The important integration test is `inkweave replay reproduction replay.pdf` followed by
  `inkweave compare reproduction/reference.pdf replay.pdf`. For the preserved v1 fixture, expect 10 identical drawing and pixel pages and 110 equation rows.
- Keep layout and math separate from changes to prose style. Do not silently relax the replay hash, page count, or equation checks. Preserve the seed and context schema when editing replay code.
- Do not use the vector fixture as a generic bundled handwriting profile. The default CLI should keep using the Penpad demo font. Keep any unrelated private inputs, credentials, and build artifacts out of commits.
- New release notes should state which render paths or input formats changed and which tests ran. Do not claim a statistical handwriting match without valid evidence.

Core files: `prose.py` (shapes, joins, ink), `calibrate.py` (individual vector letters), `layout.py` (new notes), `replay.py` (frozen layout + verification).
