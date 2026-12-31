<img src="assets/icon.svg" width="64" height="64" alt="">

# Blood Mark

> **Bloodmark** is a publishing engine. Just as the Markdown engine turns Markdown into HTML, Bloodmark turns Blood-syntax data records (`.bmark`: typed documents, fragments, includes, components) into processed output — HTML pages plus structured targets (body/provenance/dependency/source artifacts). It powers sites on its own; Markdown is a peer front door, not a prerequisite or a conversion step.

Blood Mark is the shared language and publication contract for that engine: `.bmark` files use a closed, data-only subset of Blood syntax. This repository contains the [specification](SPEC.md), [workplan](WORKPLAN.md), linked contracts and shared test data for the Blood and Zig Boris implementations. Neither compiler is included here. The normative contract text and fixture bytes are frozen at tag `bloodmark-m0-freeze-1` (`7c8ca44`); [FREEZE.json](FREEZE.json) records the current tree's contract hashes and fixture corpus digest.

## Documentation map

- **Normative contracts:** [SPEC.md](SPEC.md), [PUBLICATION-CONTRACT.md](PUBLICATION-CONTRACT.md), [IR-CONTRACT.md](IR-CONTRACT.md), [RECIPE-CONTRACT.md](RECIPE-CONTRACT.md), [RENDER-CONTRACT.md](RENDER-CONTRACT.md), [parser-contract/README.md](parser-contract/README.md) and [inline-contract/README.md](inline-contract/README.md).
- **Status and evidence:** [WORKPLAN.md](WORKPLAN.md) tracks milestones and open gates; [host-checks/README.md](host-checks/README.md) and [oracle/README.md](oracle/README.md) record host and oracle evidence; [acceptance/README.md](acceptance/README.md) defines acceptance and recovery checks.
- **Historical rationale (non-normative):** [DESIGN.md](DESIGN.md), [LANGUAGE-PROPOSAL.md](LANGUAGE-PROPOSAL.md), [INTEGRATION-PROPOSAL.md](INTEGRATION-PROPOSAL.md), [ACCEPTANCE-PROPOSAL.md](ACCEPTANCE-PROPOSAL.md), [REVIEW.md](REVIEW.md) and the `*-REVIEW.md` records beside fixture packs.

## Verify the contracts

Use Python 3.11 or newer, Node with Playwright and a local Chrome or Chromium executable. The browser test defaults to Google Chrome on macOS. Set `CHROME_PATH` for other installations. From the project root run

```sh
python3 -m venv /tmp/bloodmark-checks
/tmp/bloodmark-checks/bin/python -m pip install -r ir-contract/requirements.txt
npm install --prefix /tmp/bloodmark-checks --no-save playwright@1.66.1
NODE_PATH=/tmp/bloodmark-checks/node_modules /tmp/bloodmark-checks/bin/python verify.py
```

The checks cover [parser fixture integrity](parser-contract/README.md), [pinned upstream data](upstream/README.md), [IR structure](ir-contract/README.md), canonical bytes and provenance, [acceptance comparator mutations](acceptance/README.md), [keyboard interactions](RENDER-CONTRACT.md) and the [frozen corpus manifest](FREEZE.json). They run offline after setup. A passing run establishes fixture and harness consistency. Compiler conformance requires independent builds against reviewed expectations.

## Running an implementation

The [syntax protocol](parser-contract/PROTOCOL.md), [Markdown runner](upstream/README.md#running-an-implementation) and [publication adapter](acceptance/README.md#adapter-protocol) each take an external executable. They compare different outputs. Passing a syntax case does not establish publication validity. The [publication validation snapshots](publication-cases/README.md) pin additional diagnostic spans separately.

The combined checks verify [the IR and rendering baseline](goldens.json) before running the tests. Treat changes to expected files and their hashes as contract changes requiring independent review. Preserve exact line endings when editing fixtures, especially the CRLF [roundtrip page](ir-contract/roundtrip/inputs/pages/roundtrip.bmark).

The [recipe oracle](recipe-contract/README.md#pinned-seam) runs separately with Zig 0.17.1 and a local Boris repository. It tests the existing Cooklang adapter at its own revision. It does not certify the complete publication pipeline.

## Host checks

The [isolated Blood gate](host-checks/README.md) runs the host test suite and build. Its [legacy comparison](host-checks/README.md#legacy-comparison) builds both hosts and invokes their pinned differential runner. These commands need local source repositories and toolchains. They are separate from the offline check because building can fetch locked dependencies.

The Milestone 0 legacy gates run separately: `python3 oracle/run.py` exports the pinned Zig oracle and exercises self-identity and the real-compiler stdout mutation gate, `python3 host-checks/check_mutations.py` exercises comparator mutations, and `python3 host-checks/parity.py` runs the pinned legacy comparison. See [the oracle notes](oracle/README.md) and [host checks](host-checks/README.md).

## Native Blood implementation

The syntax parser, root metadata checks and first typed IR slice live in the [Boris Blood host](https://github.com/drawmeanelephant/boris-blood/tree/cc1cc62e064c37e54522e62a85b403d6724ca409/packages/core) under `packages/core/bloodmark*.blood`. Run `python3 host-checks/implementation.py --parity` with the local host repositories and toolchains described in the [implementation guide](host-checks/IMPLEMENTATION.md). This builds the pinned implementation and runs the typed fixture tests, all 34 syntax fixtures and the black-box parser tests before legacy comparison.

The [Markdown probe](host-checks/IMPLEMENTATION.md#markdown-engine-measurements) exercises the host library directly. The [inline fixtures](inline-contract/README.md) cover the separate page compiler integration tracked in [issue #1](https://github.com/drawmeanelephant/bloodmark/issues/1). The isolated issue #1 Markdown and inline slice is [boris-blood PR #189](https://github.com/drawmeanelephant/boris-blood/pull/189); its Blood, Parity, parity-matrix and verify-matrix CI checks passed against the frozen fixtures. Site graph (#2) and publication CLI/recovery (#3) remain parked in [PR #188](https://github.com/drawmeanelephant/boris-blood/pull/188); no end-to-end publisher or cross-host conformance is claimed yet.

To compile a structured page and inspect its HTML, body, provenance, dependencies and source registry, follow the [single-page example](host-checks/IMPLEMENTATION.md#single-page-structured-inspection). The example leaves the publication tree untouched.

To keep an executable, follow [the parser protocol](parser-contract/PROTOCOL.md#native-blood-command). A built probe reads one document or fragment on stdin and emits the syntax tree or first syntax error. For example, run `.build/markprobe < acceptance/cases/01-success/source.bmark` from the project root if the probe is installed there. This syntax-only entry point does not publish a site.
