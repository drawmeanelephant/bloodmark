# Blood Mark: path to implementation

Status: Milestone 0 normative contract baseline and fixture corpus frozen at tag `bloodmark-m0-freeze-1` (`7c8ca44`); `FREEZE.json` pins the current tree's contract hashes and fixture corpus. Implementation milestones and remaining release gates are tracked below. [DESIGN.md](DESIGN.md) and the three proposal files are historical rationale; [REVIEW.md](REVIEW.md) records the independent review findings and follow-up resolutions.

Current implementation status: the isolated issue #1 Markdown and inline formatting slice is [boris-blood PR #189](https://github.com/drawmeanelephant/boris-blood/pull/189). Its Blood, Parity, parity-matrix and verify-matrix CI checks passed on 2026-12-31, and its local CI run reported 338/338 tests plus CommonMark 652/652, GFM 23/23, inline-contract 11/11, parser-contract 34/34 and structured checks. Site graph (#2) and publication/recovery (#3) remain parked in bundled [PR #188](https://github.com/drawmeanelephant/boris-blood/pull/188); there is no end-to-end publisher or cross-host conformance evidence yet.

## Definition and project boundary

`SPEC.md` and `README.md` carry the authoritative shared definition:

> **Bloodmark** is a publishing engine. Just as the Markdown engine turns Markdown into HTML, Bloodmark turns Blood-syntax data records (`.bmark`: typed documents, fragments, includes, components) into processed output — HTML pages plus structured targets (body/provenance/dependency/source artifacts). It powers sites on its own; Markdown is a peer front door, not a prerequisite or a conversion step.

The primary implementation is `drawmeanelephant/boris-blood`. The Zig implementation in `drawmeanelephant/boris` must be able to implement the same complete feature corpus through its own adapter. Existing Boris behavior remains a separate compatibility profile: legacy parity gates existing supported inputs and does not gate new Blood Mark features by conversion or equivalence. A missing new front door is integration work, not a Zig Boris bug; file an issue there only for a reproducible breach of an existing documented contract.

The language and artifacts are portable contracts, not a shared ABI. Do not silently alter the existing Boris graph schema. New body and dependency artifacts have explicit schemas and versions. The existing Zig compiler is an oracle for supported existing inputs; independently reviewed fixture expectations are the referee for new functionality until Zig implements it.

## Contract decisions

[Source rules](SPEC.md) use syntax-only Blood records, structured inline content and distinct fragment roots. The [publication profile](PUBLICATION-CONTRACT.md) isolates whole-tree discovery, validates needs and assigns routes before rendering. [Portable IR](IR-CONTRACT.md), [recipe mapping](RECIPE-CONTRACT.md) and [rendering](RENDER-CONTRACT.md) define the shared adapter boundary. The older proposal documents record design history. [REVIEW.md](REVIEW.md) tracks the independent review findings and their follow-up evidence.

## Ordered deliverables

1. Resolve the Blood typing decision, exact source grammar, page and fragment discovery, inline content and needs rules; prove examples with the pinned Blood compiler if actual type-checking is required.
2. Specify complete body and dependency schemas, source maps, canonical encoding, diagnostics, URL and routing rules. Define the exact host seams and behavior for mixed-format sites.
3. Specify exact rendering and island behavior, accessibility, recipe mapping and every extension profile; do not assume Oliver or the Blood Markdown scaffold already implements it.
4. Independently author, review and pin the fixture corpus, including input bytes, semantic artifacts, expected diagnostics and output bytes. Pin toolchains and upstream corpus data, and prove the comparison harness detects mutations.
5. Give Luna one bounded Blood implementation milestone at a time, with reviewed immutable acceptance cases and exact commands. Preserve legacy oracle parity throughout.
6. Implement the Zig adapter against the same required fixtures, and gate both implementations on cross-host semantics and body bytes as well as the independent goldens.

No milestone is ready for implementation until its contract and expected fixtures are complete. A green legacy oracle result alone cannot establish Blood Mark conformance.

## Native implementation checkpoint

