# Embedded recipe contract, version 1

Status: contract baseline for the Milestone 0 recipe decision, independently reviewed and frozen at revision `bloodmark-m0-freeze-1`; neither host is claimed to implement it yet. Expected messages, spans and fixture bytes below are hand-authored from the pinned seam and the pinned Blood Mark contracts. Changes to fixture bytes require contract review.

## Release pin and boundary

This profile uses one complete adapter pin, separate from the legacy parity oracle pin:

- Zig Boris commit `13c1604c2c00d987b62480da7720e52a3adcbeec`, files `src/cooklang_seam.zig` and `docs/contracts/cooklang-compatibility.md`, adapter identity `boris-cooklang-seam-v1`.
- Oliver archive `af2233b` with dependency hash `oliver-1.3.0-LOsZkGUXLwB9ygrMZ3drtbYkQzvjPkI9B68MK-BsVKvU`, as locked by that Boris `build.zig.zon`.
- This pin is independent of the legacy parity pin, which exports Zig Boris `b19bccc3b3acb8be20692d6c7c32750affc982be` and Blood `643ac976799cb9a1086f6725368b762c82aa4ac6` for [the legacy oracle gate](oracle/README.md). Do not substitute either pin for the other.

A release lock MUST record the complete adapter source identity, the Oliver source revision and dependency hash, and the release toolchain, not only the adapter identity string. A host MUST NOT silently update the adapter, Oliver, its escape set, its limits, or its warning text. This is a new embedded profile, not a change to either host's existing whole-tree Cooklang mode or legacy graph exports.

## Input and mapping

`Recipe { text: STRING }` has exactly one required field `text`, whose decoded UTF-8 bytes are one Cooklang body. A page may contain multiple independent `Recipe` blocks; they are not flattened into the legacy `graph.json` v0.4 single facet.

Frontmatter is forbidden. Before invoking the adapter, reject a decoded body whose first line is a frontmatter opener as the pinned seam recognizes it: the first three bytes are exactly `---`, followed only by zero or more ASCII spaces or tabs, and then EOF, LF, CRLF, or a lone CR. This rejects both closed and unclosed frontmatter, including trailing spaces or tabs, before the seam can strip or warn about it. Emit `ERECIPE` at the decoded `---` range `[0,3)` with message `recipe frontmatter is forbidden`; do not invoke the adapter and do not let the legacy body-only seam warn and degrade it.

Otherwise apply the pinned adapter exactly once per `Recipe` node, with its escaping, limits and field extraction unchanged:

1. Feed the decoded `text` to `boris-cooklang-seam-v1`.
2. Copy adapter `ingredients`, `cookware`, and `timers` into the `recipe` body node in authored occurrence order. Preserve exact `name`, `amount`, `unit`, `preparation`, and `recipe_ref` strings without numeric conversion, scaling, merging or inference. An absent ingredient reference maps to `""`; a present reference uses the adapter's normalized ID (with `./` and a trailing `.cook` removed). This differs from legacy `graph.json`'s `recipeRef: null` and camel-case key.
3. Take the adapter's complete Markdown output and parse it into `blocks` under the CommonMark 0.31.2 profile with GFM extensions disabled, the same rules as a `commonmark` value in [SPEC.md](SPEC.md) section 1. The adapter escapes author-controlled Markdown structure, and disabling extensions keeps author URL-like text in steps from becoming GFM extended autolinks. Generated Markdown is data output, never Blood Mark source and never trusted HTML.
4. Generated `## Ingredients`, `## Cookware`, and `## Method` groups appear only when emitted by the seam; author sections become `###` headings, notes become blockquotes, and steps become ordered-list items. They are ordinary body blocks at the recipe's position. Do not insert a second ingredient list or infer steps from the flat facet.
5. Only unescaped adapter-generated `[[id]]` tokens are recipe wiki links. The adapter escapes all author-written `[` and `]`, and because generated Markdown is parsed with extensions disabled, no author-written Markdown link, raw HTML or GFM extended autolink can arise. Convert each such token to a resolved `link` inline node with destination `/<id>/` under [PUBLICATION-CONTRACT.md](PUBLICATION-CONTRACT.md) routes, null title, and one plain-text child equal to the target page's validated `title`; this default label matches the existing Boris `[[id]]` behavior for a titled page. Do not parse generated Markdown as containing author HTML or author links.
6. Generated headings receive IDs from their CommonMark plain text using the exact algorithm in [SPEC.md](SPEC.md) section 4, share the page heading-ID namespace, and are validated in the final expanded page. Heading order and collisions are checked after include expansion; collisions fail `EHEADING`. Multiple recipe nodes remain independent.

