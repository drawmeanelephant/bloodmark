# Blood Mark: historical design record

**Historical, non-normative document.** This file records the early design draft and its rationale. [SPEC.md](SPEC.md) and the linked parser, IR, publication, recipe and rendering contracts are the normative reference; where this document differs, they govern. The Milestone 0 contract baseline is frozen at tag `bloodmark-m0-freeze-1` (`7c8ca44`); see [WORKPLAN.md](WORKPLAN.md) for current status.

**Project direction:** The primary implementation target is `drawmeanelephant/boris-blood`, the Blood rewrite. Blood Mark must also be adoptable by `drawmeanelephant/boris`, the existing Zig compiler, through an explicit front-door integration. The language, fixtures, and semantic contracts are shared; parser and integration implementations may differ. This is a portability requirement, not a claim that Zig Boris already implements Blood Mark. An absent Blood Mark feature in Zig Boris is planned integration work, not automatically a bug. A bug belongs in Zig Boris when a reproducible case violates a contract that Zig Boris already claims to implement. Record the exact revision, input, expected and actual results before filing. Do not file an issue merely because its behavior differs from a new Blood Mark requirement.

Status: **historical design record, not a specification**. This document
records the architectural decisions and the draft work list. The open items are
now mapped to the current normative contracts in the final section of this file.

## Ground truth and decisions

- Boris's existing exported IR is a graph and metadata contract, not the shared
  body AST assumed in the brief. Its v0.2 contract explicitly says that full
  body text is not emitted; v0.4 adds a recipe facet. A common typed body IR
  and its serialization must be designed and versioned before front-door
  equivalence can be tested. Do not silently change the existing JSON schemas.
- Oliver reports 652/652 byte-exact CommonMark 0.31.2 examples. Boris adds its
  own frontmatter and component processing around Markdown, so that result is
  not evidence that Boris itself passes every CommonMark example unchanged.
- Zig Boris already has a closed frontmatter grammar, graph links and includes,
  `Aside` and `Details`, and a bounded Cooklang adapter. Its components are not
  the component set requested here. The Cooklang adapter handles whole files;
  embedding a recipe in a Blood Mark document is new work.
- The current Boris Blood port describes itself as experimental, with Markdown
  compatibility and complete site output still in progress. Its oracle pin and
  replacement plan are in `~/dev/boris-blood/docs/ORACLE.md` and
  `~/dev/boris-blood/docs/REPLACEMENT.md`.

**Judgment:** Blood Mark documents should be a restricted, data-only Blood
source form containing explicit Markdown string literals. A Markdown string is
parsed as CommonMark; its contents are not themselves Blood syntax. This is the
only straightforward way to retain both a Blood-syntax outer language and full
CommonMark parsing without claiming that arbitrary Markdown is a Blood program.
The Blood Mark front door must parse and validate this restricted syntax itself;
it must never compile or execute the document as a Blood program. Ordinary
Markdown stays a separate front door.

**Judgment:** distinguish *parsing conformance* from *publication validation*.
CommonMark 0.31.2 examples must parse and render byte-exactly in an isolated
CommonMark conformance mode, including raw HTML and arbitrary links. The
publication profile can reject constructs for accessibility, safety or graph
integrity after parsing; these rejections are publication-profile deviations,
not claims of unchanged CommonMark output. Extension recognition is disabled
in the conformance mode. (At draft time the allowlist and expected diagnostics
needed a normative definition; the current rules are in SPEC.md sections 1 and 5
and PUBLICATION-CONTRACT.md.)

**Judgment:** the pinned Zig binary is an oracle only for functionality and
inputs it actually supports. New Blood Mark constructs need independently
reviewed golden fixtures, or an explicit extension to the Zig implementation
before byte comparison can gate them. A missing oracle is not a passing diff.

## Proposed processing boundary

```text
restricted Blood source -> typed document values -> CommonMark/Cujo parsing
 -> typed body IR -> include expansion -> graph resolution -> validation
 -> frozen graph and body IR -> knap -> deterministic HTML and assets
```

All external dependencies are declared as data. The build must resolve them
against a frozen local input snapshot, never the network or the current clock.
A missing declaration, missing target, include cycle, invalid component, or
broken citation is a build error. Output publishing is transactional: a failed
validation must not replace the last successful publication. Dependency source
locations survive expansion so diagnostics identify the original file.

A release must pin compiler, templates, script bytes, input snapshots and
configuration; determinism means identical output bytes for identical pinned
inputs, not that an unspecified future compiler version must reproduce them.

## Proposed closed feature inventory (historical)

The current normative feature set and rules are in [SPEC.md](SPEC.md) and the linked contracts.

