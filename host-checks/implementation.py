#!/usr/bin/env python3
"""Run the Blood Mark host gate in a temporary pinned Blood export."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile


HOST_REV = "a0b7828792efb17193b918c9a0300c16e37eb83b"
ZIG_REV = "b19bccc3b3acb8be20692d6c7c32750affc982be"
RUNNER_REV = "643ac976799cb9a1086f6725368b762c82aa4ac6"
RUNNER_SHA256 = "92befb452f083cb8358d8db40cd5764750e1a983589ce2550ef9e161e170fa6a"
MARK_FILES = "bloodmark*.blood"


def command(argv, *, cwd=None, env=None, check=False):
    print("+", " ".join(map(str, argv)), flush=True)
    return subprocess.run(argv, cwd=cwd, env=env, check=check)


def export(repo: Path, revision: str, destination: Path) -> None:
    archive = destination.parent / (destination.name + ".tar")
    command(["git", "-C", repo, "archive", "--format=tar", "-o", archive, revision], check=True)
    destination.mkdir()
    with tarfile.open(archive) as tar:
        tar.extractall(destination, filter="data")
    archive.unlink()


def overlay_mark_files(source: Path, destination: Path) -> list[Path]:
    files = sorted(source.glob(MARK_FILES))
    if not files:
        raise SystemExit(f"No {MARK_FILES} files found in {source}")
    target_dir = destination / "packages/core"
    target_dir.mkdir(parents=True, exist_ok=True)
    copied = []
    for path in files:
        if not path.is_file():
            continue
        target = target_dir / path.name
        if target.exists():
            print(f"Skip existing pinned file: {target}")
            continue
        shutil.copy2(path, target)
        copied.append(target)
        print(f"Overlay: {path} -> {target}")
    if not copied:
        raise SystemExit(f"No regular {MARK_FILES} files found in {source}")
    return copied


def install_goldens(destination: Path) -> None:
    """Attach reviewed byte strings to hand-written typed Blood tests."""
    here = Path(__file__).resolve().parent
    project = here.parent
    command([sys.executable, project / "check_goldens.py"], check=True)
    command([sys.executable, project / "acceptance/compare.py", "--self-test"], check=True)
    tests = (here / "m1_goldens.blood").read_text(encoding="utf-8")
    for name, folder, artifacts in (
        ("HELLO", "acceptance/cases/01-success", ["body", "dependencies", "sources"]),
        ("PONY", "ir-contract/pony", ["body"]),
        ("ROUNDTRIP", "ir-contract/roundtrip", ["body", "dependencies", "sources", "provenance"]),
    ):
        for artifact in artifacts:
            raw = (project / folder / (artifact + ".json")).read_bytes()
            literal = json.dumps(raw.decode("utf-8"), ensure_ascii=False).replace("$", r"\u{24}")
            tests += f"\nconst BM_{name}_{artifact.upper()}: str = {literal}\n"
    target = destination / "packages/core/bloodmark_golden_tests.blood"
    target.write_text(tests, encoding="utf-8")


def run_parity(root: Path, host: Path, binary: Path, blood: str, env: dict[str, str]) -> None:
    zig_repo = Path(os.environ.get("BORIS_ZIG_REPO", Path.home() / "dev/boris"))
    zig_version = subprocess.check_output(["zig", "version"], text=True).strip()
    if zig_version != "0.17.1":
        raise SystemExit(f"Expected Zig 0.17.1, found {zig_version}")

    zig_source = root / "zig-source"
    pinned_runner = root / "parity-runner-source"
    export(zig_repo, ZIG_REV, zig_source)
    export(host, RUNNER_REV, pinned_runner)
    runner = pinned_runner / "scripts/parity.py"
    if hashlib.sha256(runner.read_bytes()).hexdigest() != RUNNER_SHA256:
        raise SystemExit("Pinned parity runner digest mismatch")

    zig_env = dict(env)
    zig_env["ZIG_GLOBAL_CACHE_DIR"] = str(root / "zig-global-cache")
    command(["zig", "build"], cwd=zig_source, env=zig_env, check=True)
    oracle = zig_source / "zig-out/bin/boris"
    command([
        sys.executable, runner, "--corpus", zig_source,
        "--oracle", oracle, "--candidate", binary, "--m2",
    ], cwd=root, env=env, check=True)


def install_probe(source: Path) -> None:
    """Add inspection entry points only to the isolated build."""
    for name in ("parser-probe", "structured-probe"):
        shutil.copytree(Path(__file__).parent / name, source / "packages" / name)
    workspace = source / "workspace.blood"
    config = workspace.read_text()
    old = 'members: ["packages/core", "packages/cli"]'
    if config.count(old) != 1:
        raise SystemExit("Unexpected pinned workspace layout")
    workspace.write_text(config.replace(old, old[:-1] + ', "packages/parser-probe", "packages/structured-probe"]'))


def check_parser(source, blood, env, binary, destination):
    suite = Path(__file__).resolve().parents[1] / "parser-contract"
    command([blood, "build", "markprobe.main", "-o", binary], cwd=source, env=env, check=True)
    command([sys.executable, suite / "conformance.py", "--", binary], check=True)
    command([sys.executable, suite / "test_adapter.py", binary], check=True)
    save_binary(binary, destination)


def save_binary(binary, destination):
    if destination:
        with binary.open("rb") as src, destination.open("xb") as dst:
            shutil.copyfileobj(src, dst)
        shutil.copymode(binary, destination)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parity", action="store_true", help="also run the pinned --m2 Zig comparison")
    parser.add_argument("--parser-out", type=Path, help="save the tested parser executable at a new path")
    parser.add_argument("--structured-out", type=Path, help="save the tested page inspector at a new path")
    args = parser.parse_args()

    host = Path(os.environ.get("BORIS_BLOOD_REPO", Path.home() / "dev/boris-blood")).expanduser().resolve()
    pinned = Path.home() / ".blood/toolchains/v0.0.21/blood"
    blood = os.environ.get("BLOOD", str(pinned) if pinned.is_file() else "blood")
    mark_source = host / "packages/core"
    with tempfile.TemporaryDirectory(prefix="bloodmark-implementation-") as temporary:
        root = Path(temporary)
        source, home = root / "blood-source", root / "home"
        output = root / "out/boris-blood"
        if subprocess.run(["git", "-C", host, "cat-file", "-e", f"{HOST_REV}^{{commit}}"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0:
            raise SystemExit(f"Pinned commit {HOST_REV} not found in {host}")
        export(host, HOST_REV, source)
        overlay_mark_files(mark_source, source)
        install_goldens(source)
        install_probe(source)

        tool_env = dict(os.environ, BLOOD_TOOLCHAIN="local")
        version = subprocess.check_output([blood, "--version"], text=True, env=tool_env).strip()
        print(f"Revision: {HOST_REV}\nBlood: {version}", flush=True)
        if not version.startswith("blood 0.0.21 "):
            raise SystemExit(f"Expected Blood 0.0.21, found {version}")

        home.mkdir()
        output.parent.mkdir(parents=True)
        env = dict(tool_env, HOME=str(home), BLOOD_NO_VERDICT_CACHE="1")
        print("\n=== blood pkg fetch ===", flush=True)
        fetch = command([blood, "pkg", "fetch"], cwd=source, env=env)
        if fetch.returncode:
            print(f"=== blood pkg fetch exit: {fetch.returncode} ===", flush=True)
            return fetch.returncode
        failed = False
        for check in ("test", "check", "lint"):
            print(f"\n=== blood {check} ===", flush=True)
            result = command([blood, check], cwd=source, env=env)
            print(f"=== blood {check} exit: {result.returncode} ===", flush=True)
            failed |= result.returncode != 0

        print("\n=== blood build boris.main ===", flush=True)
        result = command([blood, "build", "boris.main", "-o", output], cwd=source, env=env)
        print(f"=== blood build exit: {result.returncode} ===", flush=True)
        failed |= result.returncode != 0

        if failed:
            return 1
        check_parser(source, blood, env, root / "out/markprobe", args.parser_out)
        page = root / "out/markpage"
        command([blood, "build", "markpage.main", "-o", page], cwd=source, env=env, check=True)
        command([sys.executable, "-B", Path(__file__).with_name("check_structured.py"), page], check=True)
        save_binary(page, args.structured_out)
        if args.parity:
            run_parity(root, host, output, blood, env)
    return 0


if __name__ == "__main__":
    sys.exit(main())
