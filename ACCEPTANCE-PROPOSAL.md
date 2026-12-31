# Acceptance and rendering contract proposal

Status: historical proposal, superseded by [SPEC.md](SPEC.md), [PUBLICATION-CONTRACT.md](PUBLICATION-CONTRACT.md), [RENDER-CONTRACT.md](RENDER-CONTRACT.md) and [acceptance/README.md](acceptance/README.md). Not normative. The fixture names and family inventory below were proposed at review time; current frozen fixtures and gates are in the linked contract directories and [WORKPLAN.md](WORKPLAN.md).

## Three independent referees

1. **Upstream parsing:** pin CommonMark 0.31.2 test data by repository path and digest. Run every numbered upstream input and expected HTML in an isolated extension-free renderer, without publication validation. Do not infer from Oliver's published 652/652 result that the Blood parser passes. Test a table-looking input explicitly: enabled extensions can alter inputs outside that upstream suite. Pin the exact GFM fixture source and select the specified examples by stable example ID, after settling the profile. Run fenced-code and code-span non-recognition tests separately.
2. **Legacy Boris:** use the `boris-blood` parity infrastructure at `scripts/parity.py` and its self-tests as the starting point. Pin Zig Boris source revision `b19bccc3b3acb8be20692d6c7c32750affc982be`, Oliver revision `8ce7c34d4a57a67a8ebce6115dd26077f30e639b`, and builder version described by `docs/ORACLE.md`. Build from a clean exported source in a disposable directory with its required themes and static assets; do not run the older `scripts/oracle-diff.sh` against the developer checkout. Compare supported legacy input only, including all paths, bytes, exit statuses and diagnostics. The documented oracle binary digest varies by build directory; pin source and toolchain and record the actual digest as provenance, not as a universal identity. Do not label unsupported `.bmark` input a pass.
3. **Blood Mark:** language owners author input, expected semantic IR, HTML, diagnostics and outcome fixtures from the approved spec, independently of the implementation, then review and freeze them before coding each milestone. The same frozen corpus gates both implementations. Once both exist, byte-compare them too; agreement is additional evidence, not a substitute for reviewed expectations. Implementers must not update expected results as part of a feature change without separately reviewed contract approval.

An actual Zig Boris bug requires a reproducible violation of its existing contract at an identified revision. A missing new Blood Mark front door, or divergence caused by the explicitly new profile, is integration work, not evidence of a bug. Keep separate reports for legacy regression, new-profile conformance and unsupported features.

## Fixture bundle and harness

Proposed tree, per case: `input/` contains a complete content root and binary assets; `case.json` identifies profile and invocation; `expected/` contains exact output files; `outcome.json` records expected status and diagnostics. Include a reviewed manifest with every relative path, byte length and SHA-256, sorted by UTF-8 path bytes. Include upstream license/attribution and revision information. No snapshots generated or updated by the candidate are permitted during grading. Manifest verification precedes the suite and detects missing, changed, and unexpected expected files.

Each case runs in a fresh temporary tree, copying the exact fixture. Compare raw exit status, ordered diagnostics and complete relative output file set, then bytes of each file. Check both missing and extra files. Verify failure behavior by seeding a prior output tree with a sentinel and comparing its entire contents after failure, scoped to the Blood Mark publication contract. Distinguish failed assertion from skipped/not-supported; required cases may never skip. Do not normalize output bytes, replace paths, or discard fields during byte comparisons. If diagnostics need path-independent comparison, define and render root-relative paths in the contract rather than normalizing the actual output after the fact.

Harness self-tests MUST fail when mutating: one output byte, a path, an extra file, a missing file, status, diagnostic order, and a prior-output sentinel. Run the unmodified expected pair twice to demonstrate success; test mutations one at a time. A report records candidate build, corpus manifest digest, platform, case counts, mismatch categories, and skips. Do not count a harness test that deliberately detects a mismatch as compiler conformance.

Separately run deterministic rebuild cases with identical pinned inputs under distinct temporary roots and changed input-file creation order, `TZ`, and locale; compare actual artifacts. Run supported Linux and macOS configurations where available and report each independently. A publication-input digest must not incorporate the host's absolute path, wall clock, random value, or build-output directory. Different toolchain binaries may have different provenance hashes: compare published artifacts, not those hashes, unless the artifact contract explicitly includes them.

