"""Run the candidate contract checks from any working directory."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parent
for command in [
    ("check_goldens.py",),
    ("parser-contract/verify_fixtures.py",),
    ("parser-contract/conformance.py", "--self-test"),
    ("inline-contract/run.py",),
    ("-m", "unittest", "inline-contract/test_run.py"),
    ("upstream/tools/verify.py",),
    ("-m", "unittest", "upstream/tools/test_run.py"),
    ("publication-cases/verify.py",),
    ("-m", "unittest", "publication-cases/test_run.py"),
    ("ir-contract/validate.py",),
    ("ir-contract/roundtrip/check.py",),
    ("-m", "unittest", "discover", "-s", "ir-contract"),
    ("acceptance/recovery_verify.py",),
    ("acceptance/recovery_build_verify.py",),
    ("acceptance/recovery_failure_verify.py",),
    ("acceptance/recovery_scenarios.py",),
    ("acceptance/compare.py", "--self-test"),
    ("acceptance/run.py", "--self-test"),
    ("-m", "unittest", "host-checks/test_compare_hosts.py"),
]:
    subprocess.run([sys.executable, "-B", *command], cwd=root, check=True)
subprocess.run(["node", "render-contract/test-accessibility.cjs"], cwd=root, check=True)
print("Contract checks passed. No host compiler was invoked.")