The [first Blood IR slice](host-checks/IMPLEMENTATION.md) implements canonical serialization of a limited body vocabulary, provenance, dependency and source artifacts in the Blood host. Its typed integration cases compare eight reviewed artifact byte strings. The [independent offset review](ir-contract/roundtrip/REVIEW.md) corrected the root and format spans using the original Document record. Expand reviewed IR coverage before claiming the entire milestone. The [Blood syntax parser](parser-contract/PROTOCOL.md#native-blood-command) now reads byte input into a preorder tree and preserves the spans of fields, literals and containers. Its separate root validator checks Document and Fragment fields, required values, ID syntax, nonempty titles and tags, tag uniqueness, array types and top-level array limits.

The [structured inspector](host-checks/IMPLEMENTATION.md#single-page-structured-inspection) now expands includes, checks declared needs, lowers a single page to typed IR and emits provenance and HTML. The acceptance pair and roundtrip and Pony cases run from source. Remaining work includes Markdown, citations, cross-page resolution, other components, publication and the Zig adapter.

## Contract checkpoint

Run [the combined checks](README.md#verify-the-contracts) using `verify.py`. The syntax, upstream Markdown and publication runners can now invoke external implementation commands. The combined offline suite exercises the harnesses and pinned fixture expectations. It does not invoke either host.

- **Syntax and Markdown.** 34 parser cases have an [independent audit](parser-contract/review.md). The pinned corpus includes all 652 CommonMark and 23 selected GFM examples. The runners reject nonzero exits including both upstream-disabled task cases.
- **Portable IR.** [Schema and semantic checks](ir-contract/README.md) cover canonical bytes, pointer coverage, graph endpoints, source registry, repeated include and endnote ordering. [Roundtrip inputs](ir-contract/roundtrip/README.md) exercise CRLF, a multibyte scalar, an escaped newline and merged Text origins across an include. The [Pony case](ir-contract/pony/body.html) fixes footer order after endnotes.
- **Publication.** Two complete starter adapter cases check success and title mismatch. Forty [validation snapshots](publication-cases/README.md) cover routing, dependency, heading-ID, URL/HTML-policy, source/citation and component decisions. The headless Chrome test loads the full component fixture with the checked-in CSS and CSP.
- **Recipes.** The eleven [recipe fixtures](recipe-contract/README.md) pass offline integrity checks for adapter Markdown, facets, page HTML, source mapping, frontmatter rejection and reference diagnostics; the pinned seam check passes separately against an isolated export of the Cooklang revision. The legacy oracle uses a different pin.

## Remaining release gates

1. The frozen contract baseline is [goldens.json](goldens.json) and tag `bloodmark-m0-freeze-1` (`7c8ca44`). [FREEZE.json](FREEZE.json) pins the current tree and reports revision `bloodmark-m0-freeze-1-editorial` after documentation-only cleanup. The replacement/recovery state machine has an [independent static review](acceptance/RECOVERY-REVIEW.md) whose resolutions passed independent re-check. The [recovery-only startup fixture pack](acceptance/recovery/README.md), [clean publication fixture pack](acceptance/recovery/BUILD.md) and [pre-commit failure fixture pack](acceptance/recovery/FAILURE.md) each have independent fixture approval and an active, mutation-tested runner and comparator; the existing runner and comparator execute all fourteen reviewed scenarios (8 startup, 2 clean-build, 4 pre-commit failure). Remaining recovery gates: author and independently review the commit/rollback, broader cleanup, interruption, invalid-type, and concurrency packs and activate them in the same runner and comparator before host capability tests. Full Markdown and GFM serialization goldens and real host conformance remain implementation gates under SPEC section 8.
2. Verify host invocation, real output trees, screen-reader behavior, toolchain provenance and repeated clean builds. Use the [differential host runner](host-checks/COMPARISON.md) for identical-input comparisons and provenance; no paired new-profile host result is recorded yet. Test the legacy profile separately from new language conformance.
3. Give a different implementer one bounded Blood milestone after its gates are ready. The syntax adapter is separate from the production CLI. Run both host implementations on identical reviewed inputs before claiming parity.

## Host evidence from 2026-12-26

On macOS arm64, the [isolated Zig oracle](oracle/README.md) passed 83/83 self-comparisons and detected a real-process stdout mutation. The [Blood build](host-checks/results.txt) passed 117/117 tests with 29 lint advisories. Both clean builds passed [432/432 legacy comparisons](host-checks/parity-results.txt) in the pinned `--m2` profile. The [supplemental mutation checks](host-checks/check_mutations.py) cover diagnostic ordering and missing paths. Full default HTML parity, raw stream comparison, cross-platform builds and new-profile compiler runs remain open.
