# Independent roundtrip contract review

Scope: reviewed `IR-CONTRACT.md`, the roundtrip source inputs and four expected artifacts, the roundtrip checker, and the existing `acceptance/cases/01-success` fixture. No host implementation was inspected. No code or fixture was edited.

## Ruling

**The roundtrip provenance is incorrect for exactly two entries: the root (`""`) and `/format` both start at byte 0, but must start at byte 27.** Their end offset 243 is correct. For both entries, the expected span is:

```json
{"path":"pages/roundtrip.bmark","start":27,"end":243}
```

`IR-CONTRACT.md` §3 requires the root object and every scalar to have one provenance entry, and specifically assigns the root and `format` the source `Document` record. In `roundtrip.bmark`, `Document {` begins at byte 27; byte 0 begins the surrounding `const DOCUMENT: Document = ` declaration. The closing `}` occupies byte 242, so the half-open span ends at 243. The file has two final CRLF bytes at `[243,245)`, after the record; they are not part of it.

The existing starter provenance independently confirms this interpretation: its root and `/format` both use `[27,223)`, matching the `Document { ... }` record in `acceptance/cases/01-success/source.bmark`, rather than the surrounding declaration or trailing newline. Thus the roundtrip's `[0,243)` is not a deliberate fixture convention.

## Other findings

- The roundtrip artifact's other listed provenance spans match the source under the contract's stated rules: the heading record and fields, included paragraph and merged text origins, and the include directive chain all point to the corresponding original byte ranges. The body, dependency edge, and empty sources registry are consistent with these inputs at the contract level.
- `ir-contract/roundtrip/check.py` currently accepts the bad root and `/format` spans. Its `verify_bytes` call checks pointer coverage and internal provenance structure, but does not establish that these two source spans are the `Document` record. Add explicit source-anchor assertions or an equivalent record-boundary check when correcting the fixture, so this error is caught.
- The checker also asserts every serialized origin and include-chain span is nonempty (`start < end`), while §3 permits `start == end`. This is an over-restrictive checker rule for the general contract, though no current roundtrip span is empty and it does not change this fixture's ruling.
- The checker's decoded-byte assertions are fixed examples for `ï` and `\\n`, rather than a general validation of a decoder offset map. They document the two relevant expected mappings but do not independently establish the full mapping rule from §3.

## Evidence boundary

This is a source-to-artifact contract review, not compiler conformance evidence. The JSON artifacts are hand-authored candidates per `ir-contract/roundtrip/README.md`; no compiler output was available or examined.

## Resolution

The candidate root and format entries now use [27,243). The fixture checker derives the start and end independently from the original record and checks both pointers. The general span bounds check now admits empty ranges. The candidate digest was updated only for this source-based correction.
