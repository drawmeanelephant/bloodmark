# Blood Mark acceptance starter

These independently written contract fixtures are not evidence of compiler conformance. They cover a structured page (H1, paragraph, Pony) and a publication failure whose only source difference is the H1 text. `html.html` is the body fragment from RENDER-CONTRACT; the publication shell and stylesheet are specified in RENDER-CONTRACT, but are not checked by this fragment fixture. Both sources are installed as `pages/hello.bmark` in their respective content roots.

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

The actual output path must not already exist or overlap fixture data; choose a fresh path for every run. The runner verifies the fixture manifest before creating it or starting an adapter. Each process gets an independent fresh input root, with publication and artifacts outside that root. Each invocation has a 10-second timeout. An unexpected or mismatched process status, missing expected output, extra path, modified prior tree, forbidden publication, or byte mismatch makes the command fail.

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

## Recovery scenario protocol

The [independent static review](RECOVERY-REVIEW.md) found that the starter runner could not yet express the required recovery gates. The independently approved resolutions are requirements in `PUBLICATION-CONTRACT.md`. The first [recovery-only startup fixture pack](recovery/README.md) has independent fixture approval and an implemented, mutation-tested startup runner and comparator. The [clean publication fixture pack](recovery/BUILD.md) also has independent fixture approval and an implemented, mutation-tested clean-build runner and comparator. The [pre-commit failure fixture pack](recovery/FAILURE.md) also has independent fixture approval and an implemented, mutation-tested activation in the existing runner and comparator. The remaining fixture packs and their runner support are not yet active. Before issue #3 can close, activate every required reviewed pack in the existing `acceptance/run.py` and `acceptance/compare.py`; do not create a separate parity system.

### Versioned scenarios and persistent workspaces

The active startup manifest `acceptance/recovery/scenarios.json`, active clean-build manifest `acceptance/recovery/build-scenarios.json`, and active pre-commit failure manifest `acceptance/recovery/failure-scenarios.json` use format `bloodmark-recovery-scenarios/1`; the existing runner and comparator load them separately. A later reviewed pack may use another explicitly named manifest under the same format and schema. Until the existing runner and comparator explicitly load that file as scenario input, it is a **non-active overlay**: its bytes are hash-verified, but it provides no executed acceptance coverage. Every activation must update the existing runner, comparator, semantic verification, and documentation together; issue #3 closure requires every required pack to be active, not merely present as an overlay. Pin each manifest and every expected file in `acceptance/manifest.json`. Each scenario has a unique ID, initial typed `O`/`S`/`B` trees, and ordered steps. A pack may also pin `initial_content` and `initial_artifacts` typed trees; packs that omit them default to empty directories. Activation must materialize those trees before the first invocation and preserve them in the persistent workspace. A step is either one invocation or a concurrent invocation group. Every invocation specifies:

- `build` or `recover` mode, a logical fault-point ID, and the adapter arguments needed to reproduce it;
- expected logical outcome, raw process status where portable, and exact stdout/stderr bytes;
- expected complete typed `O`/`S`/`B` trees after the invocation or snapshot barrier; and
- the expected operation/event trace.

Recovery invocations append these arguments to the starter adapter protocol:

```text
--recovery-mode build|recover --scenario-id ID --invocation-id ID --fault-point ID|none --trace-file ABSOLUTE_PATH
```

`none` means no injected fault. Each process has a distinct trace file outside the content root and `O`/`S`/`B`. The adapter writes a canonical JSON array of trace objects with fields in canonical key order `event`, `operation`, `sequence`. Sequence numbers are consecutive from zero. Events are `operation-attempt`, `operation-complete`, `recovery-complete`, `build-started`, and `barrier-reached`; `operation` contains the logical operation or barrier ID, and is null for `recovery-complete` and `build-started`. The scenario pins the exact trace bytes, so a failed recovery or lock contender can be proven not to have started a build.

Use a fresh workspace per scenario but preserve that workspace and the same `O` parent across its ordered steps. Capture complete trees, raw streams, raw status, and each process trace under a fresh actual-output root only at a quiescent point. `recover` mode acquires the lock, preflights paths, performs recovery, and stops at a deterministic snapshot barrier before any build. Success in this mode is exit 0 with empty stdout and stderr.

