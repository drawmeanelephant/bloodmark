# Independent review record

> Current status: the normative contracts and fixture corpus are frozen at tag `bloodmark-m0-freeze-1` (`7c8ca44`). The findings and readiness snapshot below are preserved as historical records; see [WORKPLAN.md](WORKPLAN.md) for current status and open scope.

## Follow-up status

The findings below preserve the reviewed snapshot; they are historical and are not rewritten. See [WORKPLAN.md](WORKPLAN.md) for current status and open scope.

- **B1 (Pony position) is resolved in the contracts.** [SPEC.md](SPEC.md) section 7, [IR-CONTRACT.md](IR-CONTRACT.md) section 2 and [RENDER-CONTRACT.md](RENDER-CONTRACT.md) now state one tail rule: endnotes follow ordinary blocks and the Pony is rendered last, regardless of its authored position. The IR retains the authored position as semantic source position only. The [Pony case](ir-contract/pony/source.bmark) places Pony before a note reference and its [body fixture](ir-contract/pony/body.html) fixes the rendered tail order.
- **B2 (isolated oracle gate) is no longer absent.** [oracle/run.py](oracle/run.py) exports the pinned Zig Boris `b19bccc3b3acb8be20692d6c7c32750affc982be` and legacy parity harness `643ac976799cb9a1086f6725368b762c82aa4ac6`, builds in a temporary directory, runs the pinned harness self-test, and rejects a real compiler wrapper with mutated stdout; the recorded run passed 83/83 oracle self-comparisons. [host-checks/check_mutations.py](host-checks/check_mutations.py) verifies the pinned comparator rejects missing and extra paths, changed bytes, reversed stderr diagnostics and changed exit status. [host-checks/parity.py](host-checks/parity.py) runs the pinned `--m2` legacy comparison, recorded at 432/432. Remaining scope: the inherited comparator compares decoded stream lines, so raw binary stream equivalence, cross-platform rebuilds and a paired new-profile host comparison remain open.
- **B3 (Milestone 1 evidence) is covered by the frozen fixture families; M1 still needs host evidence.** The [include and span fixture](ir-contract/roundtrip/README.md), repeated-include, escape, edge, citation and Pony families are hand-authored, independently reviewed and frozen in the baseline; key-order stability checks and graph and endnote mutations were added, and the starter comparator compares provenance bytes exactly. Real compiler output against those fixtures remains required before M1 is ready.

The full verifier passes with the documented dependencies installed.

## Readiness at review time (historical snapshot)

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

Status against the current contracts:

1. **Diagnostics and schemas.** [PUBLICATION-CONTRACT.md](PUBLICATION-CONTRACT.md) phase 3 now assigns duplicate source IDs `ECITATION` at the later ID literal with message `duplicate source ID`, and phase 6 states that exact needs duplicate and sort checks are deferred from schema validation. SPEC.md sections 2 and 8 now match that phase boundary. A dedicated source-ID collision fixture remains part of the publication fixture family.
2. **Parser fixture integrity versus grammar conformance.** [parser-contract/README.md](parser-contract/README.md) keeps the integrity-only limitation explicit, [parser-contract/review.md](parser-contract/review.md) is a fixture audit rather than grammar proof, and SPEC.md section 8 now states that independent expectation review is required before the parser corpus gates Milestone 2.
3. **Production serialization surface.** [RENDER-CONTRACT.md](RENDER-CONTRACT.md) now specifies the compiler-owned page shell, stylesheet, fixed island and endnote fragments; [PUBLICATION-CONTRACT.md](PUBLICATION-CONTRACT.md) specifies diagnostic encoding and replacement/recovery outcomes; active fixture packs cover startup recovery, clean publication and pre-commit failures. Common Markdown/GFM serialization goldens, content-message goldens, and the commit/rollback, interruption, invalid-type and concurrency packs remain open, so M1 and initial integration must not claim full publication-byte determinism until those are covered.

## Summary

The proposals are coherent enough to continue contract work, but **Milestones 0 and 1 are not ready for implementation handoff as gates**. B1 is a normative contradiction that should be fixed before any Pony renderer or golden is authored. B2 and B3 are missing acceptance infrastructure and fixtures; the current integrity checks pass only for the artifacts they actually inspect.

B2 follow-up. The [isolated oracle runner](oracle/README.md) now exports the pinned parity harness from the Blood host. The [legacy host checks](host-checks/README.md) document independent comparison and mutation results. The pinned comparator still compares decoded lines and cannot certify exact raw stream bytes.
