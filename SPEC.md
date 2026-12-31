# Blood Mark 1.0 implementation specification

Status: proposed contract under review; **not ready for implementation handoff**. The independent review found blocking contradictions and missing acceptance fixtures. `MUST`, `MUST NOT`, and `SHOULD` express intended normative requirements once those findings are resolved. See DESIGN.md for repository findings and rationale.

Implementation target: `drawmeanelephant/boris-blood` is the primary implementation. Design the language contract, fixture corpus and integration boundary so `drawmeanelephant/boris` can adopt the same front door in Zig. Each compiler may use its own parser and adapter, but must pass the same language acceptance fixtures and map to the same versioned semantic representation. Zig Boris is an oracle only for existing features and profiles it actually supports; it is not an oracle for new Blood Mark behavior until implemented there. Missing integration is not itself a Zig Boris bug; a reproducible violation of an existing Zig Boris contract may be filed against that repository, with revision and evidence.

The current candidate consists of this file and the linked parser, IR, publication, recipe and rendering contracts. DESIGN and the three proposal files are historical rationale where they differ. [Publication rules](PUBLICATION-CONTRACT.md) define discovery, routing, phase order and diagnostic serialization. [Rendering rules](RENDER-CONTRACT.md) define component, endnote and island bytes.

## 1. Scope and profiles

Blood Mark uses a data-only syntactic subset of Blood, parsed without evaluation. Schema names are supplied by the publication compiler; documents are not required to type-check as standalone Blood programs. This judgment allows mixed block types without pretending the Blood type checker accepts the example. It combines typed document structure with CommonMark strings. Arbitrary CommonMark is not itself Blood syntax; it appears inside string literals. No function calls, imports, expressions, interpolation, macros, declarations other than the one specified below, or executable document code are permitted. The parser MUST reject them even if Blood would accept them.

The CommonMark engine is version 0.31.2. The isolated `commonmark` test profile accepts and renders every upstream example exactly, including raw HTML. Publication parses CommonMark using the same rules, then applies the restrictions below. Extensions are enabled only for `markdown` values in publication; `commonmark` values have none. Thus the 652 upstream examples are parser gates, not a promise that all examples pass publication validation.

Publication deviations from CommonMark: raw HTML nodes are errors (prevents script and layout injection); unsafe URL schemes are errors; links and images are validated; heading order and image descriptions are checked; extension syntax changes parsing only in `markdown` values. No other CommonMark parsing deviations are permitted. `commonmark` values do not disable publication validation.

## 2. Source grammar

Files use `.bmark`, UTF-8 without BOM. CRLF and LF are accepted; lone CR is invalid. Locations are zero-based half-open UTF-8 byte offsets plus one-based line and Unicode-scalar column in the original file. A parser MUST retain the span of each field name, field value, array item, and string content. Invalid UTF-8 is an error before parsing.

The source envelope, complete syntax grammar, lexical limits, syntax-only diagnostic precedence and decoded-string source mapping are specified in [parser-contract/README.md](parser-contract/README.md). That contract accepts exactly one Document or Fragment declaration. Syntax acceptance is not semantic validation; duplicate, unknown, and missing fields are rejected by the subsequent schema phase. A conforming parser cannot execute Blood source.

Record names and fields are closed as specified below; order is immaterial; duplicate fields and unknown fields fail. Optional fields have the listed defaults. Types are exact; there is no coercion. All strings used as labels must be nonempty after trimming ASCII whitespace. The parser limits decoded strings to 1 MiB and input to 8 MiB. After parsing, reject arrays longer than 4096 elements at the array span. ASCII whitespace for trimming means U+0009–000D and U+0020.

```blood
const DOCUMENT: Document = Document {
  id: "journal/first",
  title: "First post",
  needs: ["asset:images/pony.png"],
  body: [
    Markdown { text: "# First post\n\nHello, world." },
    Figure { src: "asset:images/pony.png", alt: "A small horse", caption: "Our editor." },
    Pony {},
  ],
}
```

