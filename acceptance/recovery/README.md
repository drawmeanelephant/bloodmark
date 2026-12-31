# Recovery startup fixtures

Status: active contract fixture pack with independent review approval on 2026-12-31. This pack covers only the eight defensive startup-presence states in recovery-only mode. Content failures, clean builds, and pre-commit failures are covered by the separate packs linked below; commit/rollback faults, interruption, invalid path types, and concurrent publishers remain outside the active packs. It is not compiler conformance evidence.

A separate [clean publication fixture pack](BUILD.md) with [independent approval](BUILD-REVIEW.md) covers clean first publication and clean replacement. Its reviewed build manifest is active: the existing runner and comparator load it separately and execute and compare both scenarios. The execution evidence uses fake adapters, not a real host compiler or renderer.

A [pre-commit failure fixture pack](FAILURE.md) with [independent approval](FAILURE-REVIEW.md) is active: the existing runner and comparator load it separately and materialize its initial content and artifact trees.

## Files and verification

- `schema.json` is the Draft 2020-12 structural schema for `bloodmark-recovery-scenarios/1`, including optional scenario-level `initial_content` and `initial_artifacts` trees for later packs.
- `scenarios.json` contains the eight hand-authored startup expectations.
- `build-scenarios.json` contains the separate clean-build expectations documented in [BUILD.md](BUILD.md).
- `failure-scenarios.json` contains the active pre-commit failure expectations documented in [FAILURE.md](FAILURE.md).
- `../recovery_verify.py` checks canonical bytes, schema structure, typed trees, and expectations derived independently from the startup table. Its mutation tests reject changed trees, traces, outcomes, provenance, and noncanonical encodings.
- `../recovery_build_verify.py` independently checks the clean-build manifest.
- `../recovery_failure_verify.py` independently checks the failure manifest and its mutation cases.
- `../recovery_scenarios.py` loads all three active manifests, rejects cross-pack duplicate IDs, and supplies the complete fourteen-scenario inventory to the runner and comparator.

