# Independent clean-publication fixture review

## Scope and independence

A separate worker agent reviewed the two-scenario clean-publication candidate pack at base `9ebb30d`, including `build-scenarios.json`, the shared schema and startup sentinels, `../recovery_build_verify.py`, `BUILD.md`, the acceptance and recovery protocol documentation, `verify.py`, and manifest integration. The reviewer edited no files, inspected no sibling repository, used no network, and ran no host compiler. Future runner activation, failure and interruption packs, invalid types, concurrency, real rendering, and host conformance were explicitly outside scope.

## Independent findings and resolution

The initial ruling was **REQUEST CHANGES** for two documentation issues:

1. The acceptance protocol called `scenarios.json` the canonical manifest without defining the status of the separate build manifest. The documentation now defines `build-scenarios.json` as a hash-verified, **non-active candidate overlay**. It provides no executed acceptance coverage until the existing runner and comparator explicitly load it as scenario input. The activation PR will load the reviewed file separately and update semantic verification and documentation together. Issue #3 closure requires every required pack to be active, not merely present as an overlay.
2. The shared startup README truncated the documented `old.txt` sentinel bytes. The integrator corrected that value and also corrected the analogous `new.txt` documentation truncation. The exact values are now `6f6c64206f75747075740a` for `old output\n` and `6e6577206f75747075740a` for `new output\n`. No scenario JSON changed.

The reviewer independently confirmed:

- Exact initial and final `O`/`S`/`B` trees, complete typed inventories, explicit parents, empty directories, path ordering, and sentinel bytes.
- Twelve ordered trace events for first publication and sixteen for replacement, including the distinct backup and cleanup operations only where required.
- Exit-0 success outcomes, empty streams, empty content and artifacts, and final `O1` with no stage or backup.
- Independent canonical-byte reproduction and Draft 2020-12 schema validation for the schema and both scenario manifests.
- Semantic derivation of IDs, adapter selector, initial states, outcomes, streams, trees, and traces rather than trusting fixture expectations.
- Built-in mutations plus eleven additional reviewer probes covering initial bytes, final stage and backup, streams, raw status, artifacts, sequence numbers, and removed render, stage, and cleanup events.
- Manifest inventory, ordering, sizes, and hashes at review time, plus resolution of local documentation links and anchors.
- Coherence of successful `render` and `stage-write` trace pairs and the explicit fake-adapter `--fixture-stage O1` selector with the candidate protocol.

## Approval and evidence boundary

A follow-up independent review on 2026-12-31 returned **APPROVE** with no remaining fixture-review blocker. This approval covers the two clean-publication fixtures and their verification and documentation only. It does not activate the overlay, implement build-mode runner or comparator support, freeze the candidate, or establish real host or compiler conformance.