`Document`: required `id`, `title`, `needs`, `body`; optional `summary` defaults to empty, `tags` and `sources` default to empty arrays. `id` is slash-separated lowercase ASCII segments matching `[a-z0-9]+(-[a-z0-9]+)*`. IDs are unique across the publication. `title` is nonempty; `tags` contains unique nonempty strings. `body` contains records from section 4 only. Metadata becomes Boris page metadata; source spans are preserved separately. No implicit publication timestamp exists.

`needs` is a duplicate-free list sorted by ascending UTF-8 bytes of exact strings `page:<id>`, `asset:<path>`, `include:<path>`, or `source:<id>`. A page declares the complete transitive dependency set; a fragment declares only its direct dependencies, including immediate include edges. Closure follows include edges only. Do not import the outgoing dependencies of a linked page or a cited source. Unused needs are errors. A missing or unmet need is an error. This is a document dependency declaration, not a Blood effect row.

Paths are content-root-relative, slash-separated, nonempty UTF-8, with no empty, `.` or `..` segments, backslash, leading slash, query, fragment, or NUL. Apply the publication snapshot symlink rules. Reject ASCII controls and DEL in paths. Paths and IDs compare by exact UTF-8 bytes, without Unicode normalization or case folding.

## 3. Shared body IR

The intended portable artifacts, including the closed candidate schema, provenance, endnotes, source records and dependency graph, are specified in [IR-CONTRACT.md](IR-CONTRACT.md). These artifacts are new and separate from legacy Boris graph exports. Both implementations must consume the same reviewed fixture expectations. The schema and its relationship to URL resolution, recipe diagnostics and rendering still require independent review before implementation handoff; existing Boris output is not evidence of conformance to the new model.

## 4. Document blocks and extensions

Blocks are top-level `body` array elements. Inline `Wiki`, `Note`, and `Cite` occur inside a structured `Paragraph`, as defined below. Nesting components or includes inside a Markdown literal is not recognized. `Markdown { text: STRING }` enables the extension profile below; `Commonmark { text: STRING }` enables none. Consecutive strings are separate block contexts: reference definitions, lists and paragraphs do not cross their boundaries. Their heading and note IDs share the page namespace.

The required new Markdown extension profile targets GitHub Flavored Markdown 0.29-gfm sections 4.10 (tables), 6.5 (strikethrough), 6.9 (extended autolinks), and 5.3 (task list items), including their precedence, escaping and rendering semantics. Existing Oliver and Blood Markdown implementations are not assumed to support this exact profile; any required engine changes are prerequisites. All other GFM extensions are disabled. Use the [pinned corpora](upstream/README.md). All 23 selected GFM examples are required, including examples 279 and 280 marked disabled by upstream. Run those examples separately from publication validation. Extension-like text in code spans and fenced or indented code remains literal.

`Paragraph { content: [INLINE, ...] }` requires at least one item. Each item is a Text, InlineMarkdown, Wiki, Note or Cite record. Concatenate their semantic children in order without inserting spaces or reparsing. `Text { text: STRING }` is literal and may be empty. `InlineMarkdown { text: STRING }` uses CommonMark inline parsing with an empty reference map and no extensions. Permit text, code, emphasis and strong emphasis, including decoded entities and escapes. Reject line endings, raw HTML, links, images and syntactically complete unresolved reference links. Ordinary literal brackets can be escaped. Apply the same restrictions to Footnote text. Merge adjacent text nodes and omit empty ones per the IR contract.

`Heading { level: UINT, id: STRING, text: STRING }`: level 1–6, ID `[a-z][a-z0-9-]{0,63}`, text is plain text. Markdown headings get IDs by extracting CommonMark plain text, ASCII-lowercasing, replacing each maximal run of non-ASCII-alphanumeric characters with `-`, and trimming `-`; an empty result or a result longer than 64 bytes fails. Generated IDs may start with a digit; explicit IDs retain the grammar above. IDs share a namespace with explicit heading IDs and generated endnote IDs; duplicates fail. This deliberately avoids depending on Unicode-version-sensitive slugging.

