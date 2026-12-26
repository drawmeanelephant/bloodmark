# Candidate IR schema checks

These are proposed structural examples, not complete publication fixtures. The provenance example illustrates the shape of an entry only; it deliberately does not claim the full coverage required by the contract. The recipe example exercises a shape whose adapter mapping remains provisional. A valid example means valid against JSON Schema, not necessarily a publishable page.

Run with Python 3 in a fresh virtual environment:

```sh
python3 -m venv /tmp/bloodmark-ir-venv
/tmp/bloodmark-ir-venv/bin/python -m pip install -r ir-contract/requirements.txt
/tmp/bloodmark-ir-venv/bin/python ir-contract/validate.py
```

The runner checks the schema against the 2020-12 meta-schema using Python jsonschema, then requires every `examples/valid/*.json` to pass and every `examples/invalid/*.json` to fail. It rejects duplicate JSON object keys and non-JSON numeric constants. The pinned dependency versions make the validator installation repeatable; they do not freeze package hashes. The examples are intentionally readable JSON, not canonical serialization examples.

The schema cannot establish pointer resolution or coverage, span ordering, graph endpoint and relation integrity, sortedness, endnote consistency, normalized text, valid URLs, component accessibility, or canonical bytes. For example, an endnote reference to a nonexistent positive number passes this structural schema but must fail semantic validation. Semantic diagnostic codes and locations require separately reviewed source-to-artifact fixtures; this runner is not that validator.

## Cross-artifact checks

The same command validates the starter publication artifacts, graph relationships, source registry, endnote ordering and [Pony placement](pony/body.html). The [roundtrip fixture](roundtrip/README.md) tests merged origins across a fragment boundary. Run `python3 ir-contract/roundtrip/check.py` for its byte anchors and `python3 -m unittest discover -s ir-contract` for the mutation tests. These checks exercise selected invariants. A compiler still has to produce the expected artifacts independently.