A concurrent group declares its member invocations, a pinned winner, a start barrier, and a capture barrier. Members start together and write independent traces. The runner must not capture shared trees while any member is running: it waits until every member has exited or reached the capture barrier, pauses any continuing winner there, captures the intermediate state, then releases the winner and captures the final state after all members exit. The pinned winner is the only publisher allowed to build; every loser returns `lock-contention` with no mutation or build.

### Typed snapshots and deterministic faults

Use one shared `lstat`-based snapshot format for fixtures, actual output, and comparison. Every entry records its relative path and type (`directory`, `file`, `symlink`, or `other`), including empty directories. Regular files also record exact bytes or a SHA-256 digest plus byte length. Symlinks record their exact stored target bytes as `target_hex`, without following or decoding the link. Other entries record a scenario-pinned kind such as `fifo` or `socket`, plus device major and minor numbers where applicable, without opening the entry. Scenario expectations determine which seeded evidence types are allowed; published output trees continue to reject symlinks and non-regular entries. Recovery expectations come from scenario-specific tree manifests, not the starter comparator's hardcoded `CASE_FILES` tuples.

Inject interruption at logical boundaries immediately before or after a rename or cleanup operation, not with a timeout. Recursive cleanup first completes its no-follow preinspection; scenarios may then inject `before-entry-remove` or `after-entry-remove` for a pinned relative path to produce a deterministic partial tree. Normalize the logical `interrupted` outcome independently of platform-specific signal statuses while retaining the raw status and partial streams. The deterministic scenario runner pins the faulting test double's cleanup order, exact partial-backup bytes, and exact post-recovery inventory. The complete-new-`O`/absent-`S`/subset-`B` invariant is supplementary host-capability evidence, not a substitute for exact scenario expectations.

### Required deterministic gates

The scenario corpus must cover:

- All eight `O`/`S`/`B` presence combinations as defensive recovery fixtures, not as claims that every combination is reachable during publication. A `B`-only fixture must satisfy the complete-backup provenance precondition; `O+S+B` is the explicit `unexpected-state` exception. Invalid-type fixtures are likewise defensive exceptions to the closed-world normal-operation model.
- Clean first publication and clean replacement.
- Validation, rendering, and staging-write failures with a seeded last good tree, plus first publication with a partial stage.
- Backup-rename failure; install failure with and without a prior tree; rollback success and failure; and stage- or backup-cleanup failure variants.
- Interruption before backup, between backup and install, and after install during per-entry backup cleanup, each followed by a recovery-only invocation.
- Failure of each recovery action, including stage removal, backup restoration, post-restore stage removal, and backup removal, followed by a successful retry.
- Regular-file, symlink, and dangling-symlink variants at each top-level path, plus nested-symlink cleanup cases. Preflight failure must cause zero mutation and no build, and cleanup must never follow a link. Symlink retargeting must be detected by the typed snapshot.
- A concurrent invocation group with two synchronized publishers targeting the same canonical `O`: only the pinned winner proceeds, and each loser returns `lock-contention` with no mutation or build.

Every invocation checks complete typed `O`/`S`/`B` inventories, every file's bytes, logical status, exact output streams, and the operation trace. Raw status is compared where portable and otherwise captured without being used as the cross-platform oracle. Expected injected host errors pass when matched; only unexpected host errors are harness failures. Real host lock mechanisms, actual signal delivery, platform symlink capabilities, power-loss durability, and file/directory syncing remain separate host-capability tests. These are required acceptance gates, not evidence that the current starter adapter or either compiler already passes them.

The contract baseline is defined by `SPEC.md`, `IR-CONTRACT.md`, `PUBLICATION-CONTRACT.md`, `RECIPE-CONTRACT.md` and `RENDER-CONTRACT.md`; the integrator records the frozen revision identifier in the Milestone 0 freeze commit. Diagnostic messages are fixture-pinned where expected outputs exist: the negative starter fixture pins `first heading text must equal the document title`, and [PUBLICATION-CONTRACT.md](../PUBLICATION-CONTRACT.md) defines publication phases, message bounds and semantic-error precedence. Remaining content-message goldens belong to later milestone fixtures. The dependency graph contains the page node and no edges. Provenance records every body object and scalar, including the root pointer; arrays have no entries. Authored scalar spans cover their source literals, and synthetic values use their enclosing construct. The source registry is empty.
