# Pre-commit failure fixtures

Status: non-active candidate fixture overlay with [independent review approval](FAILURE-REVIEW.md) on 2026-12-31. This pack covers validation, rendering, and staging-write failures before the commit point, plus first publication with an observable partial stage. It includes one stage-cleanup precedence case needed to preserve that partial evidence. Commit/rollback failures, broader cleanup variants, interruption, invalid path types, and concurrency remain outside this pack. It is not compiler-conformance evidence and does not freeze the recovery contract.

## Files and verification

- `failure-scenarios.json` contains four hand-authored expectations using `bloodmark-recovery-scenarios/1` and the extended `schema.json`.
- `../recovery_failure_verify.py` independently derives initial states, reviewed content, final trees, streams, outcomes, and traces. Mutation tests reject changed trees, content, traces, outcomes, fault points, adapter arguments, noncanonical encodings, and manifest changes.
- `schema.json` adds optional scenario-level `initial_content` and `initial_artifacts` typed trees. Existing startup and clean-build manifests omit them and retain their reviewed bytes. This failure pack requires both fields.
- `failure-scenarios.json` is a **non-active candidate overlay**. Its bytes and the schema are hash-verified, but the active runner and comparator do not load it as scenario input. The following activation slice must load it separately through `../recovery_scenarios.py` and materialize `initial_content` and `initial_artifacts` before adapter invocation. Until then, these four cases provide no executed acceptance coverage.

After the repository setup, run from the repository root:

```sh
/tmp/bloodmark-checks/bin/python acceptance/recovery_failure_verify.py
```

The combined `verify.py` suite runs this verifier while the active runner remains at the existing ten startup and clean-build scenarios.

## Reviewed content and sentinel trees

Content roots contain `pages/` and `pages/hello.bmark`. The valid source is byte-identical to `acceptance/cases/01-success/source.bmark`. The validation-failure source is byte-identical to `acceptance/cases/02-heading-title-mismatch/source.bmark`; its only semantic difference is Heading text `Other` instead of `Hello`. Every invocation must leave its input content unchanged and its initially empty artifact directory empty.

The validation stderr is byte-identical to `acceptance/cases/02-heading-title-mismatch/diagnostics.json`: one compact `EHEADING` diagnostic for `pages/hello.bmark`, span 137–144, message `first heading text must equal the document title`, and one final LF.

`O0` reuses the reviewed old-output sentinel. The partial-stage sentinel `s` is distinct from the complete uncommitted stage `S1` in the reviewed recovery matrix:

| Tree | Entries |
|---|---|
| `O0` | `empty-old/`; `nested/`; `nested/old.bin` = `00ff0a`; `old.txt` = `6f6c64206f75747075740a` (`old output\n`). |
| `s` | `nested/`; `nested/new.bin` = `fe00`; `new.txt` = `6e6577206f7574` (`new out`). |

The `s` tree omits `empty-new/` and truncates both `O1` files, so it is explicitly partial rather than another complete stage.

## Deterministic adapter boundary

Every invocation uses mode `build`, ID `build`, and base adapter arguments `--fixture-stage O1`. These remain deterministic test-double selectors, not production CLI options. The first-publication case adds `--fixture-partial-stage s`. Fault points are `validation`, `render`, `stage-write`, and the composite `stage-write-cleanup`.

Validation fails after `build-started` and before `render`. Render fails at its attempt before `stage-write`. The replacement stage-write case fails at its attempt after successful `render` and before writing new stage bytes. For those three cases, mandated cleanup finds `S` absent. [The candidate contract](../../PUBLICATION-CONTRACT.md#build-commit-and-cleanup) now defines this as a successful no-op with attempt/complete events that preserves the pending outcome.

The first-publication composite fault writes the exact `s` tree during the `stage-write` attempt and then fails that operation. The following `stage-cleanup` attempt fails without mutating `s`, so the final post-process snapshot directly captures the partial tree. The `stage-cleanup` host record supersedes the pending `stage-write` outcome under the existing precedence rule. No intermediate snapshot is claimed; the final `S = s` inventory is the observable evidence that a partial first-publication stage was never promoted.

No scenario performs backup or install. Host failures emit exactly one compact host record with fields `kind`, `operation`, `message`, the message `host operation failed: OPERATION`, and one final LF.

## Scenario expectations

| Scenario | Initial `O` / `S` / `B` | Content and fault | Expected final state and outcome |
|---|---|---|---|
| `build-02-validation-failure` | `O0` / absent / absent | Invalid source; `validation` | `O0` / absent / absent; `content-failure`, exit 1, exact `EHEADING` array. |
| `build-03-render-failure` | `O0` / absent / absent | Valid source; `render` | `O0` / absent / absent; `host-error`, exit 2, exact `render` record. |
| `build-04-stage-write-failure` | `O0` / absent / absent | Valid source; `stage-write` | `O0` / absent / absent; `host-error`, exit 2, exact `stage-write` record. |
| `build-05-first-partial-stage` | absent / absent / absent | Valid source; `stage-write-cleanup` | absent / `s` / absent; `host-error`, exit 2, exact `stage-cleanup` record. |

All expect empty stdout and artifacts, unchanged content, and no backup or install events. The first three preserve `O0` exactly; the first-publication case preserves the exact partial `s` for retry evidence and never creates `O`.

## Exact traces

Canonical trace keys are `event`, `operation`, `sequence`; sequence numbers are consecutive from zero. Every trace starts with `lock-acquire` attempt/complete at 0–1 and `path-preflight` attempt/complete at 2–3.

| Scenario | Remaining events after preflight |
|---|---|
| `build-02-validation-failure` | `recovery-complete` 4; `build-started` 5; `stage-cleanup` attempt/complete 6–7. |
| `build-03-render-failure` | `recovery-complete` 4; `build-started` 5; `render` attempt 6; `stage-cleanup` attempt/complete 7–8. |
| `build-04-stage-write-failure` | `recovery-complete` 4; `build-started` 5; `render` attempt/complete 6–7; `stage-write` attempt 8; `stage-cleanup` attempt/complete 9–10. |
| `build-05-first-partial-stage` | `recovery-complete` 4; `build-started` 5; `render` attempt/complete 6–7; `stage-write` attempt 8; `stage-cleanup` attempt 9. |

Failed `render` and `stage-write` operations have no complete event. The first-publication `stage-cleanup` also has no complete event; the other cleanup operations complete successfully, including the normative absent-`S` no-ops. Validation has no render or stage-write event. Trace-file bytes are the canonical serialization of each array with one final LF. Later commit, rollback, broader cleanup-failure, and interruption packs must extend the manifest, semantic verifier, runner, comparator, and independent review together before activation.
