# IR schema and canonical fixture checks

Install the pinned validator dependencies and run the checks with the same interpreter used for `verify.py`:

```sh
python3 -m venv /tmp/bloodmark-checks
/tmp/bloodmark-checks/bin/python -m pip install -r ir-contract/requirements.txt
/tmp/bloodmark-checks/bin/python3 ir-contract/validate.py
/tmp/bloodmark-checks/bin/python3 ir-contract/check_fixtures.py
/tmp/bloodmark-checks/bin/python3 ir-contract/roundtrip/check.py
/tmp/bloodmark-checks/bin/python3 -m unittest discover -s ir-contract
```

The root `verify.py` runs `("ir-contract/check_fixtures.py",)`; `python3 -m unittest discover -s ir-contract` discovers the fixture mutation tests in `test_fixtures.py`.

## Structural schema and examples

`validate.py` checks `schema.json` against the 2020-12 meta-schema with Python jsonschema, requires every `examples/valid/*.json` to pass and every `examples/invalid/*.json` to fail, and rejects duplicate object keys and non-JSON numeric constants. It also validates the starter acceptance artifacts, relation checks, Pony ordering and the component input fixture. The files under `examples/` are readable structural examples, not canonical byte fixtures; the provenance example illustrates an entry shape only.

The schema cannot establish pointer resolution or coverage, span ordering, graph endpoint and relation integrity, sortedness, endnote consistency, merged text, valid URLs, component accessibility, or canonical bytes. `fixture_checks.py` and the per-fixture checkers enforce those cross-record rules for the canonical fixtures. Publication URL/path validation, full CommonMark/GFM serialization, exact diagnostic message goldens and host implementation conformance remain separate requirements.

## Canonical fixture set

Every fixture below contains hand-authored source inputs and expected canonical artifacts derived from [IR-CONTRACT.md](../IR-CONTRACT.md). The expected bytes have passed independent contract review and are the frozen contract baseline at revision `bloodmark-m0-freeze-1`, not compiler output. Each fixture has a `check.py` that validates schema, canonical serialization, complete provenance pointer coverage, source-anchor spans, relations, endnote order and its specific anchors.

| Fixture | Coverage |
|---|---|
| [roundtrip](roundtrip/README.md) | CRLF page, included LF fragment, merged Text origins across an include and decoded escape mapping. |
| [repeated-includes](repeated-includes/README.md) | Repeated and nested include expansion, distinct provenance include chains and repeated graph include edges. |
| [escapes](escapes/README.md) | Escaped quote, backslash, tab, CR, LF and `\u{24}`, multibyte source mapping, merged origins and empty Text omission. |
| [edges](edges/README.md) | Multiple pages, include and asset owners, all four node kinds, `cites`/`includes`/`links`/`uses_asset` edges and full sort-tuple order. |
| [citations](citations/README.md) | Sorted non-empty source registry with an unreferenced source, mixed citation and footnote endnotes, occurrences/backlinks and exact `body.html` bytes. |
| [pony](pony/body.html) | Authored Pony position in body IR and footer emitted once after endnotes. |

Run `check_fixtures.py` for the canonical fixtures added for Milestone 1, or run each `check.py` directly. `test_fixtures.py` mutates the fixtures and checks rejection for missing and extra provenance pointers, wrong root and `/format` spans, noncanonical bytes and reordered keys, unsorted edges, missing graph endpoints, wrong citation children, wrong endnote occurrence/counts, changed include chains and omitted empty-text/merged-origin rules.

## Milestone 1 gates

- `ir-schema-golden`: `validate.py` plus the schema validation in every fixture checker.
- `ir-span-roundtrip`: `roundtrip/check.py`, `check_fixtures.py` and each fixture `check.py`.
- `ir-stable-bytes`: canonical-byte assertions in the same checkers and the mutation suite `python3 -m unittest discover -s ir-contract`.
