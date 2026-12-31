#!/usr/bin/env python3
"""Run an adapter against every isolated publication validation case."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "ir-contract"))
from check_semantics import canonical_bytes

TIMEOUT_SECONDS = 10
DIAGNOSTIC_ORDER = ("code", "path", "start", "end", "message")


def encoded(value: object) -> str:
    return canonical_bytes(value)[:-1].decode("utf-8")


def diagnostic_stderr(expected: dict) -> bytes:
    records = []
    for diagnostic in expected["diagnostics"]:
        fields = ",".join(
            f"{encoded(key)}:{encoded(diagnostic[key])}" for key in DIAGNOSTIC_ORDER
        )
        records.append("{" + fields + "}")
    if not records:
        return b""
    return ("[" + ",".join(records) + "]\n").encode("utf-8")


def copy_inputs(case: Path, content: Path) -> None:
    def copy_directory(source: Path, destination: Path, relative: Path = Path()) -> None:
        destination.mkdir(parents=True, exist_ok=True)
        for entry in source.iterdir():
            child = relative / entry.name
            if not relative.parts and entry.name in ("expected", "expected.json"):
                continue
            mode = entry.lstat().st_mode
            target = destination / entry.name
            if stat.S_ISLNK(mode):
                raise ValueError(f"symlink in fixture inputs: {child}")
            if stat.S_ISDIR(mode):
                copy_directory(entry, target, child)
            elif stat.S_ISREG(mode):
                shutil.copyfile(entry, target)
            else:
                raise ValueError(f"non-regular fixture input: {child}")

    copy_directory(case, content)


def tree_files(root: Path) -> dict[str, bytes | None] | None:
    if not root.exists() and not root.is_symlink():
        return None
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"unsafe output tree: {root}")
    files: dict[str, bytes | None] = {}

    def visit(directory: Path, relative: Path = Path()) -> None:
        for entry in directory.iterdir():
            child = relative / entry.name
            mode = entry.lstat().st_mode
            if stat.S_ISLNK(mode):
                raise ValueError(f"symlink in output tree: {child}")
            if stat.S_ISDIR(mode):
                files[child.as_posix()] = None
                visit(entry, child)
            elif stat.S_ISREG(mode):
                files[child.as_posix()] = entry.read_bytes()
            else:
                raise ValueError(f"non-regular output entry: {child}")

    visit(root)
    return files


def run_case(case: Path, command: list[str], timeout: float) -> list[str]:
    name = case.name
    expected = json.loads((case / "expected.json").read_text(encoding="utf-8"))
    errors: list[str] = []
    with tempfile.TemporaryDirectory(prefix=f"bloodmark-publication-{name}-") as temp:
        work = Path(temp)
        content = work / "content"
        output = work / "artifacts"
        publication = work / "publication"
        copy_inputs(case, content)
        output.mkdir()
        try:
            proc = subprocess.run(
                [*command, "--content-root", str(content), "--output-dir", str(output),
                 "--publication-dir", str(publication)],
                cwd=work, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                check=False, timeout=timeout,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return [f"{name}: adapter failed to run: {exc}"]
        if proc.stdout:
            errors.append(f"{name}: unexpected stdout")
        if proc.returncode != expected["exit_code"]:
            errors.append(
                f"{name}: exit status {proc.returncode}, expected {expected['exit_code']}"
            )
        expected_stderr = diagnostic_stderr(expected)
        if proc.stderr != expected_stderr:
            errors.append(
                f"{name}: stderr differs: expected {expected_stderr!r}, got {proc.stderr!r}"
            )
        try:
            artifacts = tree_files(output)
            published = tree_files(publication)
        except (OSError, ValueError) as exc:
            return [*errors, f"{name}: {exc}"]
        if expected["exit_code"] == 1:
            if artifacts is None:
                errors.append(f"{name}: failure missing artifact directory")
            elif artifacts:
                errors.append(f"{name}: failure emitted artifact paths: {sorted(artifacts)}")
            if published is not None:
                errors.append(f"{name}: failure created a publication tree")
            return errors

        names = expected["artifacts"]
        if artifacts is None or set(artifacts) != {*names, "report.json"}:
            errors.append(
                f"{name}: artifact inventory differs: expected {sorted([*names, 'report.json'])}, "
                f"got {sorted(artifacts or {})}"
            )
        for artifact in names:
            if artifacts is not None and artifact in artifacts:
                expected_bytes = (case / "expected" / artifact).read_bytes()
                if artifacts[artifact] != expected_bytes:
                    errors.append(f"{name}: bytes differ in {artifact}")
        report = {key: expected[key] for key in ("page_url", "asset_url") if key in expected}
        if artifacts is not None and "report.json" in artifacts:
            if artifacts["report.json"] != canonical_bytes(report):
                errors.append(f"{name}: publication URL report differs")
        publication_files = {
            expected[key] for key in ("page_path", "asset_output") if key in expected
        }
        expected_publication = set(publication_files)
        for path in publication_files:
            expected_publication.update(
                parent.as_posix() for parent in Path(path).parents if parent != Path(".")
            )
        if published is None:
            errors.append(f"{name}: success did not create a publication tree")
        else:
            render = {
                path: content for path, content in published.items()
                if path == "_bloodmark" or path.startswith("_bloodmark/")
            }
            published_outputs = set(published) - set(render)
            valid_render = not render
            if render:
                valid_render = (
                    set(render) in (
                        {"_bloodmark", "_bloodmark/site-v1.css"},
                        {"_bloodmark", "_bloodmark/site-v1.css", "_bloodmark/islands-v1.js"},
                    )
                    and render["_bloodmark"] is None
                    and render["_bloodmark/site-v1.css"] is not None
                    and (
                        "_bloodmark/islands-v1.js" not in render
                        or render["_bloodmark/islands-v1.js"] is not None
                    )
                )
            if published_outputs != expected_publication:
                errors.append(
                    f"{name}: publication inventory differs: expected {sorted(expected_publication)}, "
                    f"got {sorted(published)}"
                )
            elif not valid_render:
                errors.append(
                    f"{name}: invalid render asset inventory: {sorted(render)}"
                )
            for path in publication_files:
                if path in published and published[path] is None:
                    errors.append(f"{name}: publication path is not a file: {path}")
            if "asset_output" in expected and expected["asset_output"] in published:
                relative = expected["asset_output"].removeprefix("_assets/")
                if published[expected["asset_output"]] != (case / relative).read_bytes():
                    errors.append(f"{name}: published asset bytes differ")
        return errors


def run(command: list[str], root: Path = ROOT, timeout: float = TIMEOUT_SECONDS) -> list[str]:
    verified = subprocess.run(
        [sys.executable, str(root / "verify.py")], cwd=root.parent,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
    )
    if verified.returncode:
        detail = (verified.stderr or verified.stdout).decode("utf-8", errors="replace").strip()
        return [f"fixture verification failed before adapter invocation: {detail}"]
    cases = sorted(
        (path for path in (root / "cases").iterdir() if path.is_dir()),
        key=lambda path: os.fsencode(path.name),
    )
    errors = []
    for case in cases:
        try:
            errors.extend(run_case(case, command, timeout))
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            errors.append(f"{case.name}: harness failure: {exc}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("adapter", nargs=argparse.REMAINDER, help="adapter command, after --")
    args = parser.parse_args()
    command = args.adapter[1:] if args.adapter and args.adapter[0] == "--" else args.adapter
    if not command:
        parser.error("provide an adapter command after --")
    errors = run(command)
    if errors:
        print("publication adapter run failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    count = len([path for path in (ROOT / "cases").iterdir() if path.is_dir()])
    print(f"publication adapter passed all {count} cases")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
