"""Exercise missing paths and diagnostic ordering against the exact pinned comparator."""
import hashlib
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "oracle"))
from run import RUNNER_REV, RUNNER_SHA256


def main():
    repo = os.environ.get("BORIS_BLOOD_REPO", Path.home() / "dev/boris-blood")
    data = subprocess.check_output(["git", "-C", repo, "show", RUNNER_REV + ":scripts/parity.py"])
    if hashlib.sha256(data).hexdigest() != RUNNER_SHA256:
        raise SystemExit("Unexpected runner digest")
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "parity.py"
        path.write_bytes(data)
        compare = runpy.run_path(str(path))["compare_results"]
        base = {"exit": 1, "stdout": "", "stderr": "first\nsecond\n", "tree": {"x": "0" * 64}}
        if compare(base, base):
            raise SystemExit("Identity failed")
        for prefix, changed in [
            ("tree: missing in candidate:", dict(tree={})),
            ("tree: extra in candidate:", dict(tree={**base["tree"], "y": "1" * 64})),
            ("tree: bytes differ:", dict(tree={"x": "1" * 64})),
            ("stderr line", dict(stderr="second\nfirst\n")),
            ("exit:", dict(exit=0)),
        ]:
            diffs = compare(base, dict(base, **changed))
            if len(diffs) != 1 or not diffs[0].startswith(prefix):
                raise SystemExit(f"Failed to isolate mutation {prefix}: {diffs}")
        print("Pinned legacy comparator rejected all five isolated mutations")


if __name__ == "__main__":
    main()
