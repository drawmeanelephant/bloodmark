# Portable integration and IR proposal

Status: historical design proposal, superseded by [IR-CONTRACT.md](IR-CONTRACT.md), [PUBLICATION-CONTRACT.md](PUBLICATION-CONTRACT.md), [WORKPLAN.md](WORKPLAN.md) and the frozen fixture corpus. Not normative. Primary target remains `drawmeanelephant/boris-blood` (Blood); `drawmeanelephant/boris` (Zig) needs an independently implementable adapter.

## Observed boundaries

- `boris-blood/AGENTS.md` makes the Zig repo an oracle, prohibits shelling out to other renderers, and describes `pkg/md` as a scaffold behind the compiler-owned `Boris.Markdown` seam. Respect that policy and do not add a dependency without approval. Blood Mark parsing must be native Blood on that path; do not assume linking Oliver's Zig implementation is allowed.
- `boris-blood/docs/ORACLE.md` pins Zig Boris `b19bccc3b3acb8be20692d6c7c32750affc982be`, Oliver `8ce7c34d4a57a67a8ebce6115dd26077f30e639b`, and Blood 0.0.21. The local Zig checkout may not be that revision. The oracle must be built from the pin in an isolated export. Documented binary hashes differ between otherwise clean builds, so a binary hash alone does not establish reproducible provenance.
- Boris's exported `graph.json` v0.2 is a graph of pages and source files, not a typed body tree. Its `source` is a file endpoint, not a bibliographic source. Version 0.4 adds a recipe facet; it is not a general list of arbitrarily embedded recipes. Existing artifact consumers and legacy-mode bytes must remain intact.
- `boris-blood` already has an include expander, source mapping work, graph compilation and explicit HTML path. Its README and milestone plan state full Markdown, default publication and optional Textile/Cooklang adapters remain incomplete. A new portable body seam is additive work and is not evidence that existing front doors already use it.
- The pinned Cooklang seam converts recipe text to Markdown plus structured recipe metadata. It does not itself define a standalone recipe HTML renderer. Multiple embedded recipes and per-recipe source maps require a new contract.

## Proposed shared boundary

The portable contract is source-language-neutral data, not a required shared binary library or ABI. Both implementations should own typed in-memory representations with the same published schema and pass the same independently reviewed fixtures. The portable surface has three separately versioned parts:

1. `bloodmark-body/1`: ordered semantic body tree, carrying structured text, blocks, components, notes and recipes. Source provenance is a separate path-to-span map, so semantic equality can exclude location without deleting information from diagnostics. Canonical serialization exists for conformance fixtures; it does not force every production build to persist an intermediate file.
2. `bloodmark-dependencies/1`: a frozen graph extension, separate from legacy `graph.json`, containing typed `page`, `include_file`, `asset_file`, and `reference_source` entities, typed edges, and provenance. Node identity MUST include its kind and canonical root-relative identifier. This avoids conflating Boris's source-file endpoint with bibliography data. It must represent multiple uses, repeated includes, and distinct links without losing their source spans. Sorting, deduplication, endpoint rules, canonicalization and schema must be fixed by reviewed examples before implementation.
3. A source-to-semantics diagnostic contract: each parser returns values with byte-offset spans into original source plus errors; decoded strings need a mapping back to raw source bytes. For included nodes retain their original source span and the include chain separately. Link target normalization and validation occur against a frozen site snapshot, not in a renderer.

Do not silently add fields to Boris graph 0.2 or claim 0.4 can represent this graph. If a future integration chooses to export these structures, publish new artifact names and schemas without changing old `--out` outputs; a proposed diagnostic/inspection mode can emit canonical artifacts in test runs. CLI names and disk paths must be decided against each repository's existing CLI contract rather than guessed in the specification.

## Processing and compatibility

```text
frozen source snapshot -> format-specific parser -> body + provenance
 -> include expansion -> complete dependency collection -> graph resolution
 -> Blood Mark profile validation -> frozen semantic graph and body
 -> existing host's output integration -> host artifacts
```

