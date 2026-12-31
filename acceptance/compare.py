#!/usr/bin/env python3
"""Verify the fixture manifest and compare complete acceptance output trees."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import tempfile
from pathlib import Path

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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--actual", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if args.actual is None:
        parser.error("provide --actual or --self-test")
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
