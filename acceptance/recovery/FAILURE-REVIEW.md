# Independent pre-commit failure fixture review

## Scope and independence

A separate worker agent reviewed the four-scenario pre-commit failure candidate overlay at base `3bf73a7`, including `failure-scenarios.json`, `../recovery_failure_verify.py`, the extended shared schema, `FAILURE.md`, the acceptance and recovery protocols, the directly related `PUBLICATION-CONTRACT.md` clarification, and manifest integration. The reviewer edited no files, inspected no sibling repository, used no network, and ran no host compiler. Runner activation, later commit/rollback and broader cleanup packs, interruption, invalid types, concurrency, real rendering, and host conformance were outside scope.

## Findings and resolutions

The initial ruling was **REQUEST CHANGES** for two blockers:

1. The first-publication case initially used the complete `S1` sentinel and removed it during startup recovery. That did not unambiguously satisfy the required partial-stage-at-failure gate. The revised scenario starts with `O`/`S`/`B` absent and uses the composite `stage-write-cleanup` fault with `--fixture-partial-stage s`. It writes an explicit partial `s` during the failed stage-write attempt, then fails stage cleanup without mutation. Final `S = s` is directly captured, while `O` and `B` remain absent. The exact `stage-cleanup` host record supersedes the pending stage-write error under the existing precedence rule. The new `s` sentinel is explicitly distinct from complete `S1` and truncates both `O1` files.
2. Mandated cleanup of an absent `S` lacked normative outcome and trace semantics. `PUBLICATION-CONTRACT.md` now defines absent `S` during pre-commit failure cleanup as a successful no-op with attempt/complete events that preserves the pending content or host outcome. Other cleanup failures retain the existing precedence rule. The first three fixture expectations follow that rule.

The acceptance protocol also now documents optional `initial_content` and `initial_artifacts`, empty defaults for packs that omit them, and mandatory materialization before the first invocation when a pack is activated. The overlay remains non-active, and the existing ten active scenario manifests are unchanged.

## Independent checks and approval

The reviewer independently confirmed canonical JSON bytes, Draft 2020-12 validation for old and new manifests, exact valid/invalid source bytes and the `EHEADING` diagnostic span, typed-tree ordering, initial/final states, partial bytes, outcome and stream bytes, trace ordering, cleanup precedence, semantic independence, manifest inventory and hashes, and documentation links. Twenty-one additional focused mutations were rejected, including partial-byte changes, missing selectors, incorrect precedence records, failed-operation completion events, partial promotion, and removed absent-`S` cleanup completion.

A follow-up independent review on 2026-12-31 returned **APPROVE** with no remaining blocker. This approval covers the four fixtures, their verification and documentation, and the directly related absent-`S` and initial-tree protocol clarifications only. It does not activate the overlay, implement failure-runner support, freeze the candidate, or establish real host or compiler conformance.