`Wiki { target: STRING, fragment: STRING, label: STRING }` is an inline item in `Paragraph.content`: `fragment` defaults to empty; label is required. Target is an exact page ID, fragment is an exact heading ID. Resolve both after all pages and includes are parsed. Render an ordinary escaped link to the canonical page URL plus fragment. Missing targets fail. Declare `page:<target>`.

`Fragment { needs: [STRING], body: [BLOCK] }` requires both arrays and permits no other fields. It uses the page block set except Pony. A fragment has no H1 requirement of its own. `Include { path: STRING }` splices the referenced fragment body in place. Targets must be root-relative `.bmark` files under `includes/`. Reject active-stack cycles and the 33rd nested include edge (the first edge is depth 1). Allow repeated noncyclic use. Keep the original span and ordered outermost-first include sites for every contribution. Validate headings, notes and citations in expanded order without renaming collisions. Each fragment declares immediate needs and each page declares the union over its entire expansion.

`Footnote { id: STRING, text: STRING }` defines a note containing CommonMark inline content only; `Note { id: STRING }` inserts a reference inside `Paragraph.content`. IDs use the heading ID grammar. Every definition must have at least one reference and every reference exactly one definition. Assign note numbers in order of first reference, and occurrences in document order. At end of body render `<section class="endnotes"><ol>` with one `<li id="fn-N">` per note, followed by backlink anchors `href="#fnref-N-K"` with accessible label `Back to reference N.K`; each reference is `<sup id="fnref-N-K"><a href="#fn-N">N</a></sup>`. Close elements in normal HTML nesting. Definitions are not rendered in place.

`Source { id: STRING, title: STRING, author: STRING, url: STRING }` appears only in `Document.sources`, which defaults to `[]`; source IDs use the explicit heading ID grammar and are globally unique in a separate namespace. Author and title are nonempty. The URL must be an allowed external destination. `Cite { source: STRING }` inside `Paragraph.content` references a source ID and declares `source:<id>`. Citations use the same ordered endnote stream as footnotes, with source text rendered as escaped `author. title. ` followed by a link whose text and destination are `url`. Unreferenced sources are permitted because graph records can serve other pages; unreferenced footnote definitions fail. All note reference and backlink targets must exist.

`Recipe { text: STRING }` follows [the embedded recipe contract](RECIPE-CONTRACT.md). Each occurrence retains independent metadata and generated step blocks. Each resolved recipe reference requires a page need. The legacy graph facet remains unchanged.

## 5. Validation and rendering

Links beginning `http://`, `https://`, or `mailto:` are external and accepted after syntactic URI validation; they are not fetched. Warn `WEXTERNAL` once per distinct external URL, at its earliest source occurrence; warnings use the common diagnostic sort order. Local links have the form `page:<id>` or `page:<id>#<heading-id>` and must resolve in the frozen graph and be declared. Images use `asset:<path>` and require a declared, existing regular file. Other schemes, relative links, protocol-relative URLs, local-link queries and control characters fail; syntactically valid queries on external HTTP(S) URLs are allowed. Remote image URLs fail. Markdown image alt text MUST be nonempty. Only a structured Figure with `decorative: true` may have empty alt; decorative figures MUST have empty alt.

After include expansion the first heading must be level 1 and its plain text equal the document title. There must be exactly one level-1 heading; a later heading may rise by at most one level. Skips, duplicates, missing headings, invalid IDs and unresolved fragments are errors. All HTML text and attribute values MUST be escaped; never insert source as HTML. Compiler-owned templates own surrounding layout; the host template integration and exact pinned assets require a separate contract. For structured Heading and Paragraph emit `<hN id="ID">CONTENT</hN>` and `<p>CONTENT</p>` respectively with a single trailing LF, substituting decimal level N, escaped ID and serialized inline content. For shared Markdown constructs, use the pinned CommonMark HTML serialization with publication heading IDs and resolved destinations; the same normalized IR and pinned template must produce identical body bytes regardless of input front door.