| Feature | Proposed representation | Required validation |
|---|---|---|
| CommonMark | A Markdown literal parsed by Oliver with extensions off | CommonMark 0.31.2 corpus; publication checks afterward |
| Tables, strike, tasks, autolinks | Explicitly enabled, version-pinned Markdown extension profile | Exact syntax, precedence, escaping and fixtures must be specified |
| Footnotes | References and definitions become typed IR with stable occurrence IDs | Missing or unused definitions fail; each rendered reference and backlink resolves |
| Heading IDs | Typed heading with explicit or generated ID | Define exact slug algorithm and duplicate policy; reject collisions |
| Frontmatter | Typed document metadata with source spans on every field | Closed schema, duplicate and unknown field errors; map deliberately to Boris metadata |
| Wiki links | Graph target ID, optional fragment and display children | Resolve the frozen graph and heading IDs; missing or ambiguous targets fail |
| Includes | Typed dependency edge and expanded body nodes | Containment, missing file, depth/resource bounds and cycle detection |
| Citations | Graph-owned source record plus citation reference | Source exists, has required fields and is referenced; deterministic endnotes and backlinks |
| Recipe | Cooklang text plus parsed recipe facet | Use the pinned Cujo compatibility subset, preserve ingredient and timer data |
| Components | Closed typed variants: comparison, slider, quiz, callout, figure | Exact prop schemas, accessible fallback and keyboard behavior required |

Static HTML is the baseline for every component. If interaction is needed, a
single compiler-owned, versioned island script may progressively enhance it;
there is no document-provided code. The script is emitted once per publication
when used. The island contract, asset path and script hash belong in the
release manifest. Authors cannot specify styles, templates or behavior.

Remote links cannot be proven to exist deterministically without incorporating
an explicitly pinned snapshot of their checked status. The publication profile
should validate local links and assets against the frozen graph and filesystem;
external URLs should be checked for valid allowed syntax and warned as
unverified, with no network access during the build. A future separately run
link checker must not affect reproducible build output.

## Accessibility and diagnostics

Missing image alt text is an error; an explicitly empty alt is allowed only for
an image declared decorative in structured data. Heading levels may increase by
at most one after the page title; skipped levels are errors. Validate heading
order after include expansion. Every interactive control needs an accessible
name, keyboard operation and visible static fallback. Never infer image alt from
its filename. Diagnostics must identify a stable code and source span; sorting
must be specified and tested. No warning may silently become a successful
substitution for a missing reference.

## Oracle and acceptance strategy

1. Pin the existing Boris Blood oracle and corpus exactly as that project's
   `docs/ORACLE.md` requires. Build the Zig oracle in an isolated export: the
   port README warns its current probe can write to the Zig checkout and ignore
   failures. Prove the harness catches byte, path, exit-code, diagnostic-order
   and stale-output mutations before trusting it.
2. Gate the isolated CommonMark parser on all 652 examples from the pinned
   0.31.2 corpus, including expected HTML bytes. Keep publication-profile
   failures in a separately named suite with explicit expected diagnostics.
3. Gate existing supported Boris inputs on exact exit status, output paths,
   artifacts and diagnostic bytes against the pinned Zig oracle. Compare two
   clean runs of each implementation independently for determinism.
4. Gate new body IR, Blood Mark syntax and extensions on reviewed literal
   input/output/diagnostic fixtures until an oracle supports those features.
   Mark comparisons against unsupported Zig inputs informational, never passed.
5. Once equivalent documents exist in Markdown, Textile, Cooklang and Blood
   Mark, compare their normalized semantic body IR and rendered body bytes;
   source spans and syntax-only provenance must be excluded from semantic
   equality, but retained for diagnostics. This test requires actual matching
   constructs; do not manufacture equivalence for unsupported front doors.

## Proposed milestone order (historical)

The current normative milestone table and gate names are in [SPEC.md](SPEC.md) section 8. Each milestone starts only after its contract and named test fixtures have been checked in. No implementer may fill an unspecified grammar gap by copying a neighboring language. An open contract decision blocks its milestone.

