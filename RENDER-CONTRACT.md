# Blood Mark rendering and components: contract

**Status: contract baseline for the Milestone 0 freeze at revision `bloodmark-m0-freeze-1`, pinned by `FREEZE.json`.** This document specifies the concrete bytes for the compiler-owned portion of a publication: template fragments, notes and citations, the fixed island, the page shell, the stylesheet and the CSP. It does not claim that current Zig Boris, Oliver, Cujo, or knap already implement these templates. It does not change legacy Markdown rendering. Both Boris implementations must use the same template bytes and independently authored fixtures for the new Blood Mark profile.

## Boundary and encoding

The component renderer consumes already validated and resolved semantic nodes, including resolved output URLs, and produces an HTML fragment. It must not parse source text, perform I/O, discover links, or run author code. It produces UTF-8 without BOM using LF line endings. Template literals below include one LF after each complete block; inline templates include none. Literal spaces and attribute order are significant. `T(x)` denotes escaping `&` as `&amp;`, `<` as `&lt;`, and `>` as `&gt;`; `A(x)` additionally escapes `"` as `&quot;`. Escaping operates on Unicode scalar values, exactly once, after validation and URL resolution. Values are never pre-escaped HTML. No normalization, typography transformation, locale-sensitive sorting, current time or randomness is applied.

A component's human-readable fields are plain text, not Markdown or HTML. Text must be nonempty after trimming ASCII whitespace as in SPEC.md section 6; the original untrimmed value is rendered. Source strings with line breaks are escaped and retained as text; HTML whitespace collapse follows HTML rules. Reject U+0000–U+0008, U+000B, U+000C, U+000E–U+001F and U+007F before rendering; accept tab, LF and CR. Reject invalid UTF-8 and surrogate code points at input validation.

Routing, asset copying and URL resolution are defined by [PUBLICATION-CONTRACT.md](PUBLICATION-CONTRACT.md); the shell, CSS and island bytes are specified below. This contract alone does not establish complete page-byte parity; CommonMark/GFM serialization and host integration remain separate gates. `URL(asset)` below is a trusted resolved output URL, not the author-supplied `asset:` string. The IR stores resolved URLs per PUBLICATION-CONTRACT.md. Apply A once when writing attributes. Authors cannot supply classes, attributes or styles.

## Static component templates

Each code fence below illustrates the exact HTML bytes for the fixed parts, not substitution syntax in document source. Each rendered top-level component ends with LF. Attribute values always use double quotes; void `<img>` uses HTML syntax without a trailing slash. `children` list items are rendered in source order. Nested component elements shown on one line have no inserted whitespace beyond the literal template.

**Callout:** The source field `kind` maps to IR `style`; `style` is one of `note`, `tip`, `info`, `warning`, `danger`; `title`, `text` are nonempty plain strings. The title is a paragraph with strong emphasis and does not contribute a structural heading.

```text
<aside class="bloodmark-callout bloodmark-callout--{kind}"><p class="bloodmark-callout__title"><strong>{T(title)}</strong></p><p>{T(text)}</p></aside>\n
```

**Figure:** `decorative` defaults false; when true alt is exactly empty, otherwise alt is nonempty; caption is nonempty. Output does not include a `role` attribute; HTML's empty alt marks a decorative image.

```text
<figure class="bloodmark-figure"><img src="{A(URL(src))}" alt="{A(alt)}"><figcaption>{T(caption)}</figcaption></figure>\n
```

**Comparison:** both images and their alt descriptions and a caption are required. This static fallback makes both images visible, in source order, with explicit labels. It provides no interactive control by itself.

```text
<figure class="bloodmark-comparison"><div class="bloodmark-comparison__item"><span>Before</span><img src="{A(URL(before))}" alt="{A(before_alt)}"></div><div class="bloodmark-comparison__item"><span>After</span><img src="{A(URL(after))}" alt="{A(after_alt)}"></div><figcaption>{T(caption)}</figcaption></figure>\n
```

**Slider:** label required; 2–20 slides each with image, nonempty alt and caption. The list remains readable without scripting.

```text
<section class="bloodmark-slider" aria-label="{A(label)}"><ol><li><figure><img src="{A(URL(item.src))}" alt="{A(item.alt)}"><figcaption>{T(item.caption)}</figcaption></figure></li>{remaining list items in source order}</ol></section>\n
```