[IR-CONTRACT.md](IR-CONTRACT.md) defines the closed `recipe` block schema. [RENDER-CONTRACT.md](RENDER-CONTRACT.md) and the pinned CommonMark HTML serialization define output bytes.

## Dependencies and provenance

For each ingredient in the node with nonempty `recipe_ref`:

- Require the normalized ID to satisfy the lowercase [SPEC.md](SPEC.md) page-ID grammar (`[a-z0-9]+(-[a-z0-9]+)*` segments). The adapter's own grammar also permits uppercase characters, underscores and dots; Blood Mark does not, and never case-folds IDs.
- Resolve the ID in the same frozen content snapshot as the containing page. It must name an existing page. A missing target or an ID outside the Blood Mark page grammar fails `ELINK`; do not emit a successful body or graph.
- Emit one `recipe_ref` dependency edge per authored ingredient occurrence from the owning page or include file, with the include chain required by IR-CONTRACT. Repeated occurrences produce repeated edges, even when their spans are identical.
- Resolve the generated wiki link to the same page and output URL, but do not emit an additional `links` edge for that synthetic link.
- Whether the target page itself contains a recipe is not required.

Provenance never uses generated Markdown offsets. Because the pinned seam returns no token source map on success, origins for the synthetic `recipe` node, its synthetic fields and `blocks`, and every `recipe_ref` edge's `at` span use the shortest enclosing authored source span: the complete `text` string literal of that `Recipe` record, including its opening and closing quote bytes, plus the include chain. Preserve one edge per occurrence. If a future pinned adapter exposes a genuine finer source map, the shortest enclosing source span for that occurrence replaces the literal span; generated Markdown is never a span path. Generated heading IDs remain validated in the final expanded page.

Diagnostic locations use the adapter's reported line and byte column and can be finer than provenance origins. Map them through the decoded-string byte map as defined below.

## Diagnostics

Recipe adaptation runs in publication content-validation phase 5, alongside HTML, component, heading, note, citation, path and URL checks. Failed builds emit only errors; successful builds emit warnings only. Serialize and sort diagnostics exactly as [PUBLICATION-CONTRACT.md](PUBLICATION-CONTRACT.md) requires: compact UTF-8 JSON array, root-relative path, fields in order `code,path,start,end,message`, trailing LF, sorted by path bytes, numeric start, code bytes, message bytes, then numeric end. Root-relative path is the `.bmark` file containing the `Recipe` record. Diagnostics are emitted at most once per original `(path, start, end, code, message)`.

### Frontmatter prohibition

The pre-adapter check above emits `ERECIPE` with message `recipe frontmatter is forbidden`. Its source span is the original byte span mapped from decoded `[0,3)` for the initial `---`. The adapter is not invoked and no recipe output exists for that node.

### Adapter refusals (`ERECIPE`)

Map adapter fatal `ECOOKLANG` refusal to publication `ERECIPE` with the adapter message unchanged (do not add or strip the `ECOOKLANG` name). The pinned seam's complete fatal message set is:

- `control characters are unsupported in Cooklang bodies` for U+0000–U+0008, U+000B, U+000C and U+000E–U+001F in an author-controlled span. Tab, LF and CR are allowed. U+007F (DEL) is not refused by the pinned seam and is outside this fatal set.
- `` Cooklang timer needs a name or a `{duration}` `` for an empty timer such as `~{}`.
- `` Cooklang section needs a name between its `=` markers` ``.
- `` Cooklang recipe reference is not a valid page id: use `./` plus a content-root-relative path without traversal, whitespace, or `|`, `[`, `]`, `#`, `?`, `%` `` when `./` is absent, the normalized ID or display name is empty, or traversal/absolute forms are used.
- `` Cooklang recipe reference is not a valid page id: remove traversal, whitespace, and `|`, `[`, `]`, `#`, `?`, `%` `` when the derived ID fails the adapter's legacy entity/wiki grammar.
- `Cooklang token name is too long` for an ingredient, cookware, timer or section name longer than 256 UTF-8 bytes.
- `too many ingredients in one recipe` above 512 ingredients.
- `too many cookware items in one recipe` above 128 cookware items.
- `too many timers in one recipe` above 128 timers.

