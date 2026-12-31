"""Shared validation for the hand-authored canonical IR fixtures."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from check_semantics import (
    SemanticError,
    canonical_bytes,
    load_json,
    verify_bytes,
)
from check_relations import validate_endnotes, validate_graph

ROOT = Path(__file__).resolve().parent
ARTIFACTS = ("body", "provenance", "dependencies", "sources")


def _validator():
    from jsonschema import Draft202012Validator

    schema = load_json((ROOT / "schema.json").read_bytes(), "schema")
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def inputs_for(case_dir: Path) -> dict[str, bytes]:
    root = case_dir / "inputs"
    if not root.is_dir():
        raise SemanticError(f"missing fixture inputs directory: {root}")
    inputs: dict[str, bytes] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            inputs[path.relative_to(root).as_posix()] = path.read_bytes()
    return inputs


def _check_span(span: Any, inputs: dict[str, bytes], label: str) -> None:
    path = span["path"]
    if path not in inputs:
        raise SemanticError(f"{label}: unknown source path {path!r}")
    size = len(inputs[path])
    if not 0 <= span["start"] <= span["end"] <= size:
        raise SemanticError(f"{label}: span outside source file: {span}")


def _check_source_bounds(artifacts: dict[str, Any], inputs: dict[str, bytes]) -> None:
    provenance = artifacts["provenance"]
    for entry in provenance["entries"]:
        for origin in entry["origins"]:
            _check_span(origin["span"], inputs, entry["pointer"])
            for chain_span in origin["include_chain"]:
                _check_span(chain_span, inputs, entry["pointer"] + " include_chain")
    for edge in artifacts["dependencies"]["edges"]:
        _check_span(edge["at"], inputs, "edge at")
        for chain_span in edge["include_chain"]:
            _check_span(chain_span, inputs, "edge include_chain")


def validate_raw(
    case_dir: Path,
    raw: dict[str, bytes],
    page_pairs: Iterable[tuple[str, str]] = (("body", "provenance"),),
    inputs: dict[str, bytes] | None = None,
) -> dict[str, Any]:
    validator = _validator()
    artifacts: dict[str, Any] = {}
    for name, data in raw.items():
        value = load_json(data, name)
        try:
            validator.validate(value)
        except Exception as exc:  # jsonschema.ValidationError
            raise SemanticError(f"{name}: schema validation failed: {exc}") from exc
        if canonical_bytes(value) != data:
            raise SemanticError(f"{name} is not in canonical serialization")
        artifacts[name] = value
    for body_name, provenance_name in page_pairs:
        verify_bytes(raw[body_name], raw[provenance_name])
        validate_endnotes(artifacts[body_name])
    validate_graph(artifacts["dependencies"], artifacts["sources"])
    if inputs is None:
        inputs = inputs_for(case_dir)
    _check_source_bounds(artifacts, inputs)
    return artifacts


def validate_case(
    case_dir: Path,
    artifact_names: Iterable[str] = ARTIFACTS,
    page_pairs: Iterable[tuple[str, str]] = (("body", "provenance"),),
) -> tuple[dict[str, Any], dict[str, bytes]]:
    inputs = inputs_for(case_dir)
    raw = {name: (case_dir / (name + ".json")).read_bytes() for name in artifact_names}
    return validate_raw(case_dir, raw, page_pairs, inputs), inputs


def entries_map(provenance: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    return {entry["pointer"]: entry["origins"] for entry in provenance["entries"]}


def EXPECT(span: tuple[str, int, int], chain: Iterable[tuple[str, int, int]] = ()):
    """Expected origin tuple for comparison with check_origin."""
    return (tuple(span), tuple(tuple(item) for item in chain))


def check_origins(
    provenance: dict[str, Any],
    pointer: str,
    expected: list[tuple[tuple[str, int, int], tuple[tuple[str, int, int], ...]]],
) -> None:
    entries = entries_map(provenance)
    if pointer not in entries:
        raise SemanticError(f"missing provenance pointer {pointer!r}")
    actual = [
        ((o["span"]["path"], o["span"]["start"], o["span"]["end"]),
         tuple((c["path"], c["start"], c["end"]) for c in o["include_chain"]))
        for o in entries[pointer]
    ]
    if actual != expected:
        raise SemanticError(
            f"unexpected origins for {pointer!r}: expected {expected}, got {actual}"
        )


def source_span_matches(inputs: dict[str, bytes], span: tuple[str, int, int], text: bytes) -> None:
    path, start, end = span
    if inputs[path][start:end] != text:
        raise SemanticError(
            f"source anchor mismatch at {path}[{start}:{end}]: "
            f"expected {text!r}, got {inputs[path][start:end]!r}"
        )


def assert_span_present(inputs: dict[str, bytes], span: tuple[str, int, int]) -> None:
    path, start, end = span
    if path not in inputs or not 0 <= start <= end <= len(inputs[path]):
        raise SemanticError(f"span outside inputs: {span}")