After the setup in [the repository verification guide](../../README.md#verify-the-contracts), run from the repository root:

```sh
/tmp/bloodmark-checks/bin/python acceptance/recovery_verify.py
```

The existing acceptance runner and comparator implement the startup, clean-build, and pre-commit failure manifests. The startup semantic verifier accepts only the eight reviewed recovery-only invocations below; `../recovery_build_verify.py` independently checks the two clean builds, and `../recovery_failure_verify.py` independently checks the four pre-commit failures. Later packs must extend the schema, expectations, verifier, runner, and independent review together before activation. A separate reviewed manifest may stage a future pack as a non-active candidate overlay under [the acceptance protocol](../README.md#versioned-scenarios-and-persistent-workspaces); activation must explicitly load that manifest rather than silently skip it.

### Running the active recovery packs

After the repository setup, run an adapter and then compare its actual output from the repository root:

```sh
/tmp/bloodmark-checks/bin/python acceptance/run.py --recovery-actual /tmp/recovery-actual -- /path/to/adapter [adapter arguments]
/tmp/bloodmark-checks/bin/python acceptance/compare.py --recovery-actual /tmp/recovery-actual
```

The actual path must be fresh and must not overlap fixture data. Fixtures are verified before output creation or adapter invocation. Each scenario gets a persistent workspace for its ordered steps. Startup scenarios have one recovery-only step; clean-build scenarios have one build step. All current content and artifact directories start empty. The runner passes the standard adapter arguments, each invocation's pinned adapter arguments, and the recovery mode, scenario and invocation IDs, fault point, and trace-file arguments documented above.

Actual output is stored at `SCENARIO/steps/STEP-INVOCATION/invocation.json`, using `00-recover` for startup steps and `00-build` for clean-build steps. Each canonical record contains `artifacts`, `content`, `invocation_id`, `logical_outcome`, `raw_exit_code`, `scenario_id`, `stderr_hex`, `stdout_hex`, `trace_hex`, and `trees`. The runner derives the logical outcome from the raw exit status and stderr rather than copying the expectation. `trace_hex` is the exact trace-file byte stream; the comparator independently derives the expected bytes from the canonical `trace` array. Complete actual inventories and every record field are compared, including content, artifacts, and all `O`/`S`/`B` trees.

`acceptance/run.py --self-test` and `acceptance/compare.py --self-test` exercise both CLIs with an independent fake recovery/build adapter and all fourteen active scenarios. Mutations cover trees, streams, traces, outcomes, build events, symlinks, missing traces, timeouts, extra or missing paths, noncanonical records, and invalid fixtures in either manifest. The runner tests require tree, stream, trace, status, artifact, and symlink mutations to be detected in each clean-build scenario. These are harness tests only: the fake lock, recovery, build, and render operations are not real host lock, signal, compiler, renderer, or conformance evidence.

## Canonical encoding and traces

All scenario JSON files use the IR canonical serialization: UTF-8, object keys sorted by unsigned UTF-8 bytes, compact separators, and one final LF. Hex fields contain lowercase hexadecimal with two digits per byte.

The earlier protocol prose listed trace object fields as `sequence`, `event`, `operation`. That order conflicts with canonical key sorting. The corrected canonical field order is **`event`, `operation`, `sequence`**. Array order, not object-key order, records chronology. This clarification is part of the fixture review.

Each expectation's `trace` array is a canonical JSON value. Its exact expected trace-file bytes are `canonical_bytes(trace)`, including the final LF, so the array pins the bytes without a duplicate hex copy. Sequence numbers are consecutive from zero. Every startup trace begins with attempt/complete events for `lock-acquire` and `path-preflight`. Successful startup recovery appends `recovery-complete` with a null operation, and no startup trace contains `build-started`. Clean-build traces are pinned separately in [BUILD.md](BUILD.md).

## Typed trees

`initial` and `expectation.trees` each have exactly `O`, `S`, and `B`. A null value means absent. A non-null value is a typed node:

| Type | Required fields | Meaning |
|---|---|---|
| `directory` | `type`, and `entries` at the top level | A real directory. The root itself is implied; `entries` is a flat, root-relative inventory of every descendant, including empty directories. |
| `file` | `type`, `bytes_hex` | A regular file with exact bytes. |
| `symlink` | `type`, `target_hex` | A symbolic link with its exact stored target bytes, never followed. |
| `other` | `type`, `kind` | A non-regular entry such as `fifo` or `socket`. Device nodes also carry `device_major` and `device_minor`. |

Every descendant entry also has a root-relative `path`. Paths are unique and sorted by unsigned UTF-8 bytes. Parent directories are explicit, nested entries do not have their own `entries` arrays, and no entry may descend from a non-directory. Top-level nodes do not have `path`; descendant entries do. The semantic verifier enforces these rules and the exact allowed fields for each type.

`expectation.content` and `expectation.artifacts` use the same node format. The startup recovery-only pack supplies empty content and artifact directories and expects both to remain empty. Together with the absence of `build-started`, this checks that startup recovery did not start a build or emit artifacts. The clean-build pack also pins empty content and artifacts, as documented in [BUILD.md](BUILD.md).

## Scenario and invocation fields

Each startup scenario has `id`, `initial`, `steps`, and, whenever initial `B` is present, `backup_provenance: "complete-protocol-backup"`. That value is an explicit fixture attestation, not proof derived from presence alone. Every `B0` in the startup table is byte-identical to `O0` and represents the complete backup produced by the protocol's `backup-rename` operation.

Each startup scenario has one step:

```json
{"type":"invocation","invocation":{"adapter_args":[],"expected":{},"fault_point":"none","id":"recover","mode":"recover"}}
```

Startup `adapter_args` is empty. The clean-build pack pins `--fixture-stage O1`; later packs must pin any additional adapter arguments explicitly. `expected` contains `artifacts`, `content`, `logical_outcome`, `raw_exit_code`, `stderr_hex`, `stdout_hex`, `trace`, and `trees`. Raw exit status is compared for these portable exit-0 and exit-2 cases. The startup all-present error's stderr is exactly:

```json
{"kind":"recovery-error","operation":"unexpected-state","message":"recovery operation failed: unexpected-state"}
```

With its final LF, that record is pinned by `stderr_hex`. Host-record field order is deliberately `kind`, `operation`, `message`; this is distinct from canonical JSON key sorting.

## Sentinel trees

`O0` is the complete old output, `O1` the complete new output, `S1` a complete uncommitted stage, and `B0` the complete old backup. All directory entries below are explicit, including empty directories.

| Tree | Entries |
|---|---|
| `O0` and `B0` | `empty-old/`; `nested/`; `nested/old.bin` = `00ff0a`; `old.txt` = `6f6c64206f75747075740a` (`old output\n`). |
| `O1` | `empty-new/`; `nested/`; `nested/new.bin` = `fe00ff`; `new.txt` = `6e6577206f75747075740a` (`new output\n`). |
| `S1` | `empty-stage/`; `new.txt` = `6e65772073746167650a` (`new stage\n`); `partial.bin` = `00ff`. |

## Startup expectations

The verifier derives these results from `PUBLICATION-CONTRACT.md`, rather than from a runner implementation.

| Scenario | Initial `O` / `S` / `B` | Recovery actions | Expected final state and outcome |
|---|---|---|---|
| `startup-00-none` | absent / absent / absent | None | All absent; success, exit 0, empty streams. |
| `startup-01-stage` | absent / `S1` / absent | `stage-cleanup` | All absent; success. |
| `startup-02-output` | `O0` / absent / absent | None | `O0` preserved; success. |
| `startup-03-output-stage` | `O0` / `S1` / absent | `stage-cleanup` | `O0` only; success. |
| `startup-04-backup` | absent / absent / `B0` | `restore-backup` | `O0` only; success. |
| `startup-05-backup-stage` | absent / `S1` / `B0` | `restore-backup`, then `stage-cleanup` | `O0` only; success. |
| `startup-06-output-backup` | `O1` / absent / `B0` | `backup-cleanup` | `O1` only; success. |
| `startup-07-all` | `O1` / `S1` / `B0` | Attempt `unexpected-state`, then stop | Initial trees unchanged; `recovery-error`, exit 2, exact host record, no build. |

The `B`-only and all-present cases are defensive fixtures, not claims that those states are reachable in a correct publication sequence. Invalid-type fixtures in later packs will likewise be defensive exceptions to the closed-world normal-operation model.