**Quiz:** question required; 2–10 distinct nonempty choices, exactly one correct. The answer is visible through a native disclosure with no script, so it works with keyboard and assistive technology. The list contains all choices; the text in the disclosure is the correct choice's text, repeated verbatim and escaped. Answers are present in the page source, and this is not an assessment or secrecy feature.

```text
<section class="bloodmark-quiz"><p class="bloodmark-quiz__question">{T(question)}</p><ol><li>{T(choice.text)}</li>{remaining list items in source order}</ol><details><summary>Show answer</summary><p>{T(correct_choice.text)}</p></details></section>\n
```

**Pony:** at most one per page, absent from included fragments. Its exact UTF-8 fragment is:

```text
<footer class="pony">🐎 This page has been checked by a very small horse.</footer>\n
```

The literal text `\n` shown in these templates represents one byte `0a`, not two bytes. Template placeholders are illustrative notation, never literal output.

## Notes, citations, and page tail

The contract requires one shared numbering sequence assigned by first reference, an occurrence count per note, backlinks to every reference, and no dangling targets. SPEC.md section 4 makes Note and Cite inline nodes. References therefore render inline without LF:

```text
<sup id="fnref-{N}-{K}"><a href="#fn-{N}">{N}</a></sup>
```

Here N and K are positive decimal integers, starting at 1 without zero padding; the IR resolver assigns them before rendering. References to one citation source share its numbered endnote and receive distinct K values; a footnote and a bibliography source cannot alias solely because their names are equal. A missing or unused footnote definition fails validation; a missing citation source fails. The forward anchor has only the number as its accessible name. Whether a more descriptive name is needed remains an accessibility decision; changing its bytes also requires reconciling SPEC section 4.

The shared endnote list follows all ordinary body blocks and precedes the pony, regardless of the pony's source position. Pony is collected while processing the body and rendered once at the end. If there are no references, omit the entire endnote section. Definitions do not render where declared. Notes and citations have separate typed identities; collect their first references in one ordered list, assigning N consecutively. Each use of that same identity assigns K consecutively starting at 1. Render the section with no indentation and a single LF at the end of each line:

```text
<section class="endnotes"><ol>\n
<li id="fn-{N}">{CONTENT}{BACKLINKS}</li>\n
</ol></section>\n
```

Repeat the `<li>` line in ascending N. `CONTENT` for a footnote is its validated CommonMark inline children serialized without surrounding `<p>` or LF. A citation's content is `{T(author)}. {T(title)}. <a href="{A(url)}">{T(url)}</a>`. For each reference in ascending K append one ASCII space followed by `<a href="#fnref-{N}-{K}" aria-label="Back to reference {N}.{K}">↩</a>`. Numbers use ASCII decimal without leading zeroes. The literal `\n` above denotes LF, not a backslash in output. Reserved IDs `fn-{N}` and `fnref-{N}-{K}` are rejected for authored IDs. Each fragment target MUST exist exactly once. Forward links have accessible text N, and backlinks have the labels specified above.

## Fixed island

Emit one shared fixed island for every page with at least one of the five component types, including pages whose only component is a callout or figure; no component means no script. Output the script bytes below exactly to `_bloodmark/islands-v1.js` within the output root. The checked-in [islands-v1.js](render-contract/islands-v1.js) is the specified asset; its bytes must equal the listing below. The site renderer appends `<script src="{A(ISLAND_URL)}" defer></script>\n` once immediately before its closing body tag, where `ISLAND_URL` is the host resolver's URL for that exact output file, `/_bloodmark/islands-v1.js` per PUBLICATION-CONTRACT.md. The site base and path resolver must use the same settings as other emitted assets. The surrounding shell is specified below. The file is UTF-8 without BOM, LF line endings, and a final LF. Hash its exact bytes in the release manifest. No per-document JavaScript is permitted.

