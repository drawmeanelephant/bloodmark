# Portable body and dependency IR contract, version 1 proposal

Status: **draft for review, not an implemented format or frozen acceptance gate**. This document defines a candidate shared semantic boundary for `boris-blood` and Zig Boris. It does not change existing Boris graph.json v0.2/v0.4 or require a common binary library. The schemas and fixture examples here must be reconciled with the final language, diagnostics, and rendering contracts before a Luna milestone uses them.

## 1. Boundary and notation

Each compiler parses its own input and validates against a frozen content snapshot. It produces a body, dependency graph and provenance after include expansion and graph resolution, before HTML rendering. The portable files described here are conformance artifacts; neither host has to persist them in normal publication. `page`, `include_file`, `asset_file`, `reference_source` below are new model concepts; existing Boris `source` means a source file and is not a bibliography item.

Notation: `str` is a Unicode scalar string, `bool` is JSON true/false, `uint` is an integer from 0 through 4294967295, `T?` is T or null, `[T]` is an array. A field marked `?` is nullable, not optional. Every listed field MUST be present, no unlisted fields are allowed, and objects are closed recursively. A string is valid UTF-8, without NUL. Arrays preserve declared order unless explicitly sorted below. No float values. Empty arrays are explicit. Text and IDs are not Unicode-normalized. Validation of allowed ID and URL syntax belongs to the publication profile, not to JSON decoding.

A body artifact is `{format:"bloodmark-body/1", page:str, blocks:[Block], endnotes:[Endnote]}`. `page` is the resolved page ID. Component asset fields and inline image destinations contain resolved output URLs, not authored `asset:` references; link destinations likewise contain resolved publication URLs or validated external URLs. The graph retains authored dependency identity. Use PUBLICATION-CONTRACT.md for resolution. The body is the fully expanded semantic body; include wrappers and syntax-only source forms do not occur in blocks. `endnotes` is the ordered, resolved endnote stream, not text rendered at the original definition position. Original positions and include wrappers live in provenance; the syntax tree retains field-name and field-value spans needed for diagnostics. Provenance does not replace the parser byte map or guarantee a separate entry for every source field. It is an error to emit an unresolved reference or unsupported construct in a successful artifact. Endnote references use `number` and `occurrence` as defined below.

Each variant in the tables has exactly `kind` plus its specified fields. `Block`, `Inline`, `Cell`, etc. name schemas, not JSON type tags. `children` arrays have the stated subtype. A nested block or inline sequence never carries raw HTML; the CommonMark conformance parser's raw HTML must be represented in a separate pre-validation parse tree and publication fails before portable IR is produced.

## 2. Body tree

| Block kind | Fields and constraints |
|---|---|
| `paragraph` | `children:[Inline]` |
| `heading` | `level:uint` (1–6), `id:str`, `children:[Inline]` |
| `block_quote` | `children:[Block]` |
| `list` | `ordered:bool`, `start:uint?`, `tight:bool`, `items:[ListItem]`; start is null for unordered, a number for ordered |
| `code_block` | `info:str`, `text:str` (line endings normalized per pinned CommonMark parser) |
| `thematic_break` | no other fields |
| `table` | `align:[Align]`, `header:[Cell]`, `rows:[[Cell]]`; each row and header has exactly align.length cells, at least one column; Align is `"left"`, `"center"`, `"right"`, or null |
| `recipe` | `blocks:[Block]`, `ingredients:[Ingredient]`, `cookware:[Cookware]`, `timers:[Timer]`; blocks are the pinned Cooklang adapter's Markdown output parsed into body blocks, not an assertion that its facet already contains steps |
| `callout` | `style:str` (one of note, tip, info, warning, danger), `title:str`, `text:str` |
| `figure` | `src:str`, `alt:str`, `caption:str`, `decorative:bool` |
| `comparison` | `before:str`, `after:str`, `before_alt:str`, `after_alt:str`, `caption:str` |
| `slider` | `label:str`, `items:[Slide]` |
| `quiz` | `question:str`, `choices:[Choice]` |
| `pony` | no other fields |

Pony remains in the body at its semantic source position; rendering collects it after the endnotes as specified by RENDER-CONTRACT. `callout.style` corresponds to source `Callout.kind` and the renderer’s kind placeholder.

A `ListItem` is `{checked:bool?,children:[Block]}`. `checked` is null for an ordinary item and true or false for an extension task. A `Cell` is `[Inline]`. `Slide` is `{src:str,alt:str,caption:str}`; `Choice` is `{text:str,correct:bool}`. Component bounds, valid assets and accessible semantics are validated before emission. Markdown inline image becomes an inline image, not a figure; the latter has explicit caption and decorative semantics.