A content-validation failure before the commit point produces no new publication tree. Emit content diagnostics sorted by source path bytes, start offset, code, message bytes, then end offset. A diagnostic includes code, path, start/end and a human-readable message. Codes are `EUTF8`, `ELEX`, `ESYNTAX`, `ETYPE`, `ELIMIT`, `ENEED`, `EPATH`, `ELINK`, `EHEADING`, `EHTML`, `ENOTE`, `ECITATION`, `EINCLUDE`, `ERECIPE`, `ECOMPONENT`, `WEXTERNAL` and `WRECIPE`; the leading E means failure and W means warning. All failures above use the matching category; warnings do not prevent output. No clock, randomness, network or environment-dependent values enter outputs. The manifest pins compiler, Blood toolchain, Oliver, Cujo, templates, scripts, inputs and configuration; same pinned inputs yield identical bytes. Use atomic staging and replacement so content-validation failure leaves the last successful tree intact. `PUBLICATION-CONTRACT.md` proposes the commit point, backup recovery states, and the distinction between pre-commit failures and post-commit host cleanup errors. Its [independent static review](acceptance/RECOVERY-REVIEW.md) produced resolutions for path-preflight, lock-ordering, outcome-classification, cleanup, and multi-invocation testability findings that passed independent re-check on 2026-12-31. Host, recovery, lock, cleanup, interruption, and post-commit outcomes and tree assertions are defined by `PUBLICATION-CONTRACT.md`, not by the content-diagnostic rules above. The candidate covers logical process interruption, not continuous reader availability or power-loss durability, and still requires reviewed scenarios and host interruption tests before freezing.

## 6. Closed components

All strings below are plain text, escaped on output. All asset fields use `asset:<path>`, require a matching need and an existing image. Unknown fields, wrong types and invalid bounds fail `ECOMPONENT`. Each renders static HTML that conveys all content with JavaScript disabled. The single fixed island described in RENDER-CONTRACT.md is included once per page containing any component and may enhance controls; it MUST NOT fetch, persist state or alter content. It must use native keyboard-operable controls. The script, HTML templates and CSS are versioned compiler assets; authors cannot supply code or styling.

- `Callout { kind: STRING, title: STRING, text: STRING }`: kind is `note`, `tip`, `info`, `warning`, or `danger`; title and text nonempty. Render an `<aside>` with a bold title paragraph and a body paragraph. It contributes no heading to the page outline.
- `Figure { src: STRING, alt: STRING, caption: STRING, decorative: BOOL }`: decorative defaults false; caption nonempty. Render `<figure><img ...><figcaption>...</figcaption></figure>`.
- `Comparison { before: STRING, after: STRING, before_alt: STRING, after_alt: STRING, caption: STRING }`: all nonempty. Render both labeled images and caption in a figure. Enhancement may reveal a comparison control; both images remain available without it.
- `Slider { label: STRING, items: [Slide] }`, `Slide { src: STRING, alt: STRING, caption: STRING }`: label nonempty, 2–20 slides, all slide fields nonempty. Render an ordered list of all figures; enhancement may navigate it without hiding inaccessible content.
- `Quiz { question: STRING, choices: [Choice] }`, `Choice { text: STRING, correct: BOOL }`: nonempty question, 2–10 nonempty unique choices, exactly one correct. Render question and all choices as a list, with the correct answer in a native `<details><summary>Show answer</summary>…</details>`. Enhancement must not make the static answer unavailable.

All images have explicit alt attributes, controls have accessible names, focus indicators are provided by compiler CSS, and keyboard operation works without pointer input. Component HTML byte goldens and the fixed script are release artifacts. Contract owners must author and review the expected bytes before the implementing milestone begins.

