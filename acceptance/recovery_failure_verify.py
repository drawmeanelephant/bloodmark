#!/usr/bin/env python3
"""Validate pre-commit failure fixtures and independent semantic expectations."""
from __future__ import annotations

import copy
import json
import shutil
import tempfile
from pathlib import Path

from jsonschema import Draft202012Validator

import recovery_verify as common

ROOT = Path(__file__).resolve().parent
CASES = ROOT / "recovery"
EXPECTED_IDS = (
    "build-02-validation-failure",
    "build-03-render-failure",
    "build-04-stage-write-failure",
    "build-05-first-partial-stage",
)
FAULTS = {
    "build-02-validation-failure": "validation",
    "build-03-render-failure": "render",
    "build-04-stage-write-failure": "stage-write",
    "build-05-first-partial-stage": "stage-write-cleanup",
}
ADAPTER_ARGS = ["--fixture-stage", "O1"]
VALID_SOURCE = b"""const DOCUMENT: Document = Document {
  id: "hello",
  title: "Hello",
  needs: [],
  body: [
    Heading { level: 1, id: "hello", text: "Hello" },
    Paragraph { content: [Text { text: "Welcome." }] },
    Pony {},
  ],
}
"""
INVALID_SOURCE = VALID_SOURCE.replace(b'text: "Hello"', b'text: "Other"', 1)
VALIDATION_STDERR = b'[{"code":"EHEADING","path":"pages/hello.bmark","start":137,"end":144,"message":"first heading text must equal the document title"}]\n'
O0 = {
    "type": "directory",
    "entries": [
        {"path": "empty-old", "type": "directory"},
        {"path": "nested", "type": "directory"},
        {"bytes_hex": "00ff0a", "path": "nested/old.bin", "type": "file"},
        {"bytes_hex": "6f6c64206f75747075740a", "path": "old.txt", "type": "file"},
    ],
}
PARTIAL_STAGE = {
    "type": "directory",
    "entries": [
        {"path": "nested", "type": "directory"},
        {"bytes_hex": "fe00", "path": "nested/new.bin", "type": "file"},
        {"bytes_hex": "6e6577206f7574", "path": "new.txt", "type": "file"},
    ],
}


def expected_adapter_args(scenario_id: str) -> list[str]:
    args = list(ADAPTER_ARGS)
    if scenario_id == "build-05-first-partial-stage":
        args.extend(["--fixture-partial-stage", "s"])
    return args


def content_tree(source: bytes) -> dict:
    return {
        "type": "directory",
        "entries": [
            {"path": "pages", "type": "directory"},
            {"bytes_hex": source.hex(), "path": "pages/hello.bmark", "type": "file"},
        ],
    }


def expected_initial(scenario_id: str) -> dict:
    first = scenario_id == "build-05-first-partial-stage"
    return {
        "O": None if first else copy.deepcopy(O0),
        "S": None,
        "B": None,
    }


def expected_content(scenario_id: str) -> dict:
    source = INVALID_SOURCE if scenario_id == "build-02-validation-failure" else VALID_SOURCE
    return content_tree(source)


def host_record(operation: str) -> bytes:
    record = {
        "kind": "host-error",
        "operation": operation,
        "message": f"host operation failed: {operation}",
    }
    return (json.dumps(record, separators=(",", ":")) + "\n").encode("utf-8")


def expected_failure(scenario_id: str) -> dict:
    initial = expected_initial(scenario_id)
    fault = FAULTS[scenario_id]
    trace = []

    def event(name: str, operation: str | None) -> None:
        trace.append({"event": name, "operation": operation, "sequence": len(trace)})

    def operation(name: str) -> None:
        event("operation-attempt", name)
        event("operation-complete", name)

    operation("lock-acquire")
    operation("path-preflight")
    if initial["S"] is not None:
        operation("stage-cleanup")
    event("recovery-complete", None)
    event("build-started", None)
    final_stage = None
    if fault == "validation":
        operation("stage-cleanup")
        outcome = "content-failure"
        exit_code = 1
        stderr = VALIDATION_STDERR
    elif fault == "render":
        event("operation-attempt", "render")
        operation("stage-cleanup")
        outcome = "host-error"
        exit_code = 2
        stderr = host_record("render")
    else:
        operation("render")
        event("operation-attempt", "stage-write")
        if fault == "stage-write-cleanup":
            event("operation-attempt", "stage-cleanup")
            final_stage = copy.deepcopy(PARTIAL_STAGE)
            stderr = host_record("stage-cleanup")
        else:
            operation("stage-cleanup")
            stderr = host_record("stage-write")
        outcome = "host-error"
        exit_code = 2
    return {
        "artifacts": common.empty_directory(),
        "content": expected_content(scenario_id),
        "logical_outcome": outcome,
        "raw_exit_code": exit_code,
        "stderr_hex": stderr.hex(),
        "stdout_hex": "",
        "trace": trace,
        "trees": {"O": copy.deepcopy(initial["O"]), "S": final_stage, "B": None},
    }


