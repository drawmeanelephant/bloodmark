#!/usr/bin/env python3
"""Run an acceptance adapter against each starter fixture in isolated roots."""
from __future__ import annotations

import argparse
import json
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import compare

ROOT = Path(__file__).resolve().parent
SUCCESS = "01-success"
FAILURE = "02-heading-title-mismatch"


TIMEOUT_SECONDS = 10


def safe_tree(path: Path) -> bool:
    """Accept only real directories and regular files, never follow symlinks."""
    try:
        mode = path.lstat().st_mode
        if stat.S_ISREG(mode):
            return True
        if not stat.S_ISDIR(mode):
            return False
        return all(safe_tree(entry) for entry in path.iterdir())
    except OSError:
        return False


def same_tree(left: Path, right: Path) -> bool:
    if not safe_tree(left) or not safe_tree(right) or not left.is_dir() or not right.is_dir():
        return False
    def contents(root: Path) -> dict[str, bytes | None]:
        return {p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None
                for p in root.rglob("*")}
    return contents(left) == contents(right)


def run_adapter(command: list[str], actual: Path, root: Path = ROOT, timeout: float = TIMEOUT_SECONDS) -> list[str]:
    errors = compare.verify_manifest(root)
    if errors:
        return errors
    # Never overwrite an existing path, including a dangling symlink, or write into fixtures.
    if actual.exists() or actual.is_symlink():
        return [f"actual output path already exists: {actual}"]
    resolved = actual.resolve()
    fixture_root = (root / "cases").resolve()
    if resolved == fixture_root or fixture_root in resolved.parents or resolved in fixture_root.parents:
        return [f"actual output overlaps fixture data: {actual}"]
    try:
        actual.mkdir(parents=True, exist_ok=False)
    except OSError as exc:
        return [f"could not create actual output directory: {exc}"]
    for case_id in (SUCCESS, FAILURE):
        fixture = root / "cases" / case_id
        out = actual / case_id
        out.mkdir()
        with tempfile.TemporaryDirectory(prefix=f"bloodmark-{case_id}-") as temp:
            work = Path(temp)
            content = work / "content"
            pages = content / "pages"
            pages.mkdir(parents=True)
            shutil.copyfile(fixture / "source.bmark", pages / "hello.bmark")
            publication = work / "publication"
            if case_id == FAILURE:
                shutil.copytree(fixture / "prior-tree", publication)
            artifacts = work / "artifacts"
            artifacts.mkdir()
            try:
                proc = subprocess.run(
                    [*command, "--content-root", str(content), "--output-dir", str(artifacts),
                     "--publication-dir", str(publication)],
                    cwd=work, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    check=False, timeout=timeout,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                errors.append(f"{case_id}: adapter failed to run: {exc}")
                continue
            expected_code = 0 if case_id == SUCCESS else 1
            if proc.returncode != expected_code:
                errors.append(f"{case_id}: adapter exited {proc.returncode}, expected {expected_code}")
            if proc.stdout:
                errors.append(f"{case_id}: unexpected stdout")
            if case_id == SUCCESS and proc.stderr:
                errors.append(f"{case_id}: unexpected stderr")
            if not safe_tree(artifacts) or not artifacts.is_dir():
                errors.append(f"{case_id}: artifact tree contains a symlink or non-regular entry")
            else:
                for entry in artifacts.iterdir():
                    if entry.name in ("status.json", "diagnostics.json", "prior-tree"):
                        errors.append(f"{case_id}: reserved artifact name: {entry.name}")
                        continue
                    dest = out / entry.name
                    if entry.is_dir():
                        shutil.copytree(entry, dest)
                    else:
                        shutil.copyfile(entry, dest)
            status = {"exit_code": proc.returncode}
            if case_id == FAILURE:
                preserved = same_tree(publication, fixture / "prior-tree")
                status["published_tree"] = "absent" if preserved else "present"
                if not preserved:
                    errors.append(f"{case_id}: prior publication tree changed or is unsafe")
                if publication.exists() or publication.is_symlink():
                    if safe_tree(publication) and publication.is_dir():
                        shutil.copytree(publication, out / "prior-tree")
                    else:
                        errors.append(f"{case_id}: unsafe prior publication tree")
                (out / "diagnostics.json").write_bytes(proc.stderr)
            elif publication.exists() or publication.is_symlink():
                if not safe_tree(publication):
                    errors.append(f"{case_id}: unsafe publication tree")
            (out / "status.json").write_text(json.dumps(status, separators=(",", ":")) + "\n")
    return errors


def self_test() -> None:
    # Fake processes only exercise the harness; fixture bytes remain the expected oracle.
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp)
        adapter = base / "fake_adapter.py"
        adapter.write_text(f'''import argparse, pathlib, shutil, sys
p=argparse.ArgumentParser()
p.add_argument("--content-root"); p.add_argument("--output-dir"); p.add_argument("--publication-dir")
a=p.parse_args(); content=pathlib.Path(a.content_root); out=pathlib.Path(a.output_dir)
case="02-heading-title-mismatch" if "Other" in (content/"pages/hello.bmark").read_text() else "01-success"
fixtures=pathlib.Path({str(ROOT)!r})/"cases"/case
if case.startswith("01"):
 for n in ("body.json","dependencies.json","sources.json","provenance.json","html.html"): shutil.copyfile(fixtures/n,out/n)
 sys.exit(0)
sys.stderr.buffer.write((fixtures/"diagnostics.json").read_bytes()); sys.exit(1)
''')
        actual = base / "actual"
        assert not run_adapter([sys.executable, str(adapter)], actual)
        assert not compare.compare(actual), compare.compare(actual)
        assert run_adapter([sys.executable, str(adapter)], actual)
        assert not compare.compare(actual), compare.compare(actual)
        malicious = base / "malicious.py"
        malicious.write_text('''import argparse, pathlib, sys, time
p=argparse.ArgumentParser(); p.add_argument("mode"); p.add_argument("--content-root"); p.add_argument("--output-dir"); p.add_argument("--publication-dir")
a=p.parse_args(); out=pathlib.Path(a.output_dir); pub=pathlib.Path(a.publication_dir)
if a.mode == "stdout": print("noise")
if a.mode == "stderr": print("noise", file=sys.stderr)
if a.mode in ("status.json", "diagnostics.json"): (out/a.mode).write_text("forged")
if a.mode == "artifact-link": (out/"link").symlink_to(pathlib.Path(a.content_root)/"pages/hello.bmark")
if a.mode == "prior-link" and pub.exists():
 (pub/"sentinel.txt").unlink(); (pub/"sentinel.txt").symlink_to(pathlib.Path(a.content_root)/"pages/hello.bmark")
if a.mode == "timeout": time.sleep(2)
sys.exit(1 if pub.exists() else 0)
''')
        for mode in ("stdout", "stderr", "status.json", "diagnostics.json", "artifact-link", "prior-link", "timeout"):
            errors = run_adapter([sys.executable, str(malicious), mode], base / ("actual-" + mode), timeout=0.2 if mode == "timeout" else 10)
            expected = {"stdout": "unexpected stdout", "stderr": "unexpected stderr", "status.json": "reserved artifact", "diagnostics.json": "reserved artifact", "artifact-link": "symlink", "prior-link": "prior publication", "timeout": "timed out"}[mode]
            assert any(expected in error for error in errors), (mode, errors)
        fixture_copy = base / "fixture-copy"
        shutil.copytree(ROOT / "cases", fixture_copy / "cases")
        shutil.copytree(ROOT / "recovery", fixture_copy / "recovery")
        shutil.copyfile(ROOT / "manifest.json", fixture_copy / "manifest.json")
        (fixture_copy / "cases" / SUCCESS / "source.bmark").write_text("changed")
        marker = base / "started"
        marker_adapter = base / "marker.py"
        marker_adapter.write_text(f"from pathlib import Path; Path({str(marker)!r}).touch()")
        assert run_adapter([sys.executable, str(marker_adapter)], base / "invalid", fixture_copy)
        assert not marker.exists() and not (base / "invalid").exists()
        assert run_adapter([sys.executable, str(adapter)], ROOT / "cases" / "new")
        (actual / FAILURE / "prior-tree/sentinel.txt").write_bytes(b"mutated")
        assert any("bytes differ" in item for item in compare.compare(actual))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--actual", type=Path, help="output directory to create")
    parser.add_argument("adapter", nargs=argparse.REMAINDER, help="adapter command, after --")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        print("acceptance subprocess runner self-tests passed")
        return 0
    if args.actual is None or not args.adapter:
        parser.error("provide --actual DIR and an adapter command after --")
    command = args.adapter[1:] if args.adapter and args.adapter[0] == "--" else args.adapter
    errors = run_adapter(command, args.actual)
    if not errors:
        errors = compare.compare(args.actual)
    if errors:
        print("acceptance run failed:")
        for error in errors:
            print(f"- {error}")
        return 1
    print("acceptance run passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
