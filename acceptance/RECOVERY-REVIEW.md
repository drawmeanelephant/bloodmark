# Independent replacement/recovery contract review

## Scope and independence

A separate worker agent performed a read-only static review of `PUBLICATION-CONTRACT.md`, `acceptance/README.md`, `acceptance/run.py`, and `acceptance/compare.py` at `06178b7`. The reviewer edited no files, inspected no sibling repository, ran no compiler or test, and received no implementation from either host. Power-loss durability, file/directory syncing, and continuous reader availability were explicitly outside scope.

The initial ruling was **REQUEST CHANGES**. The basic `O`/`S`/`B` ordering was coherent under atomic same-filesystem renames, no external mutation, and serialized publishers. All eight presence combinations were covered, and no reachable `O+S+B` state was found. Path preflight, lock ordering, outcome classification, cleanup failures, and multi-invocation acceptance semantics were not yet sufficiently specified.

This document records that independent review and the subsequent contract resolutions. It is not compiler conformance evidence and does not freeze the candidate.

## Findings and resolutions

### 1. Blocker: path-type preflight could mutate evidence before rejection

**Finding:** The contract required real directories but said recovery used only presence. For example, a regular file at `O` plus a stage at `S` could cause stage removal before the invalid `O` was rejected. Dangling symlinks also made presence ambiguous.

**Resolution:** `PUBLICATION-CONTRACT.md` now requires an `lstat`-style preflight of all three paths before any mutation. Any present non-directory, including a dangling symlink, returns `recovery-error` for `path-preflight` with zero mutations and no build. Recursive stage and backup cleanup also uses no-follow traversal and fails without mutation on a symlink or non-regular entry.

### 2. Blocker: lock acquisition could race recovery

**Finding:** Recovery was required before every build, but lock acquisition ordering was unspecified.

**Resolution:** The canonical per-`O` lock is now acquired before preflight or recovery and held through recovery, build, commit, and backup cleanup. A contender returns `lock-contention` with no mutation or build. The concrete lock mechanism remains host-capability work.

### 3. Blocker: host outcomes and streams were incomplete

**Finding:** Backup, install, cleanup, recovery, and lock failures lacked complete classifications. Calling every host error a harness failure conflicted with expected fault-injection scenarios.

**Resolution:** An outcome matrix now defines `success`, `content-failure`, `host-error`, `recovery-error`, `lock-contention`, and normalized `interrupted` outcomes. Process exits are 0, 1, and 2 as applicable; raw interruption status is captured but not treated as portable. Every failed build operation maps to `host-error` after mandated cleanup or rollback unless cleanup supersedes it, explicitly including install and rollback failures. Successful recovery-only mode is exit 0 with empty streams and no build. Stdout remains empty. Content diagnostics retain their existing encoding. Host records have exact `kind`, `operation`, and `message` fields and deterministic messages without local paths or OS error strings. Expected injected errors pass when all expectations match; only unexpected host errors are harness failures.

### 4. Blocker: one-process workspaces could not test recovery

**Finding:** The starter runner destroyed each workspace after one process, captured only limited trees, and had no scenario ID, fault point, invocation ID, trace, or recovery-only mode. A normal second invocation could recover and immediately build, obscuring the recovered state.

**Resolution:** `acceptance/README.md` now specifies `bloodmark-recovery-scenarios/1`, persistent per-scenario workspaces, ordered single or concurrent steps, explicit logical faults, exact expected streams and trees, and operation/event traces. Recovery adapter arguments carry mode, scenario and invocation identity, fault point, and a distinct trace-file path. Trace records have a pinned canonical schema. `recover` mode stops at a snapshot barrier before any build. Concurrent groups have start and capture barriers and a pinned winner; shared trees are captured only at quiescent barriers, never while the winner continues running. Every invocation captures complete `O`/`S`/`B` trees, raw status, streams, and trace under a fresh actual-output root.

### 5. High: comparator entry types and arbitrary trees were unsafe

**Finding:** The starter comparator used following `is_file`/`is_dir` checks and path-only inventories. Standalone comparison could accept a symlink to an expected file, omit empty directories, and could not describe scenario-specific trees.

**Resolution:** The scenario protocol now requires one shared `lstat`-based typed snapshot format for fixtures, actual output, and comparison. It includes empty directories, entry types, regular-file bytes or hashes, exact symlink target bytes as `target_hex`, and type/identity data for other entries. It never follows links or opens non-regular entries, so symlink retargeting is detectable. Scenario-specific tree manifests replace hardcoded recovery inventories. Published trees still reject symlinks and non-regular entries. The code change remains an implementation gate; this review does not claim the starter comparator already satisfies it.

### 6. High: mandated cleanup failure was unspecified

**Finding:** Stage and backup removal could itself fail, leaving the final-state guarantee, diagnostic precedence, and exit classification unclear.

