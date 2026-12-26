# Language and inclusion contract proposal

Review status: proposed replacement for the corresponding portions of SPEC.md, not yet a frozen implementation contract. It resolves the inline and inclusion contradictions without changing existing CommonMark syntax. It does not assert that a standalone `.bmark` file type-checks as Blood: it uses a closed syntactic subset of Blood and implicit schema names. Blood's own type checker is not run on documents. A future goal of actual Blood type-checking requires publishing schema declarations and proving every allowed literal against a pinned Blood compiler.

## Source envelope

A page is `const DOCUMENT: Document = Document { ... }`; a fragment is `const FRAGMENT: Fragment = Fragment { ... }`. Exactly one declaration is accepted, followed only by whitespace or comments. The opening token, annotation and record name MUST match the chosen root. Document and Fragment are schema names, not imports; no other declaration, call, qualified name, expression, interpolation or executable construct is accepted.

Use the existing SPEC.md section 2 lexical rules with these corrections: CRLF counts as one newline everywhere outside string literals, and LF counts as one newline; a lone CR is an error. The 1 MiB string limit applies to decoded UTF-8 bytes; the 8 MiB file limit applies to original bytes. `needs` sorting is ascending unsigned UTF-8 byte order. The parser rejects NUL in any string. For all values the original span includes delimiters; a string-content span excludes its quotes. Line and column refer to original source, never the decoded string.

Each decoded string MUST retain an offset map: for each decoded UTF-8 byte, store the original half-open span that produced it. All bytes of an escape's decoded scalar map to the entire original escape; bytes of a literal scalar map to that scalar's original UTF-8 byte span. A decoded zero-width position maps to the beginning of its next scalar, or the closing quote when at end. To map a nonempty decoded range, take the start of its first mapped span through the end of its final mapped span. This lets both parsers point through escaped newlines and Unicode. For `"a\\nb"` decoded bytes `a`, LF, `b` map respectively to source `a`, source `\\n`, source `b`; a diagnostic on the LF spans both source escape bytes.

The closed grammar allows the exact record types and field schemas in SPEC.md, modified below. A validator rejects record names in wrong positions, missing/unknown/duplicate fields and wrong field types. A parser MUST NOT accept an arbitrary Blood program by invoking a Blood compiler.

## Structured prose

Keep `Markdown { text: STRING }` and `Commonmark { text: STRING }` as separate, self-contained block parsing contexts. Reference definitions in one block do not reach another. These strings have no special Blood Mark inline syntax; code fences and code spans remain entirely under the selected Markdown parser's control. This decision prevents inline extension precedence from silently changing CommonMark.

Add `Paragraph { content: [INLINE, ...] }` to `Document.body` and `Fragment.body`, where `INLINE` is one of:

- `Text { text: STRING }`: emits literal text. Spaces are authored explicitly; strings concatenate with no inserted spacing. Empty text is allowed.
- `InlineMarkdown { text: STRING }`: parsed as CommonMark 0.31.2 inline content only, with all extensions disabled. A line ending, HTML inline node, link, image, or unresolved reference-link syntax is invalid; this restriction avoids introducing undeclared graph edges through this variant. Text, code spans, emphasis, strong emphasis, entities and backslash escapes are allowed. Output becomes the corresponding inline IR children.
- `Wiki { target: STRING, fragment: STRING, label: STRING }`: fields and resolution as SPEC.md; `fragment` defaults to empty. It is an inline node, never a block. Its label is escaped plain text, not Markdown. It contributes `page:<target>` to needs.
- `Note { id: STRING }`: inline note reference. Its definition is a `Footnote` block. It contributes no dependency.
- `Cite { source: STRING }`: inline citation. It contributes `source:<id>`.

`Paragraph.content` must contain at least one item. It becomes one paragraph IR node whose children are the concatenated inline nodes; it is not assembled into a Markdown string and reparsed. To express formatted linked text, authors may use the existing Markdown link syntax inside a Markdown block, or use a plain-text Wiki label. No nested inline arrays or component calls are implied by this proposal. Footnote definitions remain top-level blocks and are collected across the fully expanded page before validating references. Their scope is the expanded page, so a duplicate ID from repeated fragments is an error, not an automatic rename.

