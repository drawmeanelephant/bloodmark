# Blood Mark acceptance starter

These independently written proposal fixtures are not evidence of compiler conformance. They cover a structured page (H1, paragraph, Pony) and a publication failure whose only source difference is the H1 text. `html.html` is the body fragment from RENDER-CONTRACT; the candidate publication shell and stylesheet are specified in RENDER-CONTRACT, but are not checked by this fragment fixture. Both sources are installed as `pages/hello.bmark` in their respective content roots.

Each case directory holds `source.bmark` and the expected outputs. An implementation adapter writes one directory per case under an actual-output directory. The successful case writes `status.json`, `body.json`, `dependencies.json`, `sources.json`, `provenance.json`, and `html.html`. The failing case writes `status.json` and `diagnostics.json`, and must not create `publication/`. Before the failure run, seed an existing publication tree with the contents of the fixture's `prior-tree/`; afterward copy its complete contents to `prior-tree/` in the actual case directory. This checks that the prior tree survives the failure, independently of the prohibition on a new `publication/` output. The adapter must preserve every path and byte, including unexpected entries.

## Adapter protocol

The subprocess runner invokes one adapter process per starter case. It uses a fresh temporary working directory for each invocation and passes these required arguments:

```text
ADAPTER [ADAPTER-ARGS...] --content-root ABSOLUTE_DIR --output-dir ABSOLUTE_DIR --publication-dir ABSOLUTE_DIR
```

`content-root/pages/hello.bmark` contains the fixture's exact `source.bmark` bytes. For `02-heading-title-mismatch`, `publication-dir/` is pre-populated with the complete `prior-tree/` fixture before the process starts. The adapter must leave an existing publication tree intact when publication fails. The output directory starts empty and is private to that invocation.

For `01-success`, exit with code `0` and write these exact relative files under `output-dir`: `body.json`, `dependencies.json`, `sources.json`, `provenance.json`, and `html.html`. For `02-heading-title-mismatch`, exit with code `1`, write no publication output, and write the diagnostics JSON array as the complete stderr byte stream. The expected stderr bytes are in `cases/02-heading-title-mismatch/diagnostics.json`; stdout must be empty. Success stderr must also be empty. Do not print non-diagnostic text to stderr for the failure case. The adapter must not write `status.json`, `diagnostics.json`, or `prior-tree` under `output-dir`; those names belong to the runner. Symlinks and non-regular entries in artifact or prior publication trees are rejected. The runner takes `status.json` from the actual process exit code and records `published_tree: absent` only when the seeded tree remains byte-for-byte and path-for-path unchanged. It copies the post-process publication tree into the actual case's `prior-tree/`, retaining all entries so mutations and extra paths are caught by the comparator.

Run both cases and compare them in one command:

```sh
python3 acceptance/run.py --actual /path/to/actual-output -- /path/to/adapter [adapter arguments...]
```

The actual output path must not already exist or overlap fixture data; choose a fresh path for every run. The runner verifies the fixture manifest before creating it or starting an adapter. Each process gets an independent fresh input root, with publication and artifacts outside that root. Each invocation has a 10-second timeout. A nonzero/mismatched process status, missing expected output, extra path, modified prior tree, forbidden publication, or byte mismatch makes the command fail.

From the repository root, verify fixture integrity and exercise comparator and runner mutations:

```sh
python3 acceptance/compare.py --self-test
python3 acceptance/run.py --self-test
```

Compare an implementation's output:

```sh
python3 acceptance/compare.py --actual /path/to/actual-output
```

The comparator verifies `manifest.json` first: it covers every fixture file by relative path, byte length and SHA-256, in UTF-8 path order. It then checks the complete case and output inventories and exact file bytes, including status, ordered diagnostics, provenance and the preserved prior tree. Self-tests cover repeated success, changed bytes, missing and extra files, status, a pure diagnostic-order reversal, prior-tree mutation, forbidden publication, and manifest changes. These checks exercise the harness, not a compiler.

## Required replacement and recovery gates

The starter runner does not yet inject commit failures or interruptions. Before issue #3 can close, extend this runner and comparator with fault-injecting adapters for the candidate state machine in `PUBLICATION-CONTRACT.md`; do not create a separate parity system. The required cases are:

- Validation, rendering, and staging-write failures with a seeded last good tree, comparing every original path and byte afterward.
- Interruption before backup, between backup and install, and after install during backup cleanup, followed by a fresh recovery invocation.
- Injected install failure with and without a prior tree, plus injected rollback failure followed by recovery.
- Backup-cleanup failure after the commit point, verifying that the complete new tree is retained and the error is not misreported as a validation failure.
- First publication with no prior tree, verifying that recovery never promotes a partial stage.
- Recovery failure, unexpected path types, and concurrent publisher exclusion, verifying fail-closed behavior and that no new build starts.

Each case must check complete file and directory inventories, bytes, exit classification, and output streams. These are proposed acceptance gates, not evidence that the current starter adapter or either compiler already passes them.

SPEC, IR-CONTRACT, and RENDER-CONTRACT remain proposals. Exact diagnostic wording and semantic-error precedence are not frozen; the negative fixture pins one readable message for this starter baseline. The dependency graph contains the page node and no edges. Provenance records every body object and scalar, including the root pointer; arrays have no entries. Authored scalar spans cover their source literals, and synthetic values use their enclosing construct. The source registry is empty.