**Resolution:** Cleanup failure now stops the invocation, preserves remaining evidence, and prevents another build until successful recovery. It supersedes the pending content or host outcome and is the only error record emitted. Stage and backup cleanup have distinct operation IDs and host/recovery classifications depending on the phase.

### 7. High: interruption and partial-backup assertions were not portable

**Finding:** Raw signal statuses differ across platforms, timeout was not controlled interruption, and partial-backup cleanup order was unspecified.

**Resolution:** Faults now occur at logical boundaries immediately before or after renames and cleanup operations. Recursive cleanup completes no-follow preinspection before pinned per-entry `before-entry-remove` and `after-entry-remove` faults. The runner normalizes logical interruption while retaining raw status and partial streams; raw status is compared only where portable. Deterministic scenarios pin cleanup order, exact partial-backup bytes, and exact post-recovery inventory. The complete-new-`O`/absent-`S`/subset-`B` invariant is reserved for supplementary host-capability evidence. Timeouts are not interruption injection.

### 8. Medium: backup provenance relied on an implicit closed world

**Finding:** Presence-only restoration can promote any real directory at `B` when `O` is absent. That is valid only if `B` is known to be the complete protocol-created backup.

**Resolution:** The contract now states the closed-world precondition explicitly: only the lock holder mutates reserved paths, and restoration assumes a complete protocol-created backup. Arbitrary pre-existing or externally modified reserved content is outside the presence-only model; the contract does not claim that presence alone proves provenance. The scenario guide labels all-eight-presence and invalid-type cases as defensive fixtures, requires complete-backup provenance for `B`-only restoration, and identifies `O+S+B` as the explicit unexpected-state exception.

## Required deterministic test matrix

Notation: `O0` is the complete old output, `O1` the complete new output, `S1` a complete new stage, `s` a partial stage, `B0` a full or fixture-defined partial old backup, and `∅` absent. Every invocation checks complete typed `O`/`S`/`B` inventories, file bytes, logical status, raw status where portable, exact streams, and operation trace. Recovery means recovery-only mode or a snapshot before any new build.

| Case | Required assertion |
|---|---|
| Exhaustive startup table | All eight presence combinations follow the table as defensive fixtures; `B`-only restoration has complete-backup provenance, and all three present fails closed with no mutation or build. |
| Clean first publication and replacement | First publication leaves `O1` only; replacement leaves `O1` only with no residual stage or backup. |
| Validation, rendering, and staging failure | Seeded `O0` survives exactly; content and host outcomes remain distinct; partial first-publication stage is never promoted. |
| Backup and install failures | Backup failure preserves `O0`; install failure with no prior tree ends at `∅` after cleanup; rollback success restores `O0`; rollback failure preserves retryable evidence and maps to `host-error`. |
| Cleanup failures | Stage- and backup-cleanup failures use their pinned host outcome and precedence. Post-commit cleanup failure retains complete `O1` and never rolls back. |
| Logical interruptions | Before backup, between backup/install, and pinned per-entry backup-removal faults retain exact immediate trees and streams; recovery-only invocation reaches the exact table-mandated tree with exit 0 and empty streams. |
| Recovery-action failures | Stage removal, backup restoration, post-restore stage removal, and backup removal each stop without a build, preserve evidence, and permit a successful retry. |
| Unexpected path types | Regular files, symlinks, and dangling symlinks at each top-level path cause zero-mutation preflight failure; nested links are never followed, and symlink retargeting is detected. |
| Concurrent publishers | Barrier-synchronized publishers capture only at quiescent barriers; the pinned winner alone builds, each loser returns `lock-contention` with no mutation or build, and the final tree is one complete generation. |

Real host lock mechanisms, actual signal delivery, platform symlink capabilities, power-loss durability, and syncing remain separate host-capability tests.

## Resolution re-check

The first independent re-check returned **REQUEST CHANGES**. It confirmed the path-preflight and lock-ordering resolutions and requested general build-failure and recovery-only outcome mapping, a concrete adapter trace channel, deterministic concurrent barriers, symlink-target and other-entry identity, content-only scoping of the general `SPEC.md` negative-test rules, per-entry cleanup faults with exact partial-backup bytes, consistent raw-status qualifiers, defensive-fixture labels, and accurate pending-review status wording.

The working tree then received proposed resolutions for each of those findings. In particular, `SPEC.md` scopes source-diagnostic and no-new-tree assertions to content-validation negatives and defers host, recovery, lock, cleanup, interruption, and post-commit cases to `PUBLICATION-CONTRACT.md`.

The further independent re-check on 2026-12-31 returned **APPROVE**, with no concrete remaining correctness or determinism blockers in the contract or scenario protocol. This approval covers the contract resolutions only. Since approval, the startup, clean-build and pre-commit failure fixture packs and their runner and comparator support have been implemented and activated (fourteen scenarios). Commit/rollback, interruption, invalid-type and concurrency packs and real host runs remain open; the frozen revision is recorded by the integrator.