The same logical boundary exists in both implementations, but neither compiler is assumed already to have it. The portability acceptance set must state (a) source input, (b) expected canonical body/dependency records, (c) diagnostics and (d) output body bytes. An equivalent-document test compares semantic projection, not source spans; include output equivalence only for the intersection that each input format can actually express. Raw HTML and heading behavior in existing Markdown may intentionally differ from a stricter Blood Mark publication profile. Preserve existing legacy behavior and test its Zig/Blood parity in a separate profile. Do not force the stricter profile onto old content.

For exact bytes across the implementations, both must implement an explicitly versioned shared serializer/template behavior. There is no basis yet to assume Oliver and Blood's Markdown scaffold produce the same extension AST or HTML. Pin test corpus and define exact output before claiming portable equivalence. Legacy byte parity is separate: pinned Zig remains the oracle for its supported legacy cases; unsupported Blood Mark cases fail closed or are reported unsupported, never counted as passing. Once both implementations implement a new feature, cross-comparison complements, rather than replaces, independent reviewed goldens.

Current `--textile` and `--cooklang` are whole-tree mode selectors and reject mixed input trees. Mixing `.bmark` with other page formats requires an explicit opt-in integration contract and discovery rules; do not silently change existing mode selection. Likewise specify page ID and URL mapping, collision diagnostics and `includes/` discovery before a Luna milestone begins. Existing Zig and Blood publication failure semantics must be measured independently: a new atomic Blood Mark publication profile cannot rewrite the legacy `--out` failure contract.

## Scope and implementation order

- **I0: Contracts and gate design.** Specify and review schemas, ownership, input discovery/profile selection, byte serialization, provenance, diagnostics, fixture layout and failure publication behavior. Pin corpus, source revisions and toolchains. Build oracle from isolated export. Extend the existing parity runner to prove mutation detection, including diagnostic order and output paths. No claim that current runner already proves every requested mutation.
- **I1: Blood front-door seam.** Implement only a restricted-data parser and provenance with no execution, in the Blood repository under its own architecture. Validate closed types and report source spans. Compare independently reviewed parser goldens, including escaped UTF-8, CRLF and invalid inputs. Do not start HTML generation on this milestone.
- **I2: Native Markdown and body semantics.** Map the Blood compiler's owned Markdown seam into the agreed body model. The CommonMark corpus must run with extensions truly disabled; adapter conformance and extensions require their own fixture sets. Preserve legacy-mode oracle tests. Fail unsupported nodes instead of approximating them.
- **I3: Graph and include semantics.** Resolve snapshot paths, IDs and fragment includes with provenance; project dependencies into the new graph format. Test cycles, missing endpoints, repeated includes, source escape mapping, symlink containment, deterministic order, and output behavior. Define `needs` scoping before freezing fixtures.
- **I4: Publication and extensions.** Add components, notes/citations, recipe seam and deterministic rendering in separately gated units after their exact schemas and output fixtures are reviewed. Preserve static accessible behavior. Recipe facet shape and body serialization need explicit versioning rather than assuming Boris's existing single-recipe facet is sufficient.
- **I5: Zig adapter.** Implement equivalent parsing and adapters in Zig Boris against the exact same independently reviewed portable corpus. A missing feature is integration work, not an existing-product bug. Regression tests for already documented Boris behavior remain mandatory. No edits to the Zig checkout are authorized solely by this proposal.
- **I6: Cross-host release gate.** Run both implementations on shared fixtures; compare canonical semantics, dependency graph and body bytes, plus repeated builds under varied source creation order, checkout root, locale and timezone. Exercise supported OSes, stable diagnostics and broken-input publication behavior. Pin templates and script assets. Parity against a second implementation does not substitute for reviewed expected outputs.

Each implementation milestone is blocked until its fixtures are authored and reviewed separately from the implementer; do not let Luna decide expected bytes or mutate acceptance goldens as part of the task. Feature-complete portability means the Zig adapter passes the same required feature corpus, not merely that the design could theoretically be ported.

## Issue boundary

File in `drawmeanelephant/boris` only for a demonstrated defect against a pre-existing documented contract: identify pinned revision, isolated minimal input, exact expected behavior, actual behavior and commands. A feature absent from Zig, a discrepancy with a newly proposed Blood Mark profile, an unverified claim, or ordinary integration work alone is not a Zig Boris bug. No issue is filed by this proposal.
