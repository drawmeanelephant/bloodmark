#!/usr/bin/env python3
"""Validate recovery startup fixtures and their independent semantic expectations."""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent
CASES = ROOT / "recovery"
sys.path.insert(0, str(ROOT.parent / "ir-contract"))
from check_semantics import canonical_bytes

FORMAT = "bloodmark-recovery-scenarios/1"
EXPECTED_IDS = tuple(f"startup-{number:02d}-{name}" for number, name in enumerate((
    "none", "stage", "output", "output-stage", "backup", "backup-stage", "output-backup", "all",
)))
EVENTS = {"operation-attempt", "operation-complete", "recovery-complete", "build-started", "barrier-reached"}
HEX = re.compile(r"(?:[0-9a-f]{2})*\Z")


class FixtureError(ValueError):
    pass


def unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise FixtureError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def load_canonical(path: Path) -> object:
    raw = path.read_bytes()
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
        encoded = canonical_bytes(value)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise FixtureError(f"invalid canonical JSON in {path}: {exc}") from exc
    if raw != encoded:
        raise FixtureError(f"noncanonical JSON bytes: {path}")
    return value


def require(condition: bool, message: str) -> None:
    if not condition:
        raise FixtureError(message)


def exact_fields(value: dict, required: set[str], optional: set[str], where: str) -> None:
    keys = set(value)
    require(required <= keys, f"{where}: missing fields {sorted(required - keys)}")
    require(keys <= required | optional, f"{where}: unexpected fields {sorted(keys - required - optional)}")


def valid_hex(value: object, where: str) -> None:
    require(isinstance(value, str) and HEX.fullmatch(value) is not None, f"{where}: invalid lowercase hex")


def validate_node(node: object, where: str, top: bool = True) -> None:
    if node is None:
        require(top, f"{where}: null is only valid for a top-level path")
        return
    require(isinstance(node, dict), f"{where}: expected a typed node")
    kind = node.get("type")
    require(kind in {"directory", "file", "symlink", "other"}, f"{where}: invalid node type")
    if top:
        require("path" not in node, f"{where}: top-level node has a path")
    else:
        require(isinstance(node.get("path"), str), f"{where}: descendant requires a path")
    if kind == "directory":
        required = {"type", "entries"} if top else {"type"}
        optional = {"path"} | ({"entries"} if top else set())
    elif kind == "file":
        required, optional = {"type", "bytes_hex"}, {"path"}
    elif kind == "symlink":
        required, optional = {"type", "target_hex"}, {"path"}
    else:
        required, optional = {"type", "kind"}, {"path", "device_major", "device_minor"}
    exact_fields(node, required, optional, where)
    if "path" in node:
        path = node["path"]
        require(path and not path.startswith("/") and "\x00" not in path, f"{where}: unsafe path")
        require(all(part not in ("", ".", "..") for part in path.split("/")), f"{where}: noncanonical path")
    if kind == "file":
        valid_hex(node["bytes_hex"], f"{where}.bytes_hex")
    elif kind == "symlink":
        valid_hex(node["target_hex"], f"{where}.target_hex")
    elif kind == "other":
        require(isinstance(node["kind"], str) and bool(node["kind"]), f"{where}: empty other kind")
        major = "device_major" in node
        minor = "device_minor" in node
        require(major == minor, f"{where}: device major and minor must appear together")
        for key in ("device_major", "device_minor"):
            if key in node:
                value = node[key]
                require(type(value) is int and value >= 0, f"{where}: invalid {key}")
    if "entries" not in node:
        return
    require(top and kind == "directory", f"{where}: entries are only valid on a top-level directory")
    entries = node["entries"]
    require(isinstance(entries, list), f"{where}: entries must be an array")
    previous = None
    children = {}
    for index, child in enumerate(entries):
        child_where = f"{where}.entries[{index}]"
        validate_node(child, child_where, top=False)
        path = child["path"]
        encoded = path.encode("utf-8")
        require(previous is None or previous < encoded, f"{where}: entries are duplicate or unsorted")
        previous = encoded
        children[path] = child["type"]
    for path in children:
        parts = path.split("/")
        for end in range(1, len(parts)):
            parent = "/".join(parts[:end])
            require(children.get(parent) == "directory", f"{where}: missing or non-directory parent {parent}")


def validate_trees(value: object, where: str) -> None:
    require(isinstance(value, dict), f"{where}: expected trees")
    exact_fields(value, {"O", "S", "B"}, set(), where)
    for key in ("O", "S", "B"):
        validate_node(value[key], f"{where}.{key}")


def validate_trace(value: object, where: str) -> None:
    require(isinstance(value, list), f"{where}: trace must be an array")
    for index, item in enumerate(value):
        item_where = f"{where}[{index}]"
        require(isinstance(item, dict), f"{item_where}: expected an object")
        exact_fields(item, {"event", "operation", "sequence"}, set(), item_where)
        require(item["sequence"] == index and type(item["sequence"]) is int, f"{item_where}: nonconsecutive sequence")
        require(item["event"] in EVENTS, f"{item_where}: invalid event")
        operation = item["operation"]
        if item["event"] in ("recovery-complete", "build-started"):
            require(operation is None, f"{item_where}: operation must be null")
        else:
            require(isinstance(operation, str) and bool(operation), f"{item_where}: operation must be nonempty")


