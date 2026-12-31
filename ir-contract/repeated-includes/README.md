# Repeated and nested include fixture

These are hand-authored, independently reviewed contract expectations in the frozen baseline at revision `bloodmark-m0-freeze-1`, not compiler output. The source tree under `inputs/` uses LF and has three files:

- `pages/repeated.bmark` (413 bytes) expands `includes/outer.bmark` twice and `includes/inner.bmark` twice.
- `includes/outer.bmark` (198 bytes) contains one paragraph and includes `includes/inner.bmark` once.
- `includes/inner.bmark` (122 bytes) contains one paragraph.

Offsets are zero-based half-open UTF-8 byte offsets. The anchors are:

- Page `Document` record `[27,412)`, `id` literal `[44,54)`, heading record `[166,220)`, level token `[183,184)`, heading id literal `[190,200)` and heading text literal `[208,218)`.
- Page include directives: outer first `[226,266)`, inner first `[272,312)`, outer second `[318,358)`, inner second `[364,404)`.
- Outer fragment: paragraph record `[95,143)`, `Text` record `[117,140)`, literal `[130,138)`, include directive `[149,189)`.
- Inner fragment: paragraph record `[65,113)`, `Text` record `[87,110)`, literal `[100,108)`.

The expanded body has seven blocks: the page heading, then `Outer.`, `Inner.`, `Inner.`, `Outer.`, `Inner.`, `Inner.`. Each repeated paragraph keeps its own JSON pointer and its own chain:

- block 1 uses the outer paragraph with outer include #1;
- block 2 uses the inner paragraph with `[outer include #1, outer's own include]`;
- block 3 uses the inner paragraph with direct inner include #1;
- block 4 uses the outer paragraph with outer include #2;
- block 5 uses the inner paragraph with `[outer include #2, outer's own include]`;
- block 6 uses the inner paragraph with direct inner include #2.

The dependency graph has nodes `include_file includes/inner.bmark`, `include_file includes/outer.bmark`, and `page repeated`. Six `includes` edges are retained: outer's nested edges use the two different outer chains first (because `include_file` sorts before `page`), then the page edges sort by target id (`includes/inner.bmark` before `includes/outer.bmark`) and directive offset. `check.py` verifies these spans, chains, body order, canonical bytes, schema and relations.

```sh
/tmp/bloodmark-checks/bin/python3 ir-contract/repeated-includes/check.py
```
