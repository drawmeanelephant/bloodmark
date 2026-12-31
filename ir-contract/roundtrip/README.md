# Roundtrip fixture

These are hand-authored, independently reviewed contract expectations in the frozen baseline at revision `bloodmark-m0-freeze-1`, not compiler output. This independently authored fixture expands `pages/roundtrip.bmark` from the `inputs` content root. The page uses CRLF and includes `includes/detail.bmark`, which uses LF. Its two adjacent Text records merge into one IR text node, preserving both ordered record origins and both ordered literal origins. The fragment has no dependencies of its own; the page declares its transitive include. The empty registry and endnote stream are intentional. The four JSON files are canonical expected artifacts, not compiler output.

Offsets are zero-based half-open UTF-8 byte offsets in the original inputs. The heading literal is page bytes 176–183. The fragment's Text records are bytes 87–111 and 113–139; their literal spans are 100–109 and 126–137. The two bytes of `ï` occupy 103–105 and both decoded bytes map to that complete scalar span. The decoded LF in the second literal maps to the source escape at 131–133. The include chain records the page's complete Include record. `check.py` checks these anchors, all origin bounds, pointer coverage and canonical bytes, plus the schema and graph/endnote relations. Provenance is a contribution map; per-byte decoding maps are described here and checked against the original bytes, not serialized as provenance.

Run after installing `ir-contract/requirements.txt`:

```sh
python3 ir-contract/roundtrip/check.py
```

The source-to-artifact expectations have an [independent contract review](REVIEW.md), which records the corrected root and `format` spans and the review's remaining limits. This is contract evidence, not compiler conformance evidence; the expectations are part of the frozen contract baseline at revision `bloodmark-m0-freeze-1`.
