#!/usr/bin/env python3
"""Verify the fixture manifest and compare complete acceptance output trees."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import tempfile
from pathlib import Path

import recovery_scenarios
import recovery_tree
import recovery_verify

ROOT = Path(__file__).resolve().parent
CASE_FILES = {
    "01-success": ("status.json", "body.json", "dependencies.json", "sources.json", "provenance.json", "html.html"),
    "02-heading-title-mismatch": ("status.json", "diagnostics.json", "prior-tree/sentinel.txt"),
}


def inventory(root: Path) -> set[str]:
    return {p.relative_to(root).as_posix() for p in root.rglob("*")}


def verify_manifest(root: Path = ROOT) -> list[str]:
    try:
        manifest = json.loads((root / "manifest.json").read_text())
        records = manifest["files"]
        paths = [record["path"] for record in records]
        if paths != sorted(set(paths), key=lambda p: p.encode("utf-8")):
            return ["manifest paths are duplicated or not sorted"]
        actual = {p.relative_to(root).as_posix() for p in (root / "cases").rglob("*") if p.is_file()}
        actual.update(p.relative_to(root).as_posix() for p in (root / "recovery").rglob("*") if p.is_file())
        errors = []
        if set(paths) != actual:
            errors.append("manifest file inventory differs")
        for record in records:
            path = root / record["path"]
            if not path.is_file():
                errors.append(f"manifest missing {record['path']}")
                continue
            data = path.read_bytes()
            if len(data) != record["size"] or hashlib.sha256(data).hexdigest() != record["sha256"]:
                errors.append(f"manifest mismatch: {record['path']}")
        return errors
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return [f"invalid manifest: {exc}"]


def compare(actual: Path, root: Path = ROOT) -> list[str]:
    if not actual.is_dir():
        return [f"actual output directory does not exist: {actual}"]
    errors = []
    found = {p.name for p in actual.iterdir()}
    if found != set(CASE_FILES):
        errors.append(f"case inventory differs: expected {sorted(CASE_FILES)}, got {sorted(found)}")
    for case_id, names in CASE_FILES.items():
        case = actual / case_id
        if not case.is_dir():
            errors.append(f"{case_id}: missing output directory")
            continue
        expected_entries = set(names)
        for name in names:
            expected_entries.update(str(p) for p in Path(name).parents if str(p) != ".")
        found_entries = inventory(case)
        if found_entries != expected_entries:
            errors.append(f"{case_id}: output inventory differs: expected {sorted(expected_entries)}, got {sorted(found_entries)}")
        for name in names:
            got = case / name
            if not got.is_file():
                errors.append(f"{case_id}: missing {name}")
            elif got.read_bytes() != (root / "cases" / case_id / name).read_bytes():
                errors.append(f"{case_id}: bytes differ in {name}")
        if case_id == "02-heading-title-mismatch" and (case / "publication").exists():
            errors.append(f"{case_id}: failed publication created publication/")
    return errors


def recovery_invocation_path(actual: Path, scenario: dict, step_index: int, invocation: dict) -> Path:
    return (actual / scenario["id"] / "steps" /
            f"{step_index:02d}-{invocation['id']}" / "invocation.json")


def expected_recovery_record(scenario: dict, invocation: dict) -> dict:
    expected = invocation["expected"]
    return {
        "artifacts": expected["artifacts"],
        "content": expected["content"],
        "invocation_id": invocation["id"],
        "logical_outcome": expected["logical_outcome"],
        "raw_exit_code": expected["raw_exit_code"],
        "scenario_id": scenario["id"],
        "stderr_hex": expected["stderr_hex"],
        "stdout_hex": expected["stdout_hex"],
        "trace_hex": recovery_verify.canonical_bytes(expected["trace"]).hex(),
        "trees": expected["trees"],
    }


def compare_recovery(actual: Path, root: Path = ROOT) -> list[str]:
    errors = verify_manifest(root)
    if errors:
        return errors
    try:
        scenarios = recovery_scenarios.load_scenarios(root)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return [f"invalid recovery fixtures: {exc}"]
    if actual.is_symlink() or not actual.is_dir():
        return [f"recovery actual output directory does not exist or is unsafe: {actual}"]
    try:
        snapshot = recovery_tree.capture(actual)
    except OSError as exc:
        return [f"could not capture recovery actual output: {exc}"]
    if snapshot is None or snapshot.get("type") != "directory":
        return [f"recovery actual output is not a real directory: {actual}"]
    expected_entries = {}
    records = []
    for scenario in scenarios:
        for step_index, step in enumerate(scenario["steps"]):
            invocation = step["invocation"]
            path = recovery_invocation_path(actual, scenario, step_index, invocation)
            relative = path.relative_to(actual).as_posix()
            for directory in (path.parent, path.parent.parent, path.parent.parent.parent):
                expected_entries[directory.relative_to(actual).as_posix()] = "directory"
            expected_entries[relative] = "file"
            records.append((scenario, invocation, path))
    actual_entries = {node["path"]: node["type"] for node in snapshot["entries"]}
    if actual_entries != expected_entries:
        errors.append(f"recovery output inventory differs: expected {sorted(expected_entries)}, got {sorted(actual_entries)}")
    for scenario, invocation, path in records:
        relative = path.relative_to(actual).as_posix()
        if actual_entries.get(relative) != "file":
            continue
        try:
            raw = path.read_bytes()
            value = json.loads(raw.decode("utf-8"), object_pairs_hook=recovery_verify.unique_object)
            canonical = recovery_verify.canonical_bytes(value)
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            errors.append(f"{scenario['id']}: invalid invocation record: {exc}")
            continue
        if raw != canonical:
            errors.append(f"{scenario['id']}: noncanonical invocation record")
        if not isinstance(value, dict):
            errors.append(f"{scenario['id']}: invocation record is not an object")
            continue
        expected = expected_recovery_record(scenario, invocation)
        if value != expected:
            if set(value) != set(expected):
                errors.append(f"{scenario['id']}: invocation fields differ")
            for key in sorted(set(value) & set(expected)):
                if value[key] != expected[key]:
                    errors.append(f"{scenario['id']}: {key} differs")
    return errors


def write_expected_recovery(actual: Path, document: dict) -> None:
    """Write oracle-shaped actual output for comparator mutation tests."""
    for scenario in document["scenarios"]:
        for step_index, step in enumerate(scenario["steps"]):
            invocation = step["invocation"]
            path = recovery_invocation_path(actual, scenario, step_index, invocation)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(recovery_verify.canonical_bytes(expected_recovery_record(scenario, invocation)))


def self_test() -> None:
    assert not verify_manifest()
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        root = base / "fixtures"
        shutil.copytree(ROOT / "cases", root / "cases")
        shutil.copytree(ROOT / "recovery", root / "recovery")
        shutil.copy(ROOT / "manifest.json", root / "manifest.json")
        actual = base / "actual"
        for case_id, names in CASE_FILES.items():
            for name in names:
                dest = actual / case_id / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(root / "cases" / case_id / name, dest)
        assert not compare(actual, root) and not compare(actual, root)
        def mutation(path: Path, content: bytes | None, expected: str) -> None:
            original = path.read_bytes() if path.exists() else None
            if content is None:
                path.unlink()
            else:
                path.write_bytes(content)
            assert any(expected in error for error in compare(actual, root)), expected
            if original is None:
                path.unlink()
            else:
                path.write_bytes(original)
        mutation(actual / "01-success/html.html", b"changed", "bytes differ")
        mutation(actual / "01-success/body.json", None, "missing body.json")
        mutation(actual / "01-success/status.json", b'{"exit_code":1}\n', "bytes differ")
        mutation(actual / "01-success/extra", b"extra", "inventory differs")
        mutation(actual / "extra", b"extra", "case inventory differs")
        mutation(actual / "02-heading-title-mismatch/prior-tree/sentinel.txt", b"changed", "bytes differ")
        diag = root / "cases/02-heading-title-mismatch/diagnostics.json"
        got = actual / "02-heading-title-mismatch/diagnostics.json"
        first = {"code": "A", "message": "first"}
        second = {"code": "B", "message": "second"}
        ordered = json.dumps([first, second]).encode()
        diag.write_bytes(ordered)
        got.write_bytes(ordered)
        assert not compare(actual, root)
        got.write_bytes(json.dumps([second, first]).encode())
        assert any("bytes differ in diagnostics.json" in e for e in compare(actual, root))
        published = actual / "02-heading-title-mismatch/publication"
        published.mkdir()
        assert any("created publication/" in e for e in compare(actual, root))
        assert verify_manifest(root)
        (root / "cases/01-success/extra").write_bytes(b"extra")
        assert any("inventory" in e for e in verify_manifest(root))
    print("acceptance comparator self-tests passed")


def recovery_self_test() -> None:
    document = {"scenarios": recovery_scenarios.load_scenarios()}
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp)
        actual = base / "actual"
        write_expected_recovery(actual, document)
        assert not compare_recovery(actual), compare_recovery(actual)
        scenario = document["scenarios"][0]
        invocation = scenario["steps"][0]["invocation"]
        path = recovery_invocation_path(actual, scenario, 0, invocation)
        original = path.read_bytes()

        def mutate(change, expected: str) -> None:
            value = json.loads(original)
            change(value)
            path.write_bytes(recovery_verify.canonical_bytes(value))
            errors = compare_recovery(actual)
            assert any(expected in error for error in errors), (expected, errors)
            path.write_bytes(original)

        mutate(lambda value: value.update(raw_exit_code=2), "raw_exit_code differs")
        mutate(lambda value: value.update(logical_outcome="host-error"), "logical_outcome differs")
        mutate(lambda value: value.update(trace_hex="00"), "trace_hex differs")
        mutate(lambda value: value.update(stdout_hex="00"), "stdout_hex differs")
        mutate(lambda value: value.update(scenario_id="changed"), "scenario_id differs")
        mutate(lambda value: value["trees"].update(O=recovery_tree.empty_directory()), "trees differs")
        path.write_bytes(json.dumps(json.loads(original), indent=2).encode() + b"\n")
        assert any("noncanonical" in error for error in compare_recovery(actual))
        path.write_bytes(original)
        build_scenario = next(item for item in document["scenarios"]
                              if item["id"] == "build-00-first-publication")
        build_invocation = build_scenario["steps"][0]["invocation"]
        build_path = recovery_invocation_path(actual, build_scenario, 0, build_invocation)
        build_original = build_path.read_bytes()

        def mutate_build(change, expected: str) -> None:
            value = json.loads(build_original)
            change(value)
            build_path.write_bytes(recovery_verify.canonical_bytes(value))
            errors = compare_recovery(actual)
            assert any(error.startswith(build_scenario["id"] + ":") and expected in error
                       for error in errors), (expected, errors)
            build_path.write_bytes(build_original)

        mutate_build(lambda value: value.update(invocation_id="changed"), "invocation_id differs")
        mutate_build(lambda value: value["content"].update(entries=[{"path": "mutant", "type": "directory"}]), "content differs")
        mutate_build(lambda value: value["trees"]["O"]["entries"][-1].update(bytes_hex="00"), "trees differs")

        def mutate_scenario(scenario_id: str, change, expected: str) -> None:
            named = next(item for item in document["scenarios"] if item["id"] == scenario_id)
            named_invocation = named["steps"][0]["invocation"]
            named_path = recovery_invocation_path(actual, named, 0, named_invocation)
            saved = named_path.read_bytes()
            value = json.loads(saved)
            change(value)
            named_path.write_bytes(recovery_verify.canonical_bytes(value))
            errors = compare_recovery(actual)
            assert any(error.startswith(scenario_id + ":") and expected in error
                       for error in errors), (scenario_id, expected, errors)
            named_path.write_bytes(saved)

        mutate_scenario("build-02-validation-failure",
                        lambda value: value["content"].update(entries=[{"path": "mutant", "type": "directory"}]),
                        "content differs")
        mutate_scenario("build-02-validation-failure",
                        lambda value: value["artifacts"].update(entries=[{"path": "mutant", "type": "directory"}]),
                        "artifacts differs")
        mutate_scenario("build-02-validation-failure",
                        lambda value: value.update(stderr_hex="00"),
                        "stderr_hex differs")
        mutate_scenario("build-03-render-failure",
                        lambda value: value.update(logical_outcome="success"),
                        "logical_outcome differs")
        mutate_scenario("build-04-stage-write-failure",
                        lambda value: value["trees"]["O"]["entries"][-1].update(bytes_hex="00"),
                        "trees differs")
        mutate_scenario("build-05-first-partial-stage",
                        lambda value: value["trees"]["S"]["entries"][1].update(bytes_hex="00"),
                        "trees differs")
        mutate_scenario("build-05-first-partial-stage",
                        lambda value: value["trees"]["S"]["entries"].append({"path": "empty-new", "type": "directory"}),
                        "trees differs")
        mutate_scenario("build-05-first-partial-stage",
                        lambda value: value["trees"].update(O=recovery_tree.empty_directory()),
                        "trees differs")
        mutate_scenario("build-05-first-partial-stage",
                        lambda value: value.update(trace_hex="00"),
                        "trace_hex differs")
        mutate_scenario("build-05-first-partial-stage",
                        lambda value: value.update(invocation_id="changed"),
                        "invocation_id differs")
        mutate_scenario("build-05-first-partial-stage",
                        lambda value: value.update(scenario_id="changed"),
                        "scenario_id differs")
        extra = actual / "extra"
        extra.write_bytes(b"extra")
        assert any("inventory differs" in error for error in compare_recovery(actual))
        extra.unlink()
        path.unlink()
        assert any("inventory differs" in error for error in compare_recovery(actual))
        oracle = base / "oracle.json"
        oracle.write_bytes(original)
        path.symlink_to(oracle)
        assert any("inventory differs" in error for error in compare_recovery(actual))
        path.unlink()
        path.write_bytes(original)
        assert not compare_recovery(actual)
    print("recovery comparator self-tests passed")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    outputs = parser.add_mutually_exclusive_group()
    outputs.add_argument("--actual", type=Path)
    outputs.add_argument("--recovery-actual", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        recovery_self_test()
        return 0
    if args.recovery_actual is not None:
        errors = verify_manifest() or compare_recovery(args.recovery_actual)
        if errors:
            print("recovery acceptance comparison failed:")
            for error in errors:
                print(f"- {error}")
            return 1
        print("recovery acceptance comparison passed")
        return 0
    if args.actual is None:
        parser.error("provide --actual, --recovery-actual, or --self-test")
    errors = verify_manifest() or compare(args.actual)
    if errors:
        print("acceptance comparison failed:")
        for error in errors:
            print(f"- {error}")
        return 1
    print("acceptance comparison passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