The counts are rejected on the occurrence that exceeds the bound; its located token is the adapter source position. Under the parser's 1 MiB decoded-string limit, the Oliver `InputTooLarge` (4 GiB source span) path is unreachable; an allocator failure is a host outcome, not an `ERECIPE` diagnostic.

### Adapter warnings (`WRECIPE`)

Map each adapter warning to `WRECIPE`. The publication message is `<adapter-identity>: <adapter-warning-message>`. The pinned adapter's warning message is itself `<warning-identity>: <detail>`, where the warning identity is the stable code emitted by Oliver. Thus the exact publication format is:

```text
boris-cooklang-seam-v1: <warning-identity>: <detail>
```

The reachable publication warning identities and details are:

- `unclosed-braces`: `` unclosed `{` (no `}` on the line) `` — a `{` with no closing `}` on the line. The literal degrades to escaped text.
- `unclosed-preparation`: `` unclosed preparation `(` (no `)` on the line) `` — a `(` after an ingredient's `{quantity}` with no closing `)`. The literal degrades to escaped text.
- `unclosed-block-comment`: `` unclosed block comment `[-` (no `-]` in the step) `` — a dangling `[-`. The literal degrades to escaped text.

`unclosed-frontmatter` is not reachable through this contract. The pre-adapter rule above rejects every opener the pinned `.yaml` seam recognizes, and the seam never enters Oliver's TOML (`+++`) mode: it calls `oliver_cooklang.cooklang.parse(..., .{})`, which maps `.none` to `.yaml`, so `frontmatter.fenceFor(.yaml)` is always `---`. The raw seam can emit `unclosed-frontmatter: front matter fence `---` never closed` in other integrations; publication must not rely on it.

For example, the warning for `Add @flour{200%g to the bowl.\n` is exactly:

```text
boris-cooklang-seam-v1: unclosed-braces: unclosed `{` (no `}` on the line)
```

Warnings do not fail publication and do not become errors merely because a construct degrades to literal text. Never reinterpret legacy graph diagnostics computed against generated Markdown as original-source positions.

### Source span mapping

The adapter returns body-relative, 1-based line numbers and 1-based **byte** columns. The pinned `Source.lineCol` increments the line at LF, CRLF or lone CR and counts bytes, not Unicode scalars. For each adapter diagnostic:

1. Convert `(line, byte column)` to a decoded byte offset in `text`: find the start of the requested decoded line, then `offset = line_start + column - 1`. If the line or column does not identify a byte within that line content (including column past the line end or a nonexistent line), the range is unreliable and falls back to step 3.
2. The decoded diagnostic range is the single decoded byte `[offset, offset+1)`. Apply the parser contract's decoded byte map: every decoded byte maps to the complete original source span of the scalar or escape that produced it. Map the range from its first byte's mapped start through its last byte's mapped end. Thus a byte inside a multibyte scalar spans the whole scalar, and a decoded LF produced by `\n` spans both source bytes of the escape. Frontmatter rejection uses the same map for decoded `[0,3)`.
3. If the adapter location is unusable, or a diagnostic has no adapter position (for example recipe-reference target resolution in phase 5, which has no token source map), point to the enclosing `text` string literal span including both quote bytes. Never invent a generated-Markdown offset. With an include chain, the diagnostic path remains the original source file and the chain stays in provenance.

Line and Unicode-scalar column in the original file for human display are derived from the mapped original span under [parser-contract/README.md](parser-contract/README.md); serialized diagnostics carry `path`, `start`, and `end`.

### Pinned adapter locations and messages