| Milestone | Scope | Named acceptance gates |
|---|---|---|
| 0 | Freeze contracts, pins, corpus, comparison harness | `oracle-self-identity`, `oracle-mutation-detection`, `corpus-pin` |
| 1 | Version and specify typed body IR and source spans | `ir-schema-golden`, `ir-span-roundtrip`, `ir-stable-bytes` |
| 2 | Restricted Blood data parser; reject executable constructs | `bloodmark-valid-literals`, `bloodmark-reject-code`, `bloodmark-source-spans` |
| 3 | CommonMark literal front door | `commonmark-0312-652`, `commonmark-extension-off`, `publication-profile-boundary` |
| 4 | Frozen graph, links and includes | `graph-unresolved`, `include-cycle`, `include-source-map`, `local-asset-missing` |
| 5 | Closed extension set and heading IDs | `table-golden`, `strike-golden`, `task-golden`, `autolink-golden`, `heading-id-collision` |
| 6 | Footnotes and citations | `footnote-missing`, `footnote-unused`, `citation-missing`, `endnote-backlinks` |
| 7 | Embedded Cooklang via Cujo | `recipe-ingredients`, `recipe-timers`, `recipe-invalid`, `recipe-source-map` |
| 8 | Closed components and fixed island | `component-props`, `component-static-fallback`, `component-keyboard`, `component-script-once` |
| 9 | Cross-front-door parity, archival reproducibility and pony | `frontdoor-equivalence`, `release-rebuild-bytes`, `pony-golden` |

These were proposed test names at draft time; current gate names and status are in
[SPEC.md](SPEC.md) section 8 and [WORKPLAN.md](WORKPLAN.md). Every milestone also runs all
prior acceptance gates. The detailed fixture inputs and expected outputs must
be authored before the milestone is handed to an implementer.

## The pony

A document may opt into a tiny, compiler-owned end-of-page colophon: `🐎 This
page has been checked by a very small horse.` It is plain escaped text in a
semantic footer, adds no script, and has no effect on the graph or content
validation. `pony-golden` asserts its exact UTF-8 bytes and absence when not
requested. The horse approves of reliable links and has no authority to waive
a broken one. The feature earns its place by proving that deterministic,
archival publishing can deliberately include a little personality without
turning delight into another runtime dependency.

## Non-goals

No MDX compatibility, arbitrary code, imports, expressions, document-defined
state or JavaScript, per-reader regeneration, or author control over layout.

## Work still required before implementation: mapped to current contracts

The draft items below have moved to the normative contracts and their fixture families. This mapping replaces the draft's open list; the contracts and independently reviewed fixtures, not this document or the Zig oracle, settle each question.

| Draft open item | Current normative contract and fixture family |
|---|---|
| Exact Blood subset grammar and literal escaping | [parser-contract/README.md](parser-contract/README.md), incorporated by reference in SPEC.md section 2; parser fixtures in `parser-contract/cases` with independent audit in [parser-contract/review.md](parser-contract/review.md) |
| Complete metadata and `needs` syntax | SPEC.md section 2; publication phases in [PUBLICATION-CONTRACT.md](PUBLICATION-CONTRACT.md); metadata checks and parser fixtures in `parser-contract/` and `host-checks/` |
| Extension grammar and precedence | SPEC.md section 4 (GFM 0.29-gfm sections 4.10, 6.5, 6.9 and 5.3); pinned corpora in [upstream/README.md](upstream/README.md) |
| Typed body IR schema and canonical serialization | [IR-CONTRACT.md](IR-CONTRACT.md), `ir-contract/schema.json` and the `ir-contract/` fixture families |
| Reference and citation identifier rules; source records | SPEC.md section 4 and [IR-CONTRACT.md](IR-CONTRACT.md); publication snapshots in `publication-cases/` |
| Include path and scope rules | SPEC.md sections 2 and 4; [PUBLICATION-CONTRACT.md](PUBLICATION-CONTRACT.md); parser and publication fixture families |
| Heading IDs | SPEC.md section 4; [PUBLICATION-CONTRACT.md](PUBLICATION-CONTRACT.md); publication snapshots in `publication-cases/` |
| URL and HTML policy | SPEC.md sections 1 and 5; publish routing and URL rules in [PUBLICATION-CONTRACT.md](PUBLICATION-CONTRACT.md) |
| All five component prop schemas and exact HTML/island behavior | SPEC.md section 6; [RENDER-CONTRACT.md](RENDER-CONTRACT.md) and `render-contract/` assets, stylesheet and goldens |
| Diagnostic codes and ordering | SPEC.md section 5; publication phases, outcomes and streams in [PUBLICATION-CONTRACT.md](PUBLICATION-CONTRACT.md); acceptance fixtures in `acceptance/` |
| Cooklang embedding and error spans | [RECIPE-CONTRACT.md](RECIPE-CONTRACT.md) and the `recipe-contract/` fixture family |
| Actual acceptance fixture contents | `parser-contract/`, `upstream/`, `ir-contract/`, `publication-cases/`, `render-contract/`, `recipe-contract/`, `acceptance/` and [goldens.json](goldens.json), with independent review recorded in [REVIEW.md](REVIEW.md) and [acceptance/RECOVERY-REVIEW.md](acceptance/RECOVERY-REVIEW.md) |

The current Zig oracle does not settle these questions; the contracts and independently reviewed fixture expectations gate each milestone.
