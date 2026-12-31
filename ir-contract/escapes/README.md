# String escape and merged origin fixture

These are hand-authored, independently reviewed contract expectations in the frozen baseline at revision `bloodmark-m0-freeze-1`, not compiler output. `inputs/pages/escapes.bmark` uses LF and contains two nonempty `Text` records separated by an omitted empty `Text` record.

Anchors are zero-based half-open UTF-8 byte offsets:

- Page `Document` record `[27,289)`, `id` literal `[44,53)`, heading record `[102,154)`, level token `[119,120)`, heading id literal `[126,135)`, heading text literal `[143,152)`.
- Paragraph record `[160,281)`.
- First `Text` record `[182,226)`, literal `[195,224)`.
- Omitted empty `Text` record `[228,245)`, literal `[241,243)`.
- Second nonempty `Text` record `[247,278)`, literal `[260,276)`.

The first literal decodes to `q" b\ t<TAB> r<CR> n<LF> d$` and the second to ` café 雪😀`. Adjacent text nodes merge into one IR text node with record origins `[[182,226), [247,278)]` and literal origins `[[195,224), [260,276)]`; the empty record contributes no IR node or provenance. The root and `/format` entries use the whole `Document` record `[27,289)`.

The per-byte decoder map required by `IR-CONTRACT.md` section 3 is checked against the source bytes rather than serialized: `\"` at `[197,199)` decodes `"`, `\\` at `[201,203)` decodes `\`, `\t` at `[205,207)`, `\r` at `[209,211)`, `\n` at `[213,215)` and `\u{24}` at `[217,223)` decodes `$`. Both decoded UTF-8 bytes of `é` map to source `[265,267)`; the three bytes of `雪` map to `[268,271)`; the four bytes of `😀` map to `[271,275)`. `check.py` verifies these mappings, full provenance coverage, merged origins, the omitted empty node and canonical bytes.

```sh
/tmp/bloodmark-checks/bin/python3 ir-contract/escapes/check.py
```