def validate_scenario(scenario: object) -> None:
    common.require(isinstance(scenario, dict), "scenario must be an object")
    scenario_id = scenario.get("id")
    common.require(isinstance(scenario_id, str), "scenario ID must be a string")
    where = f"scenario {scenario_id}"
    common.exact_fields(
        scenario,
        {"id", "initial", "initial_artifacts", "initial_content", "steps"},
        set(),
        where,
    )
    common.validate_trees(scenario["initial"], f"{where}.initial")
    common.validate_node(scenario["initial_artifacts"], f"{where}.initial_artifacts")
    common.validate_node(scenario["initial_content"], f"{where}.initial_content")
    common.require(scenario["initial"] == expected_initial(scenario_id), f"{where}: initial state differs from the failure pack")
    common.require(scenario["initial_content"] == expected_content(scenario_id), f"{where}: initial content differs from the reviewed source")
    common.require(scenario["initial_artifacts"] == common.empty_directory(), f"{where}: initial artifacts must be empty")
    steps = scenario["steps"]
    common.require(isinstance(steps, list) and len(steps) == 1, f"{where}: failure pack requires one step")
    step = steps[0]
    common.require(isinstance(step, dict), f"{where}: invalid step")
    common.exact_fields(step, {"type", "invocation"}, set(), f"{where}.step")
    common.require(step["type"] == "invocation", f"{where}: failure pack permits only invocation steps")
    invocation = step["invocation"]
    common.require(isinstance(invocation, dict), f"{where}: invalid invocation")
    common.exact_fields(invocation, {"adapter_args", "expected", "fault_point", "id", "mode"}, set(), f"{where}.invocation")
    common.require(invocation["adapter_args"] == expected_adapter_args(scenario_id), f"{where}: failure adapter arguments differ")
    common.require(invocation["fault_point"] == FAULTS[scenario_id], f"{where}: fault point differs")
    common.require(invocation["id"] == "build" and invocation["mode"] == "build", f"{where}: expected failure build invocation")
    common.validate_expectation(invocation["expected"], f"{where}.expected")
    common.require(invocation["expected"] == expected_failure(scenario_id), f"{where}: expectation differs from the pre-commit failure contract")


def validate_manifest(value: object) -> None:
    common.require(isinstance(value, dict), "scenario manifest must be an object")
    common.exact_fields(value, {"format", "scenarios"}, set(), "manifest")
    common.require(value["format"] == common.FORMAT, "invalid scenario format")
    scenarios = value["scenarios"]
    common.require(isinstance(scenarios, list), "scenarios must be an array")
    ids = [item.get("id") if isinstance(item, dict) else None for item in scenarios]
    common.require(ids == list(EXPECTED_IDS), f"scenario IDs differ from the reviewed failure pack: {ids}")
    for scenario in scenarios:
        validate_scenario(scenario)


def expect_mutation(base: dict, mutation, message: str) -> None:
    changed = copy.deepcopy(base)
    mutation(changed)
    try:
        validate_manifest(changed)
    except common.FixtureError as exc:
        common.require(message in str(exc), f"wrong mutation error for {message}: {exc}")
    else:
        raise common.FixtureError(f"mutation passed: {message}")


