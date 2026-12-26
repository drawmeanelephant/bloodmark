# Recipe mapping examples

These independently written examples specify decoded adapter inputs, expected adapter Markdown, and the flat portable facet. Each input below includes its final LF. Markdown examples include the final blank line. They are review fixtures, not evidence that either host implements the proposed IR; heading IDs and output URLs are deliberately excluded until those profiles are pinned.

## Preparation and timer

Input:

```text
Mix @onion{1}(peeled) in #pan for ~{3%minutes}.
```

Expected adapter Markdown:

```markdown
## Ingredients

- onion — 1 (peeled)

## Cookware

- pan

## Method

1. Mix onion in pan for 3 minutes.

```

Expected facet (the portable `recipe` node also has `kind` and parsed `blocks`):

```json
{"ingredients":[{"name":"onion","quantity":{"amount":"1","unit":""},"preparation":"peeled","recipe_ref":""}],"cookware":[{"name":"pan","quantity":{"amount":"","unit":""}}],"timers":[{"name":"","quantity":{"amount":"3","unit":"minutes"}}]}
```

## Recipe reference

Input:

```text
Pour over with @./sauces/hollandaise{150%g}.
```

Expected adapter Markdown:

```markdown
## Ingredients

- [[sauces/hollandaise]] — 150 g

## Method

1. Pour over with hollandaise.

```

Expected ingredient: `{"name":"hollandaise","quantity":{"amount":"150","unit":"g"},"preparation":"","recipe_ref":"sauces/hollandaise"}`. Cookware and timers are empty. Resolve the synthetic wiki link and emit exactly one `recipe_ref` edge to page `sauces/hollandaise`; the target must exist.

## Refusal and warning

`Rest for ~{}.` is a fatal adapter refusal. `Add @flour{200%g to the bowl.` degrades to literal text and emits the `unclosed-braces` warning. Neither example fixes host-specific diagnostic prose or exact source ranges.

## Pinned seam check

Run `./recipe-contract/test-oracle.sh [path/to/boris]` (default: `~/dev/boris`) with Zig 0.17.1 and Git. The script exports commit `13c1604c2c00d987b62480da7720e52a3adcbeec` to a temporary directory, resolves Oliver using the exported dependency hash, and runs [oracle.zig](oracle.zig). It leaves the source checkout untouched. An uncached dependency requires network access. A failing assertion reports a mismatch; the fixtures remain independent expectations. Zig also runs tests imported from the seam.

The four examples above passed against the pinned seam with Zig 0.17.1. The check compares the two complete Markdown strings and flat facets, refusal status for the empty timer, and the warning identity and literal degradation for the unclosed braces. It does not exercise publication link resolution, source mapping, or the proposed frontmatter rule; those require an integrating host.
