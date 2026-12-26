"""Compare clean, pinned host builds on the legacy graph and validation profile."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "oracle"))
from run import ZIG_REV, RUNNER_REV, RUNNER_SHA256, export, run


def main():
    host = Path(os.environ.get("BORIS_BLOOD_REPO", Path.home() / "dev/boris-blood"))
    zig = Path(os.environ.get("BORIS_ZIG_REPO", Path.home() / "dev/boris"))
    blood = os.environ.get("BLOOD", "blood")
    if subprocess.check_output(["zig", "version"], text=True).strip() != "0.17.1":
        raise SystemExit("Expected Zig 0.17.1")
    if not subprocess.check_output([blood, "--version"], text=True).startswith("blood 0.0.21 "):
        raise SystemExit("Expected Blood 0.0.21")
    with tempfile.TemporaryDirectory(prefix="bloodmark-legacy-") as tmp:
        root = Path(tmp)
        source, candidate = root / "zig", root / "blood"
        export(zig, ZIG_REV, source)
        export(host, RUNNER_REV, candidate)
        runner = candidate / "scripts/parity.py"
        if hashlib.sha256(runner.read_bytes()).hexdigest() != RUNNER_SHA256:
            raise SystemExit("Unexpected parity runner")
        run(["zig", "build"], cwd=source)
        (root / "home").mkdir()
        env = dict(os.environ, HOME=str(root / "home"), BLOOD_NO_VERDICT_CACHE="1")
        run([blood, "pkg", "fetch"], cwd=candidate, env=env)
        binary = root / "boris-blood"
        run([blood, "build", "boris.main", "-o", str(binary)], cwd=candidate, env=env)
        args = [sys.executable, str(runner), "--corpus", str(source),
                "--oracle", str(source / "zig-out/bin/boris"), "--candidate", str(binary)]
        run(args + ["--m2"], cwd=root)


if __name__ == "__main__":
    main()
