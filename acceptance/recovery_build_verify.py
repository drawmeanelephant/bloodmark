#!/usr/bin/env python3
"""Validate clean-publication fixtures and their independent semantic expectations."""
from __future__ import annotations

import copy
import shutil
import tempfile
from pathlib import Path

from jsonschema import Draft202012Validator

import recovery_verify as common

ROOT = Path(__file__).resolve().parent
CASES = ROOT / "recovery"
EXPECTED_IDS = ("build-00-first-publication", "build-01-replacement")
ADAPTER_ARGS = ["--fixture-stage", "O1"]

O0 = {
    "type": "directory",
    "entries": [
        {"path": "empty-old", "type": "directory"},
        {"path": "nested", "type": "directory"},
        {"bytes_hex": "00ff0a", "path": "nested/old.bin", "type": "file"},
        {"bytes_hex": "6f6c64206f75747075740a", "path": "old.txt", "type": "file"},
    ],
}
O1 = {
    "type": "directory",
    "entries": [
        {"path": "empty-new", "type": "directory"},
        {"path": "nested", "type": "directory"},
        {"bytes_hex": "fe00ff", "path": "nested/new.bin", "type": "file"},
        {"bytes_hex": "6e6577206f75747075740a", "path": "new.txt", "type": "file"},
    ],
}


def expected_initial(scenario_id: str) -> dict:
    return {
        "O": copy.deepcopy(O0) if scenario_id == "build-01-replacement" else None,
        "S": None,
        "B": None,
    }


def expected_build(initial: dict) -> dict:
    trace = []

    def event(name: str, operation: str | None) -> None:
        trace.append({"event": name, "operation": operation, "sequence": len(trace)})

    def operation(name: str) -> None:
        event("operation-attempt", name)
        event("operation-complete", name)

    operation("lock-acquire")
    operation("path-preflight")
    event("recovery-complete", None)
    event("build-started", None)
    operation("render")
    operation("stage-write")
    replacing = initial["O"] is not None
    if replacing:
        operation("backup-rename")
    operation("install-rename")
    if replacing:
        operation("backup-cleanup")
    return {
        "artifacts": common.empty_directory(),
        "content": common.empty_directory(),
        "logical_outcome": "success",
        "raw_exit_code": 0,
        "stderr_hex": "",
        "stdout_hex": "",
        "trace": trace,
        "trees": {"O": copy.deepcopy(O1), "S": None, "B": None},
    }


def validate_scenario(scenario: object) -> None:
    common.require(isinstance(scenario, dict), "scenario must be an object")
    scenario_id = scenario.get("id")
    common.require(isinstance(scenario_id, str), "scenario ID must be a string")
    where = f"scenario {scenario_id}"
    common.exact_fields(scenario, {"id", "initial", "steps"}, set(), where)
    common.validate_trees(scenario["initial"], f"{where}.initial")
    common.require(scenario["initial"] == expected_initial(scenario_id), f"{where}: initial state differs from the clean-build pack")
    steps = scenario["steps"]
    common.require(isinstance(steps, list) and len(steps) == 1, f"{where}: clean-build pack requires one step")
    step = steps[0]
    common.require(isinstance(step, dict), f"{where}: invalid step")
    common.exact_fields(step, {"type", "invocation"}, set(), f"{where}.step")
    common.require(step["type"] == "invocation", f"{where}: clean-build pack permits only invocation steps")
    invocation = step["invocation"]
    common.require(isinstance(invocation, dict), f"{where}: invalid invocation")
    common.exact_fields(invocation, {"adapter_args", "expected", "fault_point", "id", "mode"}, set(), f"{where}.invocation")
    common.require(invocation["adapter_args"] == ADAPTER_ARGS, f"{where}: clean-build adapter arguments differ")
    common.require(invocation["fault_point"] == "none", f"{where}: clean-build pack has no fault injection")
    common.require(invocation["id"] == "build" and invocation["mode"] == "build", f"{where}: expected clean build invocation")
    common.validate_expectation(invocation["expected"], f"{where}.expected")
    common.require(invocation["expected"] == expected_build(scenario["initial"]), f"{where}: expectation differs from the clean-build contract")


def validate_manifest(value: object) -> None:
    common.require(isinstance(value, dict), "scenario manifest must be an object")
    common.exact_fields(value, {"format", "scenarios"}, set(), "manifest")
    common.require(value["format"] == common.FORMAT, "invalid scenario format")
    scenarios = value["scenarios"]
    common.require(isinstance(scenarios, list), "scenarios must be an array")
    ids = [item.get("id") if isinstance(item, dict) else None for item in scenarios]
    common.require(ids == list(EXPECTED_IDS), f"scenario IDs differ from the reviewed clean-build pack: {ids}")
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
    validate_manifest(base)
    expect_mutation(base, lambda value: value["scenarios"][0]["steps"][0]["invocation"]["expected"]["trees"]["O"]["entries"][-1].update(bytes_hex="00"), "expectation differs")
    expect_mutation(base, lambda value: value["scenarios"][0]["steps"][0]["invocation"]["expected"].update(logical_outcome="host-error"), "expectation differs")
    expect_mutation(base, lambda value: value["scenarios"][0]["steps"][0]["invocation"].update(adapter_args=[]), "adapter arguments differ")
    expect_mutation(base, lambda value: value["scenarios"][0]["steps"][0]["invocation"].update(mode="recover"), "expected clean build invocation")
    expect_mutation(base, lambda value: value["scenarios"][1].update(initial=expected_initial("build-00-first-publication")), "initial state differs")
    expect_mutation(base, lambda value: value["scenarios"][0]["initial"].update(S=common.empty_directory()), "initial state differs")
    expect_mutation(base, lambda value: value["scenarios"][1]["steps"][0]["invocation"]["expected"]["trace"][10].update(operation="stage-write"), "expectation differs")
    expect_mutation(base, lambda value: value["scenarios"][0]["steps"][0]["invocation"]["expected"].update(content={"type": "directory", "entries": [{"path": "mutant", "type": "directory"}]}), "expectation differs")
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
        target = fixture_root / "recovery" / "build-scenarios.json"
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
    scenarios = common.load_canonical(cases / "build-scenarios.json")
    common.validate_with_schema(schema, scenarios)
    validate_manifest(scenarios)
    common.verify_fixture_manifest(root)
    return schema, scenarios


def main() -> int:
    schema, scenarios = load_fixtures()
    self_test(schema, scenarios)
    print("2 clean build fixtures and mutation checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
