# Publication validation cases

These independently derived cases turn candidate rules in `SPEC.md` and `PUBLICATION-CONTRACT.md` into source-level validation examples. They are proposed contract fixtures, not compiler conformance evidence. Each case directory is an isolated content root, with `source.bmark`, `expected.json`, and any other pages, fragments, or assets needed by the example. `expected.json` is harness metadata, not a source file; byte offsets are zero-based, half-open UTF-8 spans. `span_text` records the exact authored bytes selected by each diagnostic so the integrity checker can catch span drift. Diagnostic wording is proposed where the contracts leave messages open. The one fixed message, for a structured H1 mismatch, is specified by the publication contract; these cases do not duplicate it.

The cases cover include-cycle rejection, transitive needs, page and asset URL mapping, duplicate page and heading IDs, missing citation sources and duplicate source IDs, unresolved wiki fragments, and component kind and bounds. `route-and-asset-url` is a success case: the route and asset URL fields capture exact routing/encoding expectations. Error cases expect exit 1 and no new publication tree; the success case expects exit 0. These fixtures focus on semantic findings and do not pin a CLI invocation or publication shell.

Run the integrity verifier from any directory:

```sh
python3 publication-cases/verify.py
```

It checks the complete fixture inventory and manifest hashes, basic source envelopes and referenced include, asset, and wiki targets, diagnostic schema, root-relative span-to-source correspondence, ordering, exit status, and the explicit route/URL example. These structural checks are deliberately limited and do not parse the language or validate phase semantics. It does not run a compiler or establish semantic conformance. To add a case, add its files, update `manifest.json` with UTF-8 path order, sizes, and SHA-256 hashes, then run the verifier.