## Contract and fixture gates

Positive cases must establish full input-to-semantic-IR and input-to-rendered-body behavior. Add output-tree goldens only after the site shell, URL routing, output asset mapping and publication mode are specified. Exact diagnostics, phases, return statuses and source spans must be specified before negative goldens can certify their behavior. Required family inventory:

| Family | Required independent fixtures |
|---|---|
| Parser | literal escaping; Unicode and decoded-to-source span map; CRLF/LF; BOM and invalid UTF-8; duplicate/unknown/missing fields; size boundaries; executable syntax refusal |
| CommonMark and extensions | complete pinned CommonMark examples; exact selected GFM examples; extension-off table case; code and fence cases; raw HTML parser success followed by publication refusal |
| Graph and paths | valid dependency, missing/unused dependency; duplicate IDs; traversal and absolute paths; symlink escape; case-sensitive path; external URL no-network behavior |
| Includes | valid fragment; repeated inclusion; cycle; depth and expanded-size limits; transitive needs; source location in nested included file |
| Headings and links | first heading, skipped level, second H1, duplicate IDs; explicit and generated IDs; valid and missing fragment; special-character URLs; image alt and decorative image rules |
| Notes and citations | inline position in a paragraph; repeated reference and backlink; missing definition; unused note; missing bibliography source; deterministic interleaving of citation and footnote |
| Recipes | one supported ingredient, unit, timer and step; invalid input and warning policy; recipe graph reference; source span; multiple recipes if supported |
| Components | each valid component; required and unknown props; field bounds; escaping; empty/decorative alt; no-script fallback and keyboard behavior; one fixed asset per page if included |
| Publication | escaping at each text/attribute sink; exact URLs, asset paths and component bytes; last-good tree on validation failure; interrupted replacement and recovery |
| Pony | exact bytes; absent when not selected; duplicate policy; behavior under includes |
| Cross front-door | the same supported content in Markdown, Textile and Blood Mark, with comparable parsed semantics and identical output under the same profile and template |

Cross-front-door fixtures must state the semantic feature intersection. Remove only source provenance from the semantic projection, never a content property or formatting difference. Legacy Boris parity and new Blood Mark equivalence are separate suites: a stricter heading policy or changed HTML serialization must not be disguised as legacy byte parity.

## Rendering decisions that must be frozen first

For a byte-identical result, semantic HTML descriptions alone are insufficient. Before Luna implements a renderer, the spec owner must supply versioned exact byte templates and fixture inputs for every node, including:

- Text and attribute escaping, newline rules, optional-attribute omission and attribute order; HTML versus XHTML void-element syntax.
- A page-ID-to-output-path and link-to-URL mapping, percent encoding, and asset copying paths.
- Endnote numbering, merged citation ordering, backlinks, closing tags, whitespace and placement relative to the pony.
- All component element trees, labels, alt attributes and accessible names; interaction states, focus behavior and keyboard controls. A fixed island asset requires checked-in exact script bytes and a deterministic inclusion rule; "may enhance" cannot define a byte-level contract. Script-free HTML is a useful baseline but does not by itself satisfy a promised fixed-island feature.
- The boundary between a compiler-owned body renderer and the chosen site template. Pin the exact layout/template assets for each end-to-end fixture. Cross-front-door byte equality compares the same template and normalized semantic input; it does not require distinct templates to emit the same page shell.
- The policy for source spans and diagnostic messages, including decoded string escape mapping, error precedence, output stream and status codes.

A hand-authored rendering example that is already completely determined by the current proposal is the pony footer, whose expected bytes are UTF-8 for `<footer class="pony">🐎 This page has been checked by a very small horse.</footer>` followed by a single LF. This example does not settle its placement in the page, duplicate handling, or inclusion behavior: those must be frozen in a complete fixture.

## Handoff rule

For each milestone, provide Luna (1) the relevant resolved contract and source revision pins, (2) immutable fixture manifest and named mandatory cases, (3) the exact command for running the harness, and (4) allowed implementation paths. The command and paths depend on the approved integration design and cannot honestly be specified yet. If an expected result conflicts with the contract or a required dependency is unavailable, stop and surface the discrepancy; do not fabricate a new grammar, edit goldens, or turn the case into a skip. Only after this is in place is that milestone ready to implement.
