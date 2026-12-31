# Sorted dependency edge fixture

These are hand-authored, independently reviewed contract expectations in the frozen baseline at revision `bloodmark-m0-freeze-1`, not compiler output. The LF input tree contains two pages and one fragment:

- `inputs/pages/main.bmark` (698 bytes): heading, two figures in source order `images/b.png` then `images/a.png`, a paragraph citing source `book`, and an include of `includes/part.bmark`.
- `inputs/pages/alpha.bmark` (279 bytes): heading and a paragraph with a `Wiki` link to page `main`.
- `inputs/includes/part.bmark` (374 bytes): two paragraphs with `Wiki` links to page `alpha` and one `Cite` of `book`.

`body.json` and `provenance.json` are the main page artifacts; `alpha.body.json` and `alpha.provenance.json` are the alpha page artifacts. `dependencies.json` and `sources.json` are publication-level. Anchors on the main page are:

- `Document` record `[27,697)`, `id` literal `[44,50)`.
- Source `book` record `[201,295)`, id `[214,220)`, title `[229,241)`, author `[251,259)`, URL `[266,293)`.
- Heading record `[316,362)`, level `[333,334)`, id `[340,346)`, text `[354,360)`.
- Figure B record `[368,454)`, src literal `[382,402)`, alt `[409,418)`, caption `[429,433)`, `false` token `[447,452)`.
- Figure A record `[460,546)`, src literal `[474,494)`, alt `[501,510)`, caption `[521,525)`, `false` token `[539,544)`.
- Citation paragraph `[552,644)`, `Text` `[574,596)`/literal `[587,594)`, `Cite` `[598,621)`, final `Text` `[623,641)`/literal `[636,639)`.
- Page include directive `[650,689)`.

Alpha page anchors: `Document` `[27,278)`, id `[44,51)`, heading `[109,157)`, level `[126,127)`, id `[133,140)`, text `[148,155)`, paragraph `[163,270)`, `Text` `[185,207)`/`[198,205)`, `Wiki` `[209,247)`/target `[224,230)`/label `[239,245)`, final `Text` `[249,267)`/`[262,265)`.

Fragment anchors: paragraph 1 `[92,200)` with `Text` `[114,135)`/`[127,133)`, `Wiki` `[137,177)`/target `[152,159)`/label `[168,175)`, final `Text` `[179,197)`/`[192,195)`; paragraph 2 `[206,365)` with `Text` `[228,251)`/`[241,249)`, `Wiki` `[253,293)`/target `[268,275)`/`[284,291)`, `Text` `[295,317)`/`[308,315)`, `Cite` `[319,342)`, final `Text` `[344,362)`/`[357,360)`.

The body stores resolved URLs: figures use `/_assets/images/{b,a}.png`, wiki links use `/alpha/` and `/main/`, and the citation uses `https://example.test/book`. Citation children are exactly `Author. Book title. ` plus a null-title link whose text is the URL. Provenance maps the resolved source `src` field back to the authored `asset:` literal and maps citation text to author then title origins, and the link child to the URL literal.

Graph nodes sort to `asset_file images/a.png`, `asset_file images/b.png`, `include_file includes/part.bmark`, `page alpha`, `page main`, `reference_source book`. Edges sort by the full contract tuple: fragment-owned edges first (`cites`, then two `links` by start offset), then alpha's `links` edge, then main's `cites`, `includes`, and `uses_asset` edges (`images/a.png` before `images/b.png` despite the source figure order). Fragment edges carry the page include span in `include_chain`. `check.py` pins all anchors, artifacts, ordering and both page pairs.

```sh
/tmp/bloodmark-checks/bin/python3 ir-contract/edges/check.py
```