```javascript
(function () {
  "use strict";
  document.querySelectorAll(".bloodmark-slider").forEach(function (slider) {
    var list = slider.querySelector("ol");
    var items = Array.prototype.slice.call(list.children);
    var current = 0;
    var controls = document.createElement("div");
    controls.className = "bloodmark-slider__controls";
    function button(label, delta) {
      var element = document.createElement("button");
      element.type = "button";
      element.textContent = label;
      element.addEventListener("click", function () {
        current = (current + delta + items.length) % items.length;
        items[current].focus();
      });
      return element;
    }
    items.forEach(function (item) { item.tabIndex = -1; });
    controls.appendChild(button("Previous slide", -1));
    controls.appendChild(button("Next slide", 1));
    slider.insertBefore(controls, list);
  });
}());
```

This is a fixed progressive enhancement, not a slideshow that hides content. Initially all slides remain in the document and visible. Native buttons are keyboard operable; activating either moves focus to a list item, wrapping around. Native quiz disclosure remains usable without scripting. Comparison, callout and figure need no enhancement. The script does not fetch, persist, read clock/randomness, execute author input, or add reader-specific content. If JavaScript is unavailable or fails, the original static markup remains usable. Compiler CSS must provide a visible focus indicator on `.bloodmark-slider li:focus`; if CSS is unavailable the browser's default focus indicator must remain. Host integration must ensure no CSP prevents this same-origin external script; it must not relax `script-src` to allow inline code.

## Validation and required independent fixtures

Negative component cases must cover every required field absent, unknown and duplicate fields, wrong types, invalid enum and bounds, missing/unlisted asset, alt/decorative mismatch, and escaped hostile-looking input as ordinary text. The checked-in [components.html](render-contract/goldens/components.html) full-page golden and its [components.json](render-contract/goldens/components.json) input cover all five component types and two sliders; they are authored separately from the implementation and are not generated by it. Remaining required independent fixtures include at least one exact-byte fixture per component, multiple components to verify their order and script inclusion count, source paths with `&`/quotes where allowed, accented and non-ASCII content, all HTML text and attribute escaping characters, and no-script keyboard access for the quiz. Browser-level keyboard tests must cover the script separately.

CommonMark body rendering and GFM serialization require separately pinned upstream conformance fixtures. Oliver's standalone 0.31.2 results are evidence about that engine, not the Blood implementation. Both hosts must render the same approved semantic nodes to the same body bytes under this new profile, but only the common semantic intersection of front doors can be tested for cross-front-door equivalence. Legacy Zig output remains gated against its own pinned oracle contract.

## Integration dependencies and remaining gates

- **Body IR.** The body tree, provenance, endnotes, ID rules and resolved URLs are specified in [IR-CONTRACT.md](IR-CONTRACT.md) and its schema and fixture families; component props in this document presume typed validated IR nodes. Emitting the complete IR is an implementation milestone, and independently reviewed golden fixtures for the remaining nodes remain required.
- **Routes and assets.** Page routes, asset copying and URL encoding are specified in [PUBLICATION-CONTRACT.md](PUBLICATION-CONTRACT.md) (`Routes`). Host output fixtures against those routes remain a release gate.
- **Shell, stylesheet and island.** The exact page shell, `site-v1.css`, `islands-v1.js` and the CSP guidance are specified in this document. Host integration with those bytes and the output tree remains an implementation and host gate; do not assume current knap already implements this contract.
- **Endnotes and citations.** The shared numbering, forward references and backlink bytes are specified here and in SPEC.md section 4; heading ID namespace rules are in SPEC.md section 4 and IR-CONTRACT.md. Dedicated endnote output goldens beyond the examples here and accessibility review (including screen-reader checks) remain release gates.
- **Recipes.** Cooklang embedding, adapter mapping and provenance are specified in [RECIPE-CONTRACT.md](RECIPE-CONTRACT.md); rendering recipe blocks through the pinned CommonMark 0.31.2 serializer with GFM extensions disabled for generated recipe Markdown, and exact recipe HTML bytes, remain Milestone 7 gates.
- **CommonMark and GFM profile.** The profile and pinned corpora are specified in SPEC.md sections 1 and 4 and in [upstream/README.md](upstream/README.md). Implementing that profile, extension isolation and byte-exact serialization in each host remains Milestone 3 and 5 work, and is independent of current Oliver behavior.
- **Diagnostics, outcomes and failure semantics.** Publication phases, precedence, outcome classes, exit statuses, streams and asset failure rules are specified in [PUBLICATION-CONTRACT.md](PUBLICATION-CONTRACT.md) and SPEC.md section 5. Exact content-message goldens and the remaining host/recovery scenario packs remain release gates (see [acceptance/recovery/README.md](acceptance/recovery/README.md)).