## Fragments and includes

`Fragment { needs: [STRING, ...], body: [BLOCK, ...] }` is the only fragment root. Both fields are required. A fragment has no page ID, title, tags, sources or page metadata. It is not separately published, does not need an H1, and MUST NOT contain `Pony` or `Source`. Nested includes are allowed. `body` otherwise has the same permitted block variants as a page. Footnotes in fragments use the containing page's namespace. Headings are checked in their final position after expansion, not against a separate fragment title. This makes it possible to include a valid fragment without introducing a second page H1.

Files beneath `includes/` are fragments and never discovered as pages; all `.bmark` files elsewhere are pages. Includes may refer only to `.bmark` paths beneath `includes/`; a file in the wrong location or with the wrong root is an error. A fragment may reference a page-level source through `Cite`, resolved globally after expansion. Exact source registry construction remains a separate graph contract.

`Include { path: STRING }` appears in a page or fragment body and splices the target fragment body at that position, preserving each copied node's original source path and span, together with an ordered include-site chain for diagnostics. Resolve paths from the content root; enforce containment and limits as SPEC.md. Reject active-stack cycles and limit nesting to 32 includes; count the root-to-first-include edge as depth 1. Repeated noncyclic inclusion is valid unless the expanded page would violate another rule (for example duplicate heading or footnote IDs). No implicit heading renumbering or anchor prefix is performed.

Each fragment declares its own **direct** needs, meaning dependencies explicitly present in its own source, including its immediate includes, links, assets and citations. Its `needs` list must equal that direct set. A page's `needs` must equal the union of dependencies directly present in the page and all dependencies discovered in all transitively included fragments, including every immediate and nested `include:` edge. This is a deliberate difference between fragment and page contracts: a page declares the full published record's closure, while each reusable fragment declares what it directly names. Sort and deduplicate the set before comparison. Unknown or unused declared needs and discovered-but-undeclared needs fail; include cycles are reported before closure comparison.

Example of a page and a fragment (two separate files):

```blood
// content/journal/first.bmark
const DOCUMENT: Document = Document {
  id: "journal/first",
  title: "First post",
  needs: ["include:includes/details.bmark", "page:about"],
  body: [
    Markdown { text: "# First post" },
    Paragraph { content: [Text { text: "More in " }, Wiki { target: "about", label: "About" }, Text { text: "." }] },
    Include { path: "includes/details.bmark" },
  ],
}
```

```blood
// content/includes/details.bmark
const FRAGMENT: Fragment = Fragment {
  needs: [],
  body: [Markdown { text: "## Details\n\nHello." }],
}
```

The example presumes an `about` page exists. It illustrates the proposed source and dependency rules; it is not a frozen test fixture or proof of standalone Blood type-checking.

## Required independently reviewed acceptance cases

Before parser handoff, freeze source and expected diagnostics/IR for: root type mismatch; duplicate/unknown/missing field; empty/nonempty paragraph; concatenation of Text, Wiki, Note and Cite in the same paragraph; inline Markdown forbidden line break, link, image and HTML; string escape source mapping; LF/CRLF and lone CR; include one fragment successfully; direct and indirect cycle; repeated fragment with and without duplicate IDs; include of page and page discovered in includes; nested depth 32 and 33; direct fragment needs versus page transitive closure; and a missing fragment where no output tree is changed. The reviewer must own expected fixtures independently from Luna's implementation.

## Still open outside this proposal

The exact source registry and graph artifact; real Blood type-checking as opposed to syntax; complete inline CommonMark AST policy; Markdown engine support for exact GFM; heading slug compatibility; all renderer bytes and error-message/phase-order contracts; complete schema and golden files; repository/module integration boundaries. Do not hand the full spec to an implementer until those are resolved and fixtures reviewed.
