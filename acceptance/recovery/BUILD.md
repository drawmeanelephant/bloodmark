# Clean publication fixtures

Status: active contract fixture pack with [independent review approval](BUILD-REVIEW.md) on 2026-12-31 and implemented, mutation-tested runner/comparator support. This pack covers only clean first publication and clean replacement through the recovery state machine. It does not cover source rendering semantics, commit faults, interruption, invalid path types, or concurrent publishers; validation, rendering and staging failures before the commit point are covered by [FAILURE.md](FAILURE.md). It is not compiler-conformance evidence.

## Files and verification

- `build-scenarios.json` contains two hand-authored expectations using the existing `bloodmark-recovery-scenarios/1` format and `schema.json`.
- `../recovery_build_verify.py` independently derives the initial states, final trees, streams, outcomes, and traces from the clean-build contract. Its mutation tests reject changed trees, traces, outcomes, adapter arguments, initial states, noncanonical encodings, and manifest changes.
- `scenarios.json`, `build-scenarios.json` and `failure-scenarios.json` are separate active manifests. `../recovery_scenarios.py` verifies all three, rejects duplicate scenario IDs across packs, and supplies all fourteen scenarios to the existing runner and comparator. Future reviewed overlays remain non-active until explicitly loaded by that shared path.

After the repository setup, run from the repository root:

```sh
/tmp/bloodmark-checks/bin/python acceptance/recovery_build_verify.py
```

The combined `verify.py` suite runs this verifier in addition to the startup verifier and existing harness self-tests. The active runner and comparator now execute and compare both build scenarios. Their self-tests use an independent fake adapter to stage `O1` and perform the commit sequence; mutations must be detected in each build scenario. This establishes harness behavior only, not real rendering or host conformance.

## Deterministic adapter boundary

Both scenarios start with empty content and artifact directories and require those directories to remain empty. Each build invocation has `fault_point: "none"`, ID `build`, mode `build`, and these exact adapter arguments:

```text
--fixture-stage O1
```

This is a deterministic test-double selector for the reviewed `O1` sentinel tree, not a proposed production CLI option. A wrapper adapter can translate it to its own fixture mechanism. The selector keeps these state-machine fixtures independent of unresolved source-rendering and publication-shell behavior. No real host adapter is claimed to accept it.

For either scenario, the adapter must complete lock acquisition, path preflight, and startup recovery; emit `recovery-complete` and `build-started`; perform logical `render` and `stage-write` operations; and stage the complete `O1` tree under `S` without changing the old `O`. It then commits and cleans up as described below. Success means exit 0 with empty stdout and stderr.

## Sentinel trees

`O0` is the complete old output and `O1` is the complete new output. These are the same sentinels used by the reviewed startup pack. All parents and empty directories are explicit.

| Tree | Entries |
|---|---|
| `O0` | `empty-old/`; `nested/`; `nested/old.bin` = `00ff0a`; `old.txt` = `6f6c64206f75747075740a` (`old output\n`). |
| `O1` | `empty-new/`; `nested/`; `nested/new.bin` = `fe00ff`; `new.txt` = `6e6577206f75747075740a` (`new output\n`). |

## Scenario expectations

| Scenario | Initial `O` / `S` / `B` | Commit actions after staging | Expected final state |
|---|---|---|---|
| `build-00-first-publication` | absent / absent / absent | `install-rename` | `O1` / absent / absent |
| `build-01-replacement` | `O0` / absent / absent | `backup-rename`, `install-rename`, `backup-cleanup` | `O1` / absent / absent |

Both expect success, raw exit 0, empty streams, empty content and artifacts, and no remaining stage or backup. First publication must not emit backup operations. Replacement must preserve `O0` until `backup-rename`, install the complete `O1`, and remove the backup only after installation.

## Exact traces

Canonical trace object keys are `event`, `operation`, `sequence`; array order records chronology and sequence numbers are consecutive from zero. Attempt and complete pairs are shown as `operation [attempt, complete]`.

| Sequence | First publication | Replacement |
|---|---|---|
| 0–1 | `lock-acquire [0, 1]` | `lock-acquire [0, 1]` |
| 2–3 | `path-preflight [2, 3]` | `path-preflight [2, 3]` |
| 4 | `recovery-complete`, null operation | `recovery-complete`, null operation |
| 5 | `build-started`, null operation | `build-started`, null operation |
| 6–7 | `render [6, 7]` | `render [6, 7]` |
| 8–9 | `stage-write [8, 9]` | `stage-write [8, 9]` |
| 10–11 | `install-rename [10, 11]` | `backup-rename [10, 11]` |
| 12–13 | absent | `install-rename [12, 13]` |
| 14–15 | absent | `backup-cleanup [14, 15]` |

The exact expected trace-file bytes are the canonical serialization of each `trace` array, including one final LF. The existing runner and comparator explicitly load this manifest and compare every scenario. Issue #3 closure still requires the remaining commit/rollback, interruption, invalid-type and concurrency packs; each pack must extend the manifest, semantic verifier, runner, comparator, and independent review together.