## 7. Pony

`Pony {}` is allowed at most once per document and forbidden in fragments. Retain its authored position in the IR. Render it once after all ordinary blocks and the optional endnote section, as specified in RENDER-CONTRACT.md. Render exactly `<footer class="pony">🐎 This page has been checked by a very small horse.</footer>\n` as UTF-8. It adds no script or graph dependency. The horse approves of reliable links and cannot waive a broken one. This tiny deterministic colophon gives the language room for deliberate personality while testing that optional delight remains stable and accessible as ordinary text.

## 8. Oracle and milestones

Pin the Zig oracle and corpus according to `~/dev/boris-blood/docs/ORACLE.md`. Run from an isolated export. Use the Blood host’s `scripts/parity.py` and its self-tests as the starting point; the older oracle-diff probe can write to a checkout and ignore failures. The harness MUST compare exit status, output path set, bytes and ordered diagnostics, prove Zig matches itself twice, and detect deliberately changed bytes, missing paths, exit codes and diagnostic order. Existing supported Boris behavior is a required byte-diff gate. The Zig oracle does not support this new language; unsupported cases are informational, never passes. New features gate on reviewed checked-in input, IR, HTML and diagnostic goldens until a Zig implementation exists. All gates run twice in clean directories; compare outputs across runs. Release reproducibility requires pinned dependencies and actual clean rebuilds, not an assertion about future compiler versions.

Implement one milestone at a time in this order. Each named test is a required gate, not an existing test claim; contract owners author and review the expected fixture bytes independently before implementation. Implementers must not change expected answers to obtain a passing result. Every milestone reruns all prior gates. Before implementation, freeze the exact upstream CommonMark/GFM corpora and pinned existing Boris/Cujo behavior. A discrepancy between this spec and a pinned dependency is a failing contract issue, not permission to invent syntax.

| Milestone | Deliverable | Acceptance tests |
|---|---|---|
| 0 | isolated oracle and pinned corpora | `oracle-self-identity`, `oracle-mutation-detection`, `corpus-pin` |
| 1 | body IR, canonical serializer, spans | `ir-schema-golden`, `ir-span-roundtrip`, `ir-stable-bytes` |
| 2 | restricted parser and metadata | `bloodmark-valid-literals`, `bloodmark-reject-code`, `bloodmark-source-spans`, `metadata-closed` |
| 3 | CommonMark and publication restrictions | `commonmark-0312-652`, `commonmark-extension-off`, `publication-profile-boundary` |
| 4 | graph, needs, includes, local assets | `graph-unresolved`, `need-exact-set`, `include-cycle`, `include-source-map`, `local-asset-missing` |
| 5 | GFM subset and IDs | `gfm-table`, `gfm-strike`, `gfm-task`, `gfm-autolink`, `heading-id-collision` |
| 6 | notes and graph citations | `footnote-missing`, `footnote-unused`, `citation-missing`, `endnote-backlinks` |
| 7 | embedded recipe adapter | `recipe-ingredients`, `recipe-timers`, `recipe-invalid`, `recipe-source-map` |
| 8 | components and fixed island | `component-props`, `component-static-fallback`, `component-keyboard`, `component-script-once` |
| 9 | parity, reproducibility, pony | `frontdoor-equivalence`, `release-rebuild-bytes`, `pony-golden` |

For every content-validation negative test assert the diagnostic code, original source location, failure status and absence of a newly published tree. Host, recovery, lock, cleanup, interruption, and post-commit tests follow the outcome and complete-tree rules in `PUBLICATION-CONTRACT.md` instead of requiring a source diagnostic. For each extension test include code-span and fenced-code literal cases. For front-door equivalence use only constructs all compared front doors actually support, remove spans from semantic comparisons, and compare rendered body bytes. No MDX compatibility, arbitrary code, author-defined state, per-reader regeneration, or author layout control is in scope.
