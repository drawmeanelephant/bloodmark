# Recipe mapping fixtures and checks

This directory holds the Milestone 0 contract fixtures for the embedded Cooklang contract in [RECIPE-CONTRACT.md](../RECIPE-CONTRACT.md). The expectations are hand-authored from the pinned Zig Boris Cooklang seam and the pinned Blood Mark contracts, independently reviewed and part of the frozen baseline at revision `bloodmark-m0-freeze-1`. They are not compiler output, and offline verification does not establish host conformance.

## Pinned seam

- Zig Boris commit `13c1604c2c00d987b62480da7720e52a3adcbeec` (`src/cooklang_seam.zig`, `docs/contracts/cooklang-compatibility.md`)
- adapter identity `boris-cooklang-seam-v1`
- Oliver archive `af2233b`, dependency hash `oliver-1.3.0-LOsZkGUXLwB9ygrMZ3drtbYkQzvjPkI9B68MK-BsVKvU`

Run the reproducible seam check with Zig 0.17.1 and Git:

```sh
./recipe-contract/test-oracle.sh [path/to/boris]
```

The default repository is `~/dev/boris`. The script exports the exact commit to a temporary directory and resolves Oliver using the exported lock hash, so it leaves the checkout untouched and requires network access only when that dependency is not cached. `oracle.zig` checks the two simple adapter outputs and facets, the exact fatal empty-timer message and position, the exact warning messages and positions for unclosed braces, unclosed preparation, unclosed block comment, unclosed frontmatter, and the line-2 multibyte/escaped-newline warning position.

## Fixture cases

Each directory under `cases/` is an isolated content root. `source.bmark` contains the `Recipe` record; other `.bmark` files are target pages in the same snapshot. `expected.json` pins decoded recipe text, literal source span, diagnostics with original byte spans, expected needs and graph edges. Accepted cases may reference exact canonical artifacts under `expected/`:

| Case | Result | Pins |
|---|---|---|
| `preparation-timer` | accept, exit 0 | ingredient, cookware timer; adapter Markdown; facet; recipe node JSON; generated heading IDs `ingredients`, `cookware`, `method`; exact page HTML |
| `recipe-reference` | accept, exit 0 | `./sauces/hollandaise` normalization; target page title `Hollandaise sauce`; resolved link `/sauces/hollandaise/` with target-title label; one `recipe_ref` edge at the enclosing literal span; dependency and empty source artifacts; exact page HTML |
| `recipe-reference-repeated` | accept, exit 0 | two occurrences of the same recipe reference; repeated identical `recipe_ref` edges retained consecutively at the same enclosing literal span; both resolved links and list items; exact page HTML |
| `frontmatter` | reject, exit 1 | initial `---` rejected before the adapter with `ERECIPE`, message `recipe frontmatter is forbidden`, decoded `[0,3)` mapped to the `---` source bytes |
| `frontmatter-trailing-space` | reject, exit 1 | closed frontmatter whose opening line is `--- ` rejected before the adapter by the pinned seam's trailing-space fence rule; `ERECIPE` at the `---` bytes, adapter not invoked |
| `empty-timer` | reject, exit 1 | adapter fatal line 1, byte column 10 (`~{}`); `ERECIPE` message `` Cooklang timer needs a name or a `{duration}` `` at the `~` source byte; adapter message unchanged |
| `unclosed-braces` | accept warnings, exit 0 | warning line 1, byte column 11 (`{`); `WRECIPE` message `` boris-cooklang-seam-v1: unclosed-braces: unclosed `{` (no `}` on the line) ``; escaped literal degradation and page HTML; warning does not fail publication |
| `source-map` | accept warnings, exit 0 | `Prépare.\nAjoute @flour{200%g\n`: decoded `é` maps both bytes to its source scalar span, decoded LF maps to the two-byte `\n` escape, warning line 2 byte column 14 maps decoded offset 23 to `{`; explicit `mapping_checks` pin those three ranges |
| `recipe-ref-missing` | reject, exit 1 | adapter succeeds, then missing target `sauces/missing` fails phase 5 with `ELINK` at the enclosing recipe string literal; message `recipe reference target "sauces/missing" not found in the page graph` |
| `recipe-ref-invalid-id` | reject, exit 1 | adapter normalizes `@./sauces/Hollandaise` to `sauces/Hollandaise`, which fails the lowercase Blood Mark page-ID grammar in phase 5; `ELINK` at the enclosing literal with message `recipe reference target "sauces/Hollandaise" is not a valid page id` |
| `recipe-url-text` | accept, exit 0 | author URL text in a step stays plain text (no link, no warning) because generated recipe Markdown is parsed with GFM extensions disabled; exact adapter Markdown, node and HTML |

Adapter Markdown bytes and page HTML bytes are exact, including final newlines. Page HTML uses the RENDER-CONTRACT pinned shell and stylesheet link, includes no island script (recipes are not components), and relies on pinned CommonMark 0.31.2 HTML serialization for headings, lists and the resolved link. Generated recipe Markdown is parsed with GFM extensions disabled, so author URL text remains plain text. No recipe wrapper or second ingredient projection is rendered.

## Offline verification

Run from the repository root or any directory:

```sh
python3 recipe-contract/verify.py
python3 -m unittest recipe-contract/test_verify.py
```

`verify.py` checks the fixed eleven-case inventory and expected-artifact inventory, decodes each `Recipe` string literal with the parser-contract byte map, verifies literal spans and mapping checks, validates diagnostic shape, message format, adapter-position mapping, source spans and sort order, rejects noncanonical expected JSON, verifies recipe-node/facet consistency including post-adapter rejection artifacts, derives blocks from adapter Markdown to compare with the recipe node, checks generated heading IDs and heading-ID collisions, reconstructs exact page HTML from the fixture shell/blocks serializer, and checks dependency graph endpoints, `recipe_ref` edge spans and resolved link destinations.

`test_verify.py` copies the cases to temporary directories and proves the verifier rejects mutations to diagnostic spans, span text, warning messages, fatal messages, invalid-page-id reasons, missing post-adapter artifacts, mapping checks, canonical JSON formatting, facets, recipe nodes, HTML bytes, graph edges, page metadata, literal text and extra expected artifacts.

Observed on 2026-12-31 with Python 3.14.11 and Zig 0.17.1: both offline commands pass; `./recipe-contract/test-oracle.sh` passed against the cached pinned Oliver dependency and the exported Boris commit, reporting `57/57 tests passed`. The seam tests also confirm that a closed trailing-space frontmatter fence is stripped by the raw adapter, an unclosed trailing-space fence warns through the raw adapter, uppercase recipe references normalize to mixed-case IDs, and author URL text remains literal Markdown. The root `goldens.json` baseline pins the eleven case sources and expected artifacts, and the root `verify.py` runs both recipe checks. The harness and documentation files are pinned by `FREEZE.json`.

These checks establish fixture and harness integrity only. They do not execute a Blood Mark compiler, do not prove source-map conformance in either host, and do not cover bounds-sized refusals, include chains or heading collisions in expanded pages.
