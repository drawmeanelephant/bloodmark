# Independent review: Blood Mark candidate contracts

## Follow-up after the independent review

The findings below describe the snapshot reviewed. See [WORKPLAN.md](WORKPLAN.md) for current status. B1 now has a single rendering rule and a [case with Pony before a note reference](ir-contract/pony/source.bmark). B3 now has an [include and span fixture](ir-contract/roundtrip/README.md), key-order stability checks and graph and endnote mutations. The starter comparator already compared provenance bytes exactly. The missing evidence was richer source coverage and real compiler output. The full verifier passes with the documented dependencies installed.

## Readiness at review time

**Milestone 0: not ready.** The CommonMark and selected GFM source corpora are checked in and their integrity verifier passes. The required isolated Boris oracle gate is not present: `SPEC.md` points to `scripts/parity.py`, but there is no `scripts/` directory or parity harness in this workspace. The acceptance directory has no `oracle-self-identity` or `oracle-mutation-detection` cases. `RECIPE-CONTRACT.md` has a narrow recipe probe, but it does not satisfy the whole existing-Boris parity gate.

**Milestone 1: not ready.** There is a JSON Schema and structural example runner, plus one starter publication success and one heading mismatch case. The starter does not cover the named `ir-schema-golden`, `ir-span-roundtrip`, or `ir-stable-bytes` gates. `ir-contract/README.md` explicitly says its examples are readable, noncanonical JSON and that its provenance example does not claim full coverage. The one success fixture exercises a simple heading, paragraph, and Pony; it cannot demonstrate span round-tripping, normalization, graph edge ordering, note numbering, or canonical serialization. These are contract/fixture gaps, not implementation failures.

I ran the available checks. `upstream/tools/verify.py`, `parser-contract/verify_fixtures.py`, and `acceptance/compare.py --self-test` pass. `python3 verify.py` currently stops at the IR validator because `jsonschema` is not installed in this environment; `README.md` documents installing the pinned requirements first. No compiler exists in this workspace, so none of these results establishes implementation conformance.

## Blocking findings

### B1. Pony position has three incompatible meanings

- `SPEC.md` §7 says to render Pony “at its authored position before appended endnotes.”
- `IR-CONTRACT.md` §2 says Pony remains at its semantic source position, while the same sentence says rendering collects it after endnotes.
- `RENDER-CONTRACT.md` says the endnote list precedes Pony and Pony is collected and rendered once at the end.

**Minimal repro:** a page body `[Heading, Pony, Paragraph, Note]` has at least two plausible outputs: Pony in place before the paragraph and endnotes, or paragraph, endnotes, then Pony. The IR order and source provenance cannot resolve which byte sequence is correct.

**Resolution:** choose one tail rule and state it once normatively. The render contract and current starter HTML imply “collect Pony and append it after endnotes”; update SPEC §7 and make the IR clause describe source order as semantic provenance only, not rendered order. Add a golden with Pony between two blocks and at least one endnote so the ordering is observable.

### B2. Milestone 0 names an absent oracle gate

`SPEC.md` §8 requires `scripts/parity.py` and its self-tests. Neither that path nor another legacy parity harness exists here. Its own text says the older probe can write to a checkout and ignore failures, so it cannot serve as the new gate. The milestone therefore has no runnable test for the primary legacy compatibility requirement.

**Minimal repro:** follow the SPEC instruction to run `scripts/parity.py`; the file is absent. Even if the upstream corpus verifier passes, that says nothing about Zig Boris matching itself or detecting altered outputs.

**Resolution:** add the isolated-export harness, pin the oracle commit and exact selected inputs/outputs, and check in mutations for changed bytes, missing path, exit status, and diagnostic order. Run identity twice in clean directories and record the invocation/output contract before calling M0 ready.

### B3. Milestone 1 acceptance does not freeze the advertised IR behavior

The starter corpus currently has two cases, and `ir-contract/README.md` disclaims full provenance coverage and canonical byte coverage. Yet M1 requires schema, span round-trip, and stable-byte goldens. A schema-valid artifact alone cannot prove JSON pointer coverage, source-map semantics, ordering, or exact canonical bytes.

**Minimal repro:** mutate the expected provenance by removing `/blocks/0/children/0/text`, or serialize the same body with a different JSON key order. The starter comparator has no fixture that should reject either mutation as an IR conformance failure.

**Resolution:** add independently reviewed IR fixture pairs for nested source strings/escapes, merged text origins, repeated include chains, all sidecar pointer coverage, sorted dependency edges, and exact canonical body/dependency/source/provenance bytes. Make M1 gate those fixtures, not just the validator's positive/negative schema examples.

## Follow-up contract clarifications

1. **Keep diagnostics and schemas in sync.** `PUBLICATION-CONTRACT.md` phase 3 assigns duplicate source IDs `ECITATION`, while SPEC's closed source schema only says IDs are globally unique. Add the exact source-ID diagnostic location/message and a collision fixture. Also state explicitly that exact needs duplicate/sort errors are deferred to phase 6 despite `SPEC.md` describing `needs` as duplicate-free and sorted.
2. **Separate parser fixture integrity from grammar conformance.** The parser contract correctly says its verifier checks fixture integrity only. Keep that limitation prominent in the milestone table and require independent expectation review; the passing 34-fixture checksum is not evidence that the grammar expectations are right.
3. **Freeze the production serialization surface.** `PUBLICATION-CONTRACT.md` fixes diagnostic JSON but leaves shell/CSS bytes and interrupted replacement recovery open; `RENDER-CONTRACT.md` also leaves complete page shell and common Markdown serialization open. This is acceptable before later milestones, but M1/initial integration must not claim full publication-byte determinism until those bytes and failure semantics are covered.

## Summary

The proposals are coherent enough to continue contract work, but **Milestones 0 and 1 are not ready for implementation handoff as gates**. B1 is a normative contradiction that should be fixed before any Pony renderer or golden is authored. B2 and B3 are missing acceptance infrastructure and fixtures; the current integrity checks pass only for the artifacts they actually inspect.

B2 follow-up. The [isolated oracle runner](oracle/README.md) now exports the pinned parity harness from the Blood host. The [legacy host checks](host-checks/README.md) document independent comparison and mutation results. The pinned comparator still compares decoded lines and cannot certify exact raw stream bytes.