| Inline kind | Fields and constraints |
|---|---|
| `text` | `text:str` |
| `softbreak`, `hardbreak` | no other fields |
| `code` | `text:str` |
| `emph`, `strong`, `strike` | `children:[Inline]` |
| `link` | `destination:str`, `title:str?`, `children:[Inline]` |
| `image` | `destination:str`, `title:str?`, `alt:str` |
| `endnote_ref` | `number:uint`, `occurrence:uint`, both 1-based |

A resolved wiki link becomes a `link` with its publication destination and a single plain-text child for its label. This removes source syntax from semantic equality. The dependency graph still records the target page ID. Adjacent `text` nodes in the same inline array MUST be merged; empty text nodes MUST be omitted. Children order is otherwise unchanged. This normalization applies to every front door and to endnote bodies. Alternate source spellings of the same semantic content therefore compare equal.

`Endnote` is `{number:uint,kind:str,id:str,children:[Inline],occurrences:uint}`. Kind is `"footnote"` or `"citation"`; `id` is respectively the authored footnote ID or bibliographic source ID, and is retained because source identity is meaningful. Numbers are consecutive in order of first reference in the expanded body. Occurrences are consecutive per number in body traversal order, and `occurrences` equals their count. Duplicate definitions, unreferenced footnotes, missing references and invalid source records fail before the artifact is emitted. For a citation, children are exactly text `author + ". " + title + ". "` followed by a link with destination `url`, null title, and one text child containing `url`. These are semantic nodes, escaped only when rendered.

A `Quantity` is `{amount:str,unit:str}` and preserves authored strings without rounding or aggregation. An `Ingredient` is `{name:str,quantity:Quantity,preparation:str,recipe_ref:str}`; empty recipe_ref means no reference. `Cookware` is `{name:str,quantity:Quantity}`; `Timer` is `{name:str,quantity:Quantity}`. Arrays preserve each occurrence and authored order. These fields correspond to the current Boris recipe facet but this proposal allows multiple independent `recipe` blocks; it does not claim v0.4 supports them. The pinned adapter revision and warnings are identified by the release lock; no implementation may silently update them. One recipe node represents one embedded recipe, even when several occur on one page. Recipe output is a separate subtree: generated headings are validated in their final document position and receive the same ID policy as all other headings. A collision is an error. Adapter warnings use WRECIPE and retain the adapter identity in the message as specified in RECIPE-CONTRACT.md.

## 3. Provenance sidecar

The provenance artifact is `{format:"bloodmark-provenance/1",page:str,entries:[Entry]}`. Each `Entry` is `{pointer:str,origins:[Origin]}`. An `Origin` is `{span:Span,include_chain:[Span]}`; the array is nonempty and ordered by the contribution's appearance in the semantic value. A `Span` is `{path:str,start:uint,end:uint}` with zero-based half-open offsets in the original UTF-8 file, `start <= end`; path is a canonical content-root-relative path. Line and Unicode-scalar column are computed from original source when displaying diagnostics, not serialized in this format. Each `pointer` is an RFC 6901 JSON Pointer into the body artifact, with the standard `~0` and `~1` escapes. It must resolve to an existing node or field; no duplicate pointers. Entries sort by pointer's unsigned UTF-8 bytes. Every object (including the root at pointer `""`) and every scalar value has exactly one entry, including scalar array items. Arrays themselves have no entry. Use the whole authored record for a node and its synthetic kind, the source literal including delimiters for an authored scalar, and the Document record for the root and format. Synthetic values use the shortest enclosing source span that caused their creation. When text nodes merge, concatenate their ordered origin arrays; do not coalesce noncontiguous spans. The chain contains include directive spans from outermost to innermost; the node span is the original included file span. Repeated includes have different pointers and chains even when original spans match. Retain identical adjacent origin objects; no other origins may be dropped. This representation records contributing spans, not a per-character reverse map; diagnostic ranges within decoded literals MUST use the internal byte map below.

For string decoding, map each decoded UTF-8 byte to the entire original scalar or escape span that produced it. A nonempty parser range maps from the first mapped start to the last mapped end. An empty range maps to the start of the next decoded scalar, or the closing quote at end. Thus a Markdown error on a decoded newline from `\\n` points at both bytes of that escape. The offset map is an internal parser requirement, not a serialized sidecar field. For a synthetic recipe block, origin spans point to the enclosing recipe string and its include chain; adapter-specific finer ranges, when available, replace the enclosing span. No synthetic span may refer to generated Markdown as if it were a source file.

## 4. Dependency artifact