def empty_directory() -> dict:
    return {"type": "directory", "entries": []}


def expected_startup(initial: dict) -> dict:
    O = copy.deepcopy(initial["O"])
    S = copy.deepcopy(initial["S"])
    B = copy.deepcopy(initial["B"])
    trace = []

    def operation(name: str) -> None:
        trace.append({"event": "operation-attempt", "operation": name, "sequence": len(trace)})
        trace.append({"event": "operation-complete", "operation": name, "sequence": len(trace)})

    operation("lock-acquire")
    operation("path-preflight")
    outcome = "success"
    exit_code = 0
    stderr = b""
    if B is None:
        if S is not None:
            operation("stage-cleanup")
            S = None
    elif O is None:
        operation("restore-backup")
        O, B = B, None
        if S is not None:
            operation("stage-cleanup")
            S = None
    elif S is None:
        operation("backup-cleanup")
        B = None
    else:
        trace.append({"event": "operation-attempt", "operation": "unexpected-state", "sequence": len(trace)})
        outcome = "recovery-error"
        exit_code = 2
        stderr = b'{"kind":"recovery-error","operation":"unexpected-state","message":"recovery operation failed: unexpected-state"}\n'
    if outcome == "success":
        trace.append({"event": "recovery-complete", "operation": None, "sequence": len(trace)})
    return {
        "artifacts": empty_directory(),
        "content": empty_directory(),
        "logical_outcome": outcome,
        "raw_exit_code": exit_code,
        "stderr_hex": stderr.hex(),
        "stdout_hex": "",
        "trace": trace,
        "trees": {"O": O, "S": S, "B": B},
    }


def validate_expectation(value: object, where: str) -> None:
    require(isinstance(value, dict), f"{where}: expected an expectation")
    exact_fields(value, {"artifacts", "content", "logical_outcome", "raw_exit_code", "stderr_hex", "stdout_hex", "trace", "trees"}, set(), where)
    validate_node(value["artifacts"], f"{where}.artifacts")
    validate_node(value["content"], f"{where}.content")
    validate_trees(value["trees"], f"{where}.trees")
    validate_trace(value["trace"], f"{where}.trace")
    valid_hex(value["stderr_hex"], f"{where}.stderr_hex")
    valid_hex(value["stdout_hex"], f"{where}.stdout_hex")
    require(value["logical_outcome"] in {"success", "content-failure", "host-error", "recovery-error", "lock-contention", "interrupted"}, f"{where}: invalid outcome")
    code = value["raw_exit_code"]
    require(code is None or (type(code) is int and code >= 0), f"{where}: invalid raw exit code")


def validate_scenario(scenario: object) -> None:
    require(isinstance(scenario, dict), "scenario must be an object")
    scenario_id = scenario.get("id")
    require(isinstance(scenario_id, str), "scenario ID must be a string")
    where = f"scenario {scenario_id}"
    exact_fields(scenario, {"id", "initial", "steps"}, {"backup_provenance"}, where)
    validate_trees(scenario["initial"], f"{where}.initial")
    initial = scenario["initial"]
    for key in ("O", "S", "B"):
        node = initial[key]
        require(node is None or node.get("type") == "directory", f"{where}: startup pack permits only real directories")
    if initial["B"] is None:
        require("backup_provenance" not in scenario, f"{where}: backup provenance without B")
    else:
        require(scenario.get("backup_provenance") == "complete-protocol-backup", f"{where}: missing complete-backup provenance")
    steps = scenario["steps"]
    require(isinstance(steps, list) and len(steps) == 1, f"{where}: startup pack requires one step")
    step = steps[0]
    require(isinstance(step, dict), f"{where}: invalid step")
    exact_fields(step, {"type", "invocation"}, set(), f"{where}.step")
    require(step["type"] == "invocation", f"{where}: startup pack permits only invocation steps")
    invocation = step["invocation"]
    require(isinstance(invocation, dict), f"{where}: invalid invocation")
    exact_fields(invocation, {"adapter_args", "expected", "fault_point", "id", "mode"}, set(), f"{where}.invocation")
    require(invocation["adapter_args"] == [], f"{where}: startup pack has no adapter arguments")
    require(invocation["fault_point"] == "none", f"{where}: startup pack has no fault injection")
    require(invocation["id"] == "recover" and invocation["mode"] == "recover", f"{where}: expected recovery-only invocation")
    validate_expectation(invocation["expected"], f"{where}.expected")
    require(invocation["expected"] == expected_startup(initial), f"{where}: expectation differs from the startup table")


def validate_manifest(value: object) -> None:
    require(isinstance(value, dict), "scenario manifest must be an object")
    exact_fields(value, {"format", "scenarios"}, set(), "manifest")
    require(value["format"] == FORMAT, "invalid scenario format")
    scenarios = value["scenarios"]
    require(isinstance(scenarios, list), "scenarios must be an array")
    ids = [item.get("id") if isinstance(item, dict) else None for item in scenarios]
    require(ids == list(EXPECTED_IDS), f"scenario IDs differ from the reviewed startup pack: {ids}")
    for scenario in scenarios:
        validate_scenario(scenario)


