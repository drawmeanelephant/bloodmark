# Publication validation cases

These independently derived cases turn candidate rules in `SPEC.md` and `PUBLICATION-CONTRACT.md` into source-level validation examples. They are proposed contract fixtures, not compiler conformance evidence. Each case directory is an isolated content root, with `source.bmark`, `expected.json`, and any other pages, fragments, or assets needed by the example. `expected.json` and the optional `expected/` directory are harness metadata, not source files; the executable runner excludes them when copying inputs. Byte offsets are zero-based, half-open UTF-8 spans. `span_text` records the exact authored bytes selected by each diagnostic so the integrity checker can catch span drift. Diagnostic wording is proposed where the contracts leave messages open; `PUBLICATION-CONTRACT.md` lists the exact reviewed message strings.

The cases cover include-cycle rejection, transitive needs, page and asset URL mapping, duplicate page and heading IDs, missing citation sources and duplicate source IDs, unresolved wiki fragments, generated heading IDs and their failures, external URL warnings, URL and raw HTML restrictions, and component schema, bounds and content validation. `route-and-asset-url`, `heading-ids`, `external-url-warnings` and `component-hostile-text` are success cases. `route-and-asset-url` pins exact routing/encoding expectations and canonical publication-level dependency and source artifacts; its `uses_asset` edge points to the `Figure.src` occurrence, not the earlier needs declaration. `heading-ids` pins generated Markdown heading IDs in `expected/body.json`; `component-hostile-text` pins that hostile-looking structured text remains ordinary text in `expected/body.json`. `external-url-warnings` pins one `WEXTERNAL` warning per distinct external spelling at its earliest source occurrence, sorted with exit 0. Error cases expect exit 1, empty artifact output, and no new publication tree; success cases expect exit 0, and warnings appear only on success. These fixtures focus on semantic findings and do not pin a compiler CLI or publication shell.

## Integrity and executable checks

Run the integrity verifier from any directory:

```sh
python3 publication-cases/verify.py
```

It checks the complete fixture inventory and manifest hashes, basic source envelopes and referenced include, asset, and wiki targets, diagnostic schema, root-relative span-to-source correspondence, ordering, severity, exit status, and the explicit route, heading-ID, warning and hostile-text examples. Expected artifacts must use the IR contract's canonical bytes and pass its graph relationship checks; a `body.json` expectation is accepted only paired with `dependencies.json` and `sources.json`. These structural checks do not parse the language or establish semantic conformance.

Run every case against an adapter:

```sh
python3 publication-cases/run.py -- /path/to/adapter [adapter arguments...]
python3 -m unittest publication-cases/test_run.py
```

The adapter protocol uses the same three arguments as the acceptance runner:

```text
ADAPTER [ADAPTER-ARGS...] --content-root ABSOLUTE_DIR --output-dir ABSOLUTE_DIR --publication-dir ABSOLUTE_DIR
```

Each invocation receives a fresh copy of only the case's input files. The output directory starts empty and the publication path is absent. On failure, the output directory must still exist and be empty. Stdout must be empty. Failure stderr must be the compact diagnostic array with fields in `code,path,start,end,message` order and one final LF; success with no warnings has empty stderr, and success with warnings has that same array containing only the warning records. Exit status, stderr bytes, output inventory, and publication inventory are all checked.

For a successful case, `expected.json` lists artifact names whose exact expected bytes live under `expected/`. The adapter writes those files under its output directory and also writes `report.json`, a canonical JSON object containing the actual `page_url` and `asset_url` values when the case pins them. The report is harness metadata derived from the adapter's publication result, not a new compiler artifact. The runner checks the published page and asset paths, exact published asset bytes, and rejects extra paths, symlinks, and non-regular entries. Page shell and HTML bytes remain outside this fixture's scope.

The runner verifies the manifest before starting any adapter and gives each process a 10-second timeout. Its tests use fake adapters to exercise exact success, diagnostic and warning mutations, artifact mutations, forbidden failure outputs, route mismatches, timeouts, and verification-before-invocation. Passing fake-adapter tests establishes harness behavior only; compiler conformance requires a real implementation adapter.

To add a case, add its files, update `manifest.json` with UTF-8 path order, sizes, and SHA-256 hashes, then run the verifier and executable harness tests. The manifest covers every file under `cases/`; `README.md`, `run.py`, `test_run.py` and `verify.py` are not part of the manifest inventory.
