# Source registry and mixed endnote fixture

These are hand-authored, independently reviewed contract expectations in the frozen baseline at revision `bloodmark-m0-freeze-1`, not compiler output. `inputs/pages/citations.bmark` (768 bytes, LF) declares two sources in `zeta`, `alpha` order and one paragraph referencing citation `zeta` twice and footnotes `second` then `first`.

Anchors are zero-based half-open UTF-8 byte offsets:

- `Document` record `[27,767)`, `id` literal `[44,55)`.
- `Source` zeta `[122,221)`, id `[135,141)`, title `[150,162)`, author `[172,185)`, URL `[192,219)`.
- `Source` alpha `[227,330)`, id `[240,247)`, title `[256,269)`, author `[279,293)`, URL `[300,328)`.
- Heading `[351,407)`, level `[368,369)`, id `[375,386)`, text `[394,405)`.
- Paragraph `[413,655)`: `Text` `[435,458)`/literal `[448,456)`, `Cite` `[460,483)`, `Text` `[485,511)`/`[498,509)`, `Note` `[513,534)`, `Text` `[536,560)`/`[549,558)`, `Note` `[562,582)`, `Text` `[584,607)`/`[597,605)`, `Cite` `[609,632)`, final `Text` `[634,652)`/`[647,650)`.
- `Footnote` first `[661,706)`, id `[676,683)`, text literal `[691,704)`.
- `Footnote` second `[712,759)`, id `[727,735)`, text literal `[743,757)`.

The paragraph references assign numbers by first occurrence independent of definition order: citation `zeta` is 1 (occurrences 1 and 2), footnote `second` is 2, and footnote `first` is 3. The endnote stream is therefore `[citation zeta, footnote second, footnote first]`. Citation children are exactly `Zeta Author. Zeta title. ` followed by a null-title link to `https://example.test/zeta` whose text is the URL; footnote children are their text literals.

Provenance uses the defining `Source` or `Footnote` record for an endnote and its synthetic number/counts, the id literal for `id`, `[author, title]` in semantic output order for the citation text child (even though title precedes author in the source record), and the URL literal for the citation link and its child. The unreferenced source `alpha` still appears in the sorted `sources` registry and as a `reference_source` node, with no `cites` edge and no body provenance entry. The graph contains two `cites` edges for the two citation occurrences, sorted by source offset.

`body.html` is the exact UTF-8 LF body for this fixture under RENDER-CONTRACT: heading, paragraph with inline references, then one endnote section containing all three notes with backlinks `1.1`, `1.2`, `2.1`, `3.1`. `check.py` verifies the registry, body, provenance, graph, endnote rules and rendered bytes.

```sh
/tmp/bloodmark-checks/bin/python3 ir-contract/citations/check.py
```
