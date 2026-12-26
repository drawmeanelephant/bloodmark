#!/usr/bin/env python3
"""Validate the proposed schema and its structural examples."""
import json
from pathlib import Path
from jsonschema import Draft202012Validator

root = Path(__file__).resolve().parent

def load(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate key: {key}")
            result[key] = value
        return result
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))

schema = load(root / "schema.json")
Draft202012Validator.check_schema(schema)
validator = Draft202012Validator(schema)
failures = []
for category, expected in (("valid", True), ("invalid", False)):
    paths = sorted((root / "examples" / category).glob("*.json"))
    if not paths:
        failures.append(f"no {category} examples")
    for path in paths:
        actual = validator.is_valid(load(path))
        if actual != expected:
            failures.append(f"{path.relative_to(root)}: expected {'valid' if expected else 'invalid'}")
        else:
            print(f"PASS {path.relative_to(root)}")
if failures:
    raise SystemExit("\n".join(failures))
print("Schema and structural examples passed; semantic constraints are not checked.")

# Exercise the actual hand-authored artifacts across contract boundaries.
from check_semantics import canonical_bytes, verify_bytes

case = root.parent / "acceptance" / "cases" / "01-success"
for name in ("body", "dependencies", "sources", "provenance"):
    path = case / (name + ".json")
    artifact = load(path)
    validator.validate(artifact)
    if canonical_bytes(artifact) != path.read_bytes():
        raise SystemExit(f"Noncanonical artifact: {path}")
verify_bytes((case / "body.json").read_bytes(), (case / "provenance.json").read_bytes())
source = (case / "source.bmark").read_bytes()
for entry in load(case / "provenance.json")["entries"]:
    for origin in entry["origins"]:
        span = origin["span"]
        if origin["include_chain"] or span["path"] != "pages/hello.bmark" or span["end"] > len(source):
            raise SystemExit(f"Invalid starter fixture origin: {origin}")
failure = case.parent / "02-heading-title-mismatch"
diagnostic, = load(failure / "diagnostics.json")
start, end = diagnostic["start"], diagnostic["end"]
if source[start:end] != b'"Hello"' or (failure / "source.bmark").read_bytes() != source[:start] + b'"Other"' + source[end:]:
    raise SystemExit("Negative fixture must change only the diagnosed heading literal")
print("PASS canonical acceptance artifacts, provenance coverage and heading diagnostic span")

from check_relations import validate_graph, validate_endnotes

for directory in (root / "examples" / "valid", case):
    validate_graph(load(directory / "dependencies.json"), load(directory / "sources.json"))
    validate_endnotes(load(directory / "body.json"))
print("PASS graph relationships, registry and endnote order")

pony = root / "pony"
body = load(pony / "body.json")
validator.validate(body)
validate_endnotes(body)
html = (pony / "body.html").read_bytes()
if (canonical_bytes(body) != (pony / "body.json").read_bytes()
        or [block["kind"] for block in body["blocks"]] != ["heading", "pony", "paragraph"]
        or not html.index(b"<p>After") < html.index(b"<section") < html.index(b"<footer")
        or html.count(b"<footer") != 1):
    raise SystemExit("Pony source and rendered order fixture mismatch")
print("PASS Pony IR and endnote tail ordering fixture")

components = root.parent / "render-contract" / "goldens" / "components.json"
validator.validate(load(components))
if canonical_bytes(load(components)) != components.read_bytes():
    raise SystemExit("Noncanonical component fixture")
print("PASS component input schema and bytes")