The following decoded-body positions were verified against the pinned seam:

| Decoded `text` | Adapter result | Decoded location | Diagnostic |
|---|---|---|---|
| `Rest for ~{}.\n` | fatal | line 1, byte column 10 (`~`, decoded offset 9) | `ERECIPE`: `` Cooklang timer needs a name or a `{duration}` `` |
| `Add @flour{200%g to the bowl.\n` | warning | line 1, byte column 11 (`{`, decoded offset 10) | `WRECIPE`: `` boris-cooklang-seam-v1: unclosed-braces: unclosed `{` (no `}` on the line) `` |
| `Prépare.\nAjoute @flour{200%g\n` | warning | line 2, byte column 14 (`{`, decoded offset 23) | `WRECIPE`: `` boris-cooklang-seam-v1: unclosed-braces: unclosed `{` (no `}` on the line) `` |

For a `Recipe` reference whose adapter ID is missing or invalid in the page graph, emit `ELINK` at the enclosing `text` literal span with message `recipe reference target "<id>" not found in the page graph` or `recipe reference target "<id>" is not a valid page id`. Both messages are normative in [PUBLICATION-CONTRACT.md](PUBLICATION-CONTRACT.md) and are pinned by fixtures; they do not change generic wiki-link diagnostics from other contracts.

## Rendering

Render only the recipe node's `blocks`, in order, with the same validated body renderer and pinned CommonMark 0.31.2 HTML serialization used for other body blocks. There is no recipe wrapper element, recipe CSS class, or additional HTML projection. The `ingredients`, `cookware`, and `timers` arrays are metadata and MUST NOT render a second time. Generated headings serialized from Markdown carry their publication `id` attributes; resolved recipe links carry their canonical page URL and target-title label. Emit no island script for recipe content alone: recipes are not one of the five component types. Endnotes, note references, and the pony follow the ordinary page-tail order in [RENDER-CONTRACT.md](RENDER-CONTRACT.md); the page shell and stylesheet use the exact pinned bytes in that contract.

The accepted simple examples in [recipe-contract](recipe-contract/README.md) pin exact adapter Markdown, flat facet, recipe-node JSON, resolved link URL, repeated-reference edges, page HTML and generated heading IDs. Those bytes rely on the pinned CommonMark HTML serialization for headings and lists and on RENDER-CONTRACT's page shell; no recipe-specific serializer is introduced. Unresolved CommonMark serializer details outside these fixtures remain governed by the pinned upstream corpus and the rendering contract.

## Fixtures, verifier and remaining work

The hand-authored fixtures under [recipe-contract/cases](recipe-contract/cases) are the reviewed contract baseline, not compiler output and not proof of either host's conformance. They cover preparation/timer, a recipe reference with target title and graph edge, repeated recipe-reference occurrences retaining duplicate edges, frontmatter rejection including trailing-space fence recognition, empty-timer refusal, unclosed-braces warning degradation, multibyte/escaped-newline source mapping, a missing recipe target, an invalid page ID after adapter normalization, and author URL text remaining plain text with GFM extensions disabled. Run:

```sh
python3 recipe-contract/verify.py
python3 -m unittest recipe-contract/test_verify.py
./recipe-contract/test-oracle.sh [path/to/boris]
```

`verify.py` checks fixture inventory, parser-contract decoded string mapping, diagnostic shape/order/messages, canonical recipe-node/facet/dependency JSON, adapter Markdown-to-block consistency, resolved URLs, graph endpoints and spans, generated heading IDs, and exact page HTML bytes. Its mutation tests prove those checks reject changed spans, messages, canonical bytes, facet/graph/HTML expectations and extra expected artifacts. `test-oracle.sh` exports the pinned Boris commit and runs `oracle.zig` against the locked Oliver dependency; it checks adapter output, exact warning/fatal messages and adapter line/column positions, not publication rendering or source maps. Neither check invokes a host compiler.

Still required before recipe implementation gates can close: host-level conformance tests on both implementations and the pinned oracle for warnings, refusals, bounds, repeated occurrences and includes, and generated-heading collisions in expanded pages. The recipe pin remains separate from the legacy parity oracle.