def validate_with_schema(schema: dict, value: object) -> None:
    errors = sorted(Draft202012Validator(schema).iter_errors(value), key=lambda error: list(error.absolute_path))
    require(not errors, f"schema validation failed: {errors[0].message}" if errors else "")


def verify_fixture_manifest(root: Path = ROOT) -> None:
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    records = {item["path"]: item for item in manifest["files"] if item["path"].startswith("recovery/")}
    actual = set()
    recovery = root / "recovery"
    for path in recovery.rglob("*"):
        mode = path.lstat().st_mode
        relative = path.relative_to(root).as_posix()
        if stat.S_ISLNK(mode) or not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
            raise FixtureError(f"unsafe recovery fixture entry: {relative}")
        if stat.S_ISREG(mode):
            actual.add(relative)
    require(set(records) == actual, "recovery manifest file inventory differs")
    for relative in sorted(actual):
        data = (root / relative).read_bytes()
        record = records[relative]
        require(len(data) == record["size"] and hashlib.sha256(data).hexdigest() == record["sha256"], f"recovery manifest mismatch: {relative}")


def expect_mutation(base: dict, mutation, message: str) -> None:
    changed = copy.deepcopy(base)
    mutation(changed)
    try:
        validate_manifest(changed)
    except FixtureError as exc:
        require(message in str(exc), f"wrong mutation error for {message}: {exc}")
    else:
        raise FixtureError(f"mutation passed: {message}")


def self_test(schema: dict, base: dict) -> None:
    validate_manifest(base)
    expect_mutation(base, lambda value: value["scenarios"][2]["steps"][0]["invocation"]["expected"]["trees"]["O"]["entries"][-1].update(bytes_hex="00"), "expectation differs")
    expect_mutation(base, lambda value: value["scenarios"][0]["steps"][0]["invocation"]["expected"]["trace"][0].update(sequence=1), "nonconsecutive sequence")
    expect_mutation(base, lambda value: value["scenarios"][0]["steps"][0]["invocation"]["expected"].update(logical_outcome="host-error"), "expectation differs")
    expect_mutation(base, lambda value: value["scenarios"][0]["steps"][0]["invocation"]["expected"]["trace"].append({"event": "build-started", "operation": None, "sequence": 5}), "expectation differs")
    expect_mutation(base, lambda value: value["scenarios"][1].update(id=value["scenarios"][0]["id"]), "scenario IDs differ")
    expect_mutation(base, lambda value: value["scenarios"][4].pop("backup_provenance"), "missing complete-backup provenance")
    expect_mutation(base, lambda value: value["scenarios"][0].update(backup_provenance="complete-protocol-backup"), "backup provenance without B")
    expect_mutation(base, lambda value: value["scenarios"][2]["initial"].update(O={"type": "symlink", "target_hex":"00"}), "startup pack permits only real directories")
    expect_mutation(base, lambda value: value["scenarios"][2]["initial"]["O"]["entries"][0].update(entries=[]), "unexpected fields")
    changed = copy.deepcopy(base)
    changed["extra"] = True
    try:
        validate_with_schema(schema, changed)
    except FixtureError as exc:
        require("schema validation failed" in str(exc), "schema mutation was not rejected")
    else:
        raise FixtureError("schema mutation passed")
    with tempfile.TemporaryDirectory() as temp:
        base_path = Path(temp)
        noncanonical = base_path / "noncanonical.json"
        noncanonical.write_text("{ \"format\": \"bloodmark-recovery-scenarios/1\", \"scenarios\": [] }\n", encoding="utf-8")
        try:
            load_canonical(noncanonical)
        except FixtureError as exc:
            require("noncanonical JSON bytes" in str(exc), "noncanonical encoding was not rejected")
        else:
            raise FixtureError("noncanonical encoding passed")
        fixture_root = base_path / "acceptance"
        shutil.copytree(CASES, fixture_root / "recovery")
        shutil.copyfile(ROOT / "manifest.json", fixture_root / "manifest.json")
        target = fixture_root / "recovery" / "scenarios.json"
        target.write_bytes(target.read_bytes() + b" ")
        try:
            verify_fixture_manifest(fixture_root)
        except FixtureError as exc:
            require("manifest mismatch" in str(exc), "manifest mutation was not rejected")
        else:
            raise FixtureError("manifest mutation passed")


def load_fixtures(root: Path = ROOT) -> tuple[dict, dict]:
    cases = root / "recovery"
    schema = load_canonical(cases / "schema.json")
    require(isinstance(schema, dict), "schema must be an object")
    Draft202012Validator.check_schema(schema)
    scenarios = load_canonical(cases / "scenarios.json")
    validate_with_schema(schema, scenarios)
    validate_manifest(scenarios)
    verify_fixture_manifest(root)
    return schema, scenarios


def main() -> int:
    schema, scenarios = load_fixtures()
    self_test(schema, scenarios)
    print("8 recovery startup fixtures and mutation checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