`{format:"bloodmark-dependencies/1",nodes:[GraphNode],edges:[GraphEdge]}` is a separate publication-level artifact. `GraphNode` is `{kind:str,id:str}` where kind is `page`, `include_file`, `asset_file`, or `reference_source`. For files `id` is the content-root-relative path; page and reference_source IDs are identifiers under their respective namespaces. Identity is the pair `(kind,id)`, not `id` alone. Nodes are sorted by kind bytes then ID bytes, with no duplicates. They include every page and bibliographic source in the input snapshot plus every referenced include and asset, even when an included fragment contributes no output nodes.

A `GraphEdge` is `{from:GraphNode,relation:str,to:GraphNode,at:Span,include_chain:[Span]}`; endpoints must appear in nodes. Allowed relation triples are:

| from.kind | relation | to.kind |
|---|---|---|
| page, include_file | `includes` | include_file |
| page, include_file | `links` | page |
| page, include_file | `uses_asset` | asset_file |
| page, include_file | `cites` | reference_source |
| page, include_file | `recipe_ref` | page |

Edges record occurrences, not declared needs; duplicate occurrences are retained. `from` identifies the file's semantic owner, so a link authored in a fragment points from that fragment even if expanded several times. `include_chain` distinguishes repeated expansions; an edge outside included content has an empty chain. Direct include edges record the directive's own chain; the chain does not contain that directive itself. Nodes and dependencies are resolved against the same frozen snapshot as the body. The graph MUST NOT contain missing endpoints in a successful result. Fragment heading links resolve in the context of the expanded page; that validation result does not change the source owner of an edge.

Order edges lexicographically by tuple `(from.kind,from.id,relation,to.kind,to.id,at.path,at.start,at.end,include_chain)` where strings compare unsigned UTF-8 bytes, numeric offsets numerically, and chains compare span tuples lexicographically with shorter prefix first. Identical occurrence tuples are retained consecutively. Bibliographic records are held in a separate `bloodmark-sources/1` artifact `{format:"bloodmark-sources/1",sources:[Source]}`. Each Source is exactly `{id:str,title:str,author:str,url:str}`. IDs are unique and records sorted by ID in unsigned UTF-8 byte order. All four fields are nonempty. The registry includes all source declarations whether or not cited. A `reference_source` node exists for every registry entry, with exactly the same ID. A citation to a missing source fails before artifact emission. URL validation and rendering follow the publication profile; no network retrieval is implied.

## 5. Canonical serialization and semantic equivalence

Serialization is UTF-8 without BOM, object keys ascending by unsigned UTF-8 bytes, arrays in their specified order, no insignificant whitespace, and one trailing LF. Use lowercase `true`, `false`, `null`, and decimal integers without leading zeroes. Encode quotation mark and backslash as `\"` and `\\`; encode all U+0000–U+001F as lowercase `\u00xx` (even for LF and tab); emit all other scalar values as UTF-8 without escaping slash or non-ASCII. This specifies one representation for every allowed value rather than permitting multiple JSON escapes. Duplicate keys and invalid Unicode are errors.

Semantic comparison compares canonical body artifact bytes and ignores the entire separate provenance artifact. Resolved URLs, list tightness, alt text, source IDs and component props remain semantic and cannot be discarded to make tests pass. For page-independent comparisons, test both inputs under the same resolved page ID and publication profile. Compatibility fixtures compare the complete existing legacy output separately against the pinned Zig oracle; new-profile equality never rewrites legacy output.

Example body (the final physical line ends in LF):

```json
{"blocks":[{"children":[{"kind":"text","text":"Hello."}],"kind":"paragraph"},{"kind":"pony"}],"endnotes":[],"format":"bloodmark-body/1","page":"hello"}
```

Example empty graph (physical final LF):

```json
{"edges":[],"format":"bloodmark-dependencies/1","nodes":[]}
```

## 6. Integration requirements before acceptance

The schema below defines the closed structural wire format. Cross-object constraints in this document, publication URL and path validation, commonmark input semantics, error behavior, rendering bytes, and fixture manifests are additional normative constraints not expressible by JSON Schema alone. They need separately reviewed tests. Syntax diagnostics follow parser-contract (including ELEX); semantic diagnostics use the categories and ordering in SPEC section 5. See PUBLICATION-CONTRACT.md for phase precedence, ELEX and diagnostic encoding. Remaining message goldens need review. A failed validation emits no successful artifact or new publication tree.

## 7. Machine-readable schema and examples

The authoritative structural schema is [ir-contract/schema.json](ir-contract/schema.json), a JSON Schema 2020-12 schema. Run the reproducible validator and examples as described in [ir-contract/README.md](ir-contract/README.md). Schema acceptance alone is not publication acceptance: cross-field, ordering, source mapping, decoding, URL, and referential constraints remain separate requirements. The example corpus is provisional, not a frozen acceptance gate.
