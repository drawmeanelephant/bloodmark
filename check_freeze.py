#!/usr/bin/env python3
"""Verify the frozen contract and fixture corpus against FREEZE.json."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
import sys

ROOT = Path(__file__).resolve().parent
IGNORED_DIRS = {"__pycache__"}
IGNORED_NAMES = {".DS_Store"}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def corpus_digest(files: dict[str, dict[str, object]]) -> str:
    rows = []
    for path in sorted(files, key=lambda item: item.encode("utf-8")):
        record = files[path]
        rows.append(f"{path}\t{record['size']}\t{record['sha256']}\n")
    return digest("".join(rows).encode("utf-8"))


def regular_file(path: Path, where: str) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise SystemExit(f"expected a regular file: {where}")
    return path.read_bytes()


def fixture_inventory(base: Path, roots: list[str]) -> dict[str, dict[str, object]]:
    inventory: dict[str, dict[str, object]] = {}
    for root_text in roots:
        if not isinstance(root_text, str) or not root_text:
            raise SystemExit(f"invalid fixture root: {root_text!r}")
        root = base / root_text
        if root.is_symlink():
            raise SystemExit(f"fixture root is a symlink: {root_text}")
        if not root.exists():
            raise SystemExit(f"fixture root is missing: {root_text}")
        if root.is_file():
            candidates = [root]
        elif root.is_dir():
            candidates = []
            for path in sorted(root.rglob("*"), key=lambda item: item.as_posix().encode("utf-8")):
                relative = path.relative_to(root)
                if any(part in IGNORED_DIRS for part in relative.parts):
                    continue
                if path.name in IGNORED_NAMES:
                    continue
                if path.is_symlink():
                    raise SystemExit(f"fixture path is a symlink: {path.relative_to(base).as_posix()}")
                if path.is_dir():
                    continue
                if not path.is_file():
                    raise SystemExit(f"fixture path is not a regular file: {path.relative_to(base).as_posix()}")
                candidates.append(path)
        else:
            raise SystemExit(f"fixture root is not a directory or file: {root_text}")
        for path in candidates:
            relative = path.relative_to(base).as_posix()
            if not PurePosixPath(relative).parts:
                raise SystemExit("empty fixture path")
            if relative in inventory:
                raise SystemExit(f"fixture root overlap: {relative}")
            data = regular_file(path, relative)
            inventory[relative] = {"size": len(data), "sha256": digest(data)}
    return inventory


def verify(root: Path = ROOT, manifest_name: str = "FREEZE.json") -> str:
    manifest_path = root / manifest_name
    data = json.loads(manifest_path.read_bytes().decode("utf-8"))
    if not isinstance(data, dict):
        raise SystemExit("FREEZE.json must contain a JSON object")
    if data.get("format") != "bloodmark-freeze/1":
        raise SystemExit("unexpected freeze manifest format")
    revision = data.get("revision")
    if not isinstance(revision, str) or not revision:
        raise SystemExit("freeze manifest needs a nonempty revision")

    contracts = data.get("contracts")
    files = data.get("files")
    if not isinstance(contracts, dict) or not isinstance(files, dict):
        raise SystemExit("freeze manifest needs contracts and files objects")

    for path, expected in contracts.items():
        if not isinstance(path, str) or not path or path.startswith("/") or ".." in PurePosixPath(path).parts:
            raise SystemExit(f"invalid contract path: {path!r}")
        actual_data = regular_file(root / path, path)
        actual = {"size": len(actual_data), "sha256": digest(actual_data)}
        if actual != expected:
            raise SystemExit(f"contract changed: {path}")

    roots = data.get("fixture_roots")
    if not isinstance(roots, list) or not roots:
        raise SystemExit("freeze manifest needs a nonempty fixture_roots list")
    actual_files = fixture_inventory(root, roots)
    if actual_files != files:
        missing = sorted(actual_files.keys() - files.keys())
        extra = sorted(files.keys() - actual_files.keys())
        changed = sorted(
            path for path in actual_files.keys() & files.keys() if actual_files[path] != files[path]
        )
        details = []
        if missing:
            details.append("unlisted=" + ",".join(missing[:5]))
        if extra:
            details.append("missing=" + ",".join(extra[:5]))
        if changed:
            details.append("changed=" + ",".join(changed[:5]))
        raise SystemExit("fixture corpus differs from freeze manifest: " + "; ".join(details))

    expected_digest = data.get("corpus_sha256")
    actual_digest = corpus_digest(actual_files)
    if expected_digest != actual_digest:
        raise SystemExit("fixture corpus digest differs from freeze manifest")

    return f"{len(contracts)} contract files and {len(actual_files)} fixture files match {revision}"


def main() -> int:
    try:
        message = verify(ROOT)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1
    print(message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