def self_test(schema: dict, base: dict) -> None:
    common.require(len(VALID_SOURCE) == 224 and len(INVALID_SOURCE) == 224, "reviewed source sentinel length changed")
    common.require(VALID_SOURCE != INVALID_SOURCE, "validation source mutation did not change the source")
    validate_manifest(base)
    expect_mutation(base, lambda value: value["scenarios"][0]["steps"][0]["invocation"]["expected"]["trees"]["O"]["entries"][-1].update(bytes_hex="00"), "expectation differs")
    expect_mutation(base, lambda value: value["scenarios"][0]["steps"][0]["invocation"]["expected"].update(logical_outcome="host-error"), "expectation differs")
    expect_mutation(base, lambda value: value["scenarios"][0]["steps"][0]["invocation"]["expected"].update(stderr_hex=""), "expectation differs")
    expect_mutation(base, lambda value: value["scenarios"][1]["steps"][0]["invocation"]["expected"]["trace"][6].update(event="operation-complete"), "expectation differs")
    expect_mutation(base, lambda value: value["scenarios"][2]["steps"][0]["invocation"]["expected"]["trace"][8].update(event="operation-complete"), "expectation differs")
    expect_mutation(base, lambda value: value["scenarios"][3]["steps"][0]["invocation"]["expected"]["trace"][9].update(event="operation-complete"), "expectation differs")
    expect_mutation(base, lambda value: value["scenarios"][3]["initial"].update(O=copy.deepcopy(O0)), "initial state differs")
    expect_mutation(base, lambda value: value["scenarios"][0]["initial_content"]["entries"][-1].update(bytes_hex="00"), "initial content differs")
    expect_mutation(base, lambda value: value["scenarios"][0].update(initial_artifacts={"type": "directory", "entries": [{"path": "mutant", "type": "directory"}]}), "initial artifacts must be empty")
    expect_mutation(base, lambda value: value["scenarios"][0].pop("initial_content"), "missing fields")
    expect_mutation(base, lambda value: value["scenarios"][2]["steps"][0]["invocation"].update(fault_point="none"), "fault point differs")
    expect_mutation(base, lambda value: value["scenarios"][0]["steps"][0]["invocation"].update(adapter_args=[]), "adapter arguments differ")
    expect_mutation(base, lambda value: value["scenarios"][3]["steps"][0]["invocation"].update(adapter_args=list(ADAPTER_ARGS)), "adapter arguments differ")
    expect_mutation(base, lambda value: value["scenarios"][0]["steps"][0]["invocation"]["expected"].update(content=common.empty_directory()), "expectation differs")
    expect_mutation(base, lambda value: value["scenarios"][3]["steps"][0]["invocation"]["expected"]["trees"].update(S=None), "expectation differs")
    expect_mutation(base, lambda value: value["scenarios"][3]["steps"][0]["invocation"]["expected"]["trees"]["S"]["entries"][1].update(bytes_hex="00"), "expectation differs")
    expect_mutation(base, lambda value: value["scenarios"][1].update(id=value["scenarios"][0]["id"]), "scenario IDs differ")
    changed = copy.deepcopy(base)
    changed["extra"] = True
    try:
        common.validate_with_schema(schema, changed)
    except common.FixtureError as exc:
        common.require("schema validation failed" in str(exc), "schema mutation was not rejected")
    else:
        raise common.FixtureError("schema mutation passed")
    with tempfile.TemporaryDirectory() as temp:
        base_path = Path(temp)
        noncanonical = base_path / "noncanonical.json"
        noncanonical.write_text('{ "format": "bloodmark-recovery-scenarios/1", "scenarios": [] }\n', encoding="utf-8")
        try:
            common.load_canonical(noncanonical)
        except common.FixtureError as exc:
            common.require("noncanonical JSON bytes" in str(exc), "noncanonical encoding was not rejected")
        else:
            raise common.FixtureError("noncanonical encoding passed")
        fixture_root = base_path / "acceptance"
        shutil.copytree(CASES, fixture_root / "recovery")
        shutil.copyfile(ROOT / "manifest.json", fixture_root / "manifest.json")
        target = fixture_root / "recovery" / "failure-scenarios.json"
        target.write_bytes(target.read_bytes() + b" ")
        try:
            common.verify_fixture_manifest(fixture_root)
        except common.FixtureError as exc:
            common.require("manifest mismatch" in str(exc), "manifest mutation was not rejected")
        else:
            raise common.FixtureError("manifest mutation passed")


def load_fixtures(root: Path = ROOT) -> tuple[dict, dict]:
    cases = root / "recovery"
    schema = common.load_canonical(cases / "schema.json")
    common.require(isinstance(schema, dict), "schema must be an object")
    Draft202012Validator.check_schema(schema)
    scenarios = common.load_canonical(cases / "failure-scenarios.json")
    common.validate_with_schema(schema, scenarios)
    validate_manifest(scenarios)
    common.verify_fixture_manifest(root)
    return schema, scenarios


def main() -> int:
    schema, scenarios = load_fixtures()
    self_test(schema, scenarios)
    print("4 pre-commit failure fixtures and mutation checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