The fragment, shell, stylesheet and island bytes are specified here. Complete publication acceptance still requires independently reviewed expected-byte fixtures for CommonMark/GFM and the remaining component cases, host integration, browser and screen-reader checks, and the open recovery packs listed in [WORKPLAN.md](WORKPLAN.md).

## Concrete fragment examples

For a callout whose IR `style` is `warning`, title is `Heat & steam` and text is `Keep <clear>.`, the expected output is the following single line followed by one LF:

```html
<aside class="bloodmark-callout bloodmark-callout--warning"><p class="bloodmark-callout__title"><strong>Heat &amp; steam</strong></p><p>Keep &lt;clear&gt;.</p></aside>
```

For a nondecorative figure whose resolved URL is `/images/a&b.png`, alt is `A "pony"`, and caption is `Small & bright`, the output is the following single line followed by one LF:

```html
<figure class="bloodmark-figure"><img src="/images/a&amp;b.png" alt="A &quot;pony&quot;"><figcaption>Small &amp; bright</figcaption></figure>
```

For one footnote referenced twice, with inline content `Hello & goodbye`, the two inline reference fragments and the page-tail fragment are respectively:

```html
<sup id="fnref-1-1"><a href="#fn-1">1</a></sup>
<sup id="fnref-1-2"><a href="#fn-1">1</a></sup>
<section class="endnotes"><ol>
<li id="fn-1">Hello &amp; goodbye <a href="#fnref-1-1" aria-label="Back to reference 1.1">↩</a> <a href="#fnref-1-2" aria-label="Back to reference 1.2">↩</a></li>
</ol></section>
```

The line breaks after the first two fragments above separate examples and are not part of either inline fragment. Endnote content is rendered from the IR `children` for both kinds; citation children already contain the author, title and link described in IR-CONTRACT.md, so the renderer must not synthesize them a second time.

## Script verification

Run `node render-contract/test-accessibility.cjs` with Playwright available to Node and Google Chrome installed at the default macOS path, or set `CHROME_PATH` to a Chromium executable. The test loads the checked-in full-page fixture with the specified CSP and stylesheet. It checks the script bytes, no-script slide visibility and keyboard disclosure, one set of controls per slider, keyboard operation and focus wrapping, independent sliders, and the focused slide outline. It does not verify a screen reader or host compiler output; those remain release gates.

## Publication shell, stylesheet, and CSP

For this profile, emit the UTF-8, LF-terminated stylesheet [site-v1.css](render-contract/site-v1.css) unchanged at `_bloodmark/site-v1.css`. Its URL is `/_bloodmark/site-v1.css`. The page shell is the following exact sequence; the document language is fixed to `en`, `{T(title)}` is the validated title, and `{BODY}` the serialized body including its final LF. The body contains the document's H1 and page tail. The script line is included exactly once only when the body contains at least one component; omit that entire line otherwise. The stylesheet is always included. Values are escaped once as above.

```text
<!doctype html>\n
<html lang="en">\n
<head>\n
<meta charset="utf-8">\n
<meta name="viewport" content="width=device-width, initial-scale=1">\n
<title>{T(title)}</title>\n
<link rel="stylesheet" href="/_bloodmark/site-v1.css">\n
</head>\n
<body>\n
<main>\n
{BODY}</main>\n
{SCRIPT}</body>\n
</html>\n
```

The hosting response should send `Content-Security-Policy: default-src 'none'; base-uri 'none'; object-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; form-action 'none'; frame-ancestors 'none'`. This header is a host responsibility, not an HTML byte or a substitute for URL validation. The profile's local images and fixed external assets work under it; hosts that permit external images must explicitly adjust `img-src`. The stylesheet preserves visible keyboard focus, including the programmatically focused slide. Without CSS, user-agent focus styling remains available.

[components.html](render-contract/goldens/components.html) is the checked-in full-page byte golden for all five component types, including two sliders to exercise independent behavior. Its input is [components.json](render-contract/goldens/components.json) with page title `Component examples`. It is independently reviewable and is not generated by the implementation. CommonMark/GFM body serialization, dedicated endnote goldens and exact diagnostic-message goldens remain separate review gates.
