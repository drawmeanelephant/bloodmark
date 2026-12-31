# Independent startup fixture review

## Scope and independence

A separate worker agent reviewed the candidate eight-scenario recovery-only startup pack in this directory, its structural schema and semantic verifier, and the manifest integration against `PUBLICATION-CONTRACT.md` and `acceptance/README.md` at `b914533` plus the proposed fixture changes. The reviewer edited no files, inspected no sibling repository, and ran no host compiler. Later build, commit-fault, interruption, invalid-type, and concurrency packs were explicitly outside scope.

## Independent findings

The initial ruling was **REQUEST CHANGES** for one documentation defect: the README's `S1/new.txt` sentinel was written as `6e657720737461676500a`, which has an odd number of hexadecimal digits and does not decode to `new stage\n`. The scenario JSON already contained the correct value at every relevant pointer.

The reviewer independently confirmed:

- All eight initial and final `O`/`S`/`B` states against the startup table.
- Complete typed inventories, explicit parents and empty directories, UTF-8 path ordering, and sentinel bytes.
- Byte-identical `O0` and `B0` trees and explicit complete-backup provenance attestations exactly where initial `B` is present.
- Seven exit-0 success outcomes with empty streams, and the all-present exit-2 `recovery-error` with unchanged trees and the exact host record.
- Lock, preflight, recovery-action, and `recovery-complete` trace ordering, with no `build-started` event.
- Empty content and artifact expectations.
- Canonical JSON bytes and the corrected trace key order `event`, `operation`, `sequence`.
- Draft 2020-12 schema structure, semantic startup-table derivation, mutation coverage, and manifest inventory/hash integration.

The reviewer reproduced both canonical JSON files independently with standard-library serialization. The reviewer's system Python lacked `jsonschema`, so the reviewer did not claim an executed project-validator pass. The integrator separately ran the verifier with the project's documented dependency environment; final integrated test evidence is reported with the change rather than treated as independent review evidence.

## Resolution and approval

The README now uses `6e65772073746167650a`, which decodes to `b'new stage\n'`. No scenario JSON changed. The acceptance manifest was refreshed, and the project-venv semantic verifier and acceptance comparator self-test passed after the correction.

A follow-up independent review on 2026-12-31 returned **APPROVE** with no remaining fixture-review blocker. This approval covers the eight recovery-only startup fixtures and their verification harness only. It does not approve later scenario packs, implement the scenario runner or recovery-output comparator, freeze the candidate, or establish compiler conformance.
