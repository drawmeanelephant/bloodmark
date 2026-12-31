#!/usr/bin/env python3
"""Compare two Blood Mark adapters on frozen inputs and record provenance."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
ACCEPTANCE = ROOT.parent / "acceptance"
sys.path.insert(0, str(ACCEPTANCE))
sys.path.insert(0, str(ROOT.parent / "ir-contract"))
from check_semantics import canonical_bytes

SPEC = importlib.util.spec_from_file_location("bloodmark_acceptance_runner", ACCEPTANCE / "run.py")
acceptance_runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(acceptance_runner)

ADAPTER_REPOSITORY = "https://github.com/drawmeanelephant/bloodmark"
METADATA_KEYS = {"repository", "revision", "toolchain", "adapter_revision", "dirty", "adapter_dirty"}


def unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate metadata key: {key}")
        result[key] = value
    return result


def load_metadata(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    if not isinstance(value, dict) or set(value) != METADATA_KEYS:
        raise ValueError(f"invalid metadata fields: {path}")
    for key, item in value.items():
        if key in ("dirty", "adapter_dirty"):
            if type(item) is not bool:
                raise ValueError(f"{key} must be boolean: {path}")
            continue
        if not isinstance(item, str) or not item or any(ord(char) < 0x20 for char in item):
            raise ValueError(f"invalid metadata value for {key}: {path}")
    for key in ("revision", "adapter_revision"):
        if not re.fullmatch(r"[0-9a-f]{40}", value[key]):
            raise ValueError(f"{key} must be a full lowercase SHA-1: {path}")
    repository = urlsplit(value["repository"])
    if (repository.scheme != "https" or not repository.netloc or repository.username
            or repository.password or repository.query or repository.fragment):
        raise ValueError(f"repository must be a credential-free HTTPS URL: {path}")
    return value


def snapshot(root: Path) -> tuple[list[str], dict[str, bytes]]:
    if root.is_symlink() or not root.is_dir():
        raise ValueError("expected a real directory")
    directories: list[str] = []
    files: dict[str, bytes] = {}

    def visit(directory: Path, relative: Path = Path()) -> None:
        entries = sorted(directory.iterdir(), key=lambda path: os.fsencode(path.name))
        for entry in entries:
            child = relative / entry.name
            name = child.as_posix()
            mode = entry.lstat().st_mode
            if stat.S_ISLNK(mode):
                raise ValueError(f"symlink: {name}")
            if stat.S_ISDIR(mode):
                directories.append(name)
                visit(entry, child)
            elif stat.S_ISREG(mode):
                files[name] = entry.read_bytes()
            else:
                raise ValueError(f"non-regular entry: {name}")

    visit(root)
    return directories, files


def copy_tree(source: Path, destination: Path) -> None:
    snapshot(source)
    shutil.copytree(source, destination)


def input_record(directories: list[str], files: dict[str, bytes]) -> dict:
    return {
        "directories": sorted(directories, key=lambda path: path.encode("utf-8")),
        "files": [
            {"path": path, "sha256": hashlib.sha256(files[path]).hexdigest()}
            for path in sorted(files, key=lambda path: path.encode("utf-8"))
        ],
    }


def preserve_tree(source: Path, destination: Path, label: str, kind: str, errors: list[str]) -> None:
    if not source.exists() and not source.is_symlink():
        if kind == "artifacts":
            errors.append(f"{label}: artifact directory missing")
        return
    try:
        copy_tree(source, destination)
    except (OSError, ValueError):
        errors.append(f"{label}: unsafe or unreadable {kind} tree")


def run_side(
    label: str,
    command: list[str],
    master: Path,
    run_root: Path,
    actual: Path,
    timeout: float,
) -> list[str]:
    errors: list[str] = []
    if run_root.exists():
        shutil.rmtree(run_root)
    run_root.mkdir(parents=True)
    content = run_root / "content"
    artifacts = run_root / "artifacts"
    publication = run_root / "publication"
    copy_tree(master, content)
    artifacts.mkdir()
    side = actual / label
    side.mkdir()
    try:
        proc = subprocess.run(
            [*command, "--content-root", str(content), "--output-dir", str(artifacts),
             "--publication-dir", str(publication)],
            cwd=run_root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            check=False, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        proc = None
        errors.append(f"{label}: adapter timed out")
        (side / "stdout").write_bytes(b"")
        (side / "stderr").write_bytes(b"")
        (side / "status.json").write_bytes(canonical_bytes({"error": "timeout", "exit_code": None}))
    except OSError:
        proc = None
        errors.append(f"{label}: adapter could not start")
        (side / "stdout").write_bytes(b"")
        (side / "stderr").write_bytes(b"")
        (side / "status.json").write_bytes(canonical_bytes({"error": "could-not-start", "exit_code": None}))
    if proc is not None:
        (side / "stdout").write_bytes(proc.stdout)
        (side / "stderr").write_bytes(proc.stderr)
        (side / "status.json").write_bytes(canonical_bytes({"exit_code": proc.returncode}))
        if proc.returncode not in (0, 1):
            errors.append(f"{label}: adapter exited {proc.returncode}")
        if proc.stdout:
            errors.append(f"{label}: unexpected stdout")
    preserve_tree(artifacts, side / "artifacts", label, "artifacts", errors)
    preserve_tree(publication, side / "publication", label, "publication", errors)
    return errors


def compare(
    content: Path,
    actual: Path,
    blood_command: list[str],
    zig_command: list[str],
    blood_metadata: Path,
    zig_metadata: Path,
    timeout: float = 10,
) -> str:
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    blood = load_metadata(blood_metadata)
    zig = load_metadata(zig_metadata)
    if actual.exists() or actual.is_symlink():
        raise ValueError(f"actual output path already exists: {actual}")
    content = content.resolve(strict=True)
    resolved_actual = actual.resolve()
    if (resolved_actual == content or content in resolved_actual.parents
            or resolved_actual in content.parents):
        raise ValueError("actual output overlaps the input root")
    if not blood_command or not zig_command:
        raise ValueError("both adapter commands must be nonempty")

    with tempfile.TemporaryDirectory(prefix="bloodmark-host-comparison-") as temp:
        work = Path(temp)
        master = work / "master"
        copy_tree(content, master)
        directories, files = snapshot(master)
        actual.mkdir(parents=True, exist_ok=False)
        run_root = work / "run"
        errors = []
        # Both sides see identical absolute argument paths and freshly frozen bytes.
        errors.extend(run_side("blood", blood_command, master, run_root, actual, timeout))
        errors.extend(run_side("zig", zig_command, master, run_root, actual, timeout))
        if errors:
            result = "error"
        else:
            result = "match" if acceptance_runner.same_tree(actual / "blood", actual / "zig") else "different"
        for metadata in (blood, zig):
            metadata["adapter_repository"] = ADAPTER_REPOSITORY
        report = {
            "format": "bloodmark-differential/1",
            "legacy_parity": "not-evaluated",
            "inputs": input_record(directories, files),
            "result": result,
            "blood": blood,
            "zig": zig,
            "errors": errors,
        }
        (actual / "provenance.json").write_bytes(canonical_bytes(report))
        return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--content-root", type=Path, required=True)
    parser.add_argument("--actual", type=Path, required=True)
    parser.add_argument("--blood-adapter", required=True, help="shell-quoted adapter command")
    parser.add_argument("--zig-adapter", required=True, help="shell-quoted adapter command")
    parser.add_argument("--blood-metadata", type=Path, required=True)
    parser.add_argument("--zig-metadata", type=Path, required=True)
    parser.add_argument("--timeout", type=float, default=10)
    args = parser.parse_args()
    try:
        result = compare(
            args.content_root, args.actual, shlex.split(args.blood_adapter),
            shlex.split(args.zig_adapter), args.blood_metadata, args.zig_metadata,
            timeout=args.timeout,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"host comparison setup failed: {exc}", file=sys.stderr)
        return 2
    print(f"host comparison: {result}")
    print(f"provenance: {args.actual / 'provenance.json'}")
    return 0 if result == "match" else 1


if __name__ == "__main__":
    raise SystemExit(main())
