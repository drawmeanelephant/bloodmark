#!/usr/bin/env python3
"""Fake-adapter and mutation tests for the publication case runner."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

CASE = Path(__file__).resolve().parent
RUN = CASE / "run.py"
SPEC = importlib.util.spec_from_file_location("publication_case_run", RUN)
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)


class PublicationRunnerTests(unittest.TestCase):
    def fake_adapter(self, base: Path) -> Path:
        adapter = base / "fake_adapter.py"
        adapter.write_text(f'''#!/usr/bin/env python3
import argparse, importlib.util, json, pathlib, shutil, sys, time
spec = importlib.util.spec_from_file_location("publication_run", {str(RUN)!r})
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
p = argparse.ArgumentParser()
p.add_argument("mode")
p.add_argument("--content-root", required=True)
p.add_argument("--output-dir", required=True)
p.add_argument("--publication-dir", required=True)
a = p.parse_args()
content = pathlib.Path(a.content_root)
out = pathlib.Path(a.output_dir)
pub = pathlib.Path(a.publication_dir)
fixtures = pathlib.Path({str(CASE)!r})
source = (content / "source.bmark").read_bytes()
case = next(path for path in (fixtures / "cases").iterdir() if path.is_dir() and (path / "source.bmark").read_bytes() == source)
expected = json.loads((case / "expected.json").read_text(encoding="utf-8"))
if (content / "expected.json").exists() or (content / "expected").exists():
 sys.exit(2)
if a.mode == "stdout":
 print("noise")
if a.mode == "timeout" and case.name == "citation-source-duplicate":
 time.sleep(2)
if expected["exit_code"] == 1:
 if a.mode == "publication" and case.name == "include-cycle":
  pub.mkdir(); (pub / "new.html").write_bytes(b"new")
 if a.mode == "failure-artifact" and case.name == "include-cycle":
  (out / "unexpected.json").write_bytes(b"{{}}\\n")
 if a.mode == "missing-artifact-directory" and case.name == "include-cycle":
  shutil.rmtree(out)
 if a.mode == "empty-directory" and case.name == "include-cycle":
  pub.mkdir(); (pub / "empty").mkdir()
 error = module.diagnostic_stderr(expected)
 if a.mode == "diagnostic" and case.name == "include-cycle":
  error = error.replace(b"EINCLUDE", b"EWRONG", 1)
 sys.stderr.buffer.write(error)
 sys.exit(1)
if expected["diagnostics"]:
 error = module.diagnostic_stderr(expected)
 if a.mode == "warning" and case.name == "external-url-warnings":
  error = error.replace(b"WEXTERNAL", b"EWRONG", 1)
 sys.stderr.buffer.write(error)
for name in expected["artifacts"]:
 shutil.copyfile(case / "expected" / name, out / name)
report = {{key: expected[key] for key in ("page_url", "asset_url") if key in expected}}
if a.mode == "route":
 report["page_url"] = "/wrong/"
(out / "report.json").write_bytes(module.canonical_bytes(report))
page = pub / expected["page_path"]
page.parent.mkdir(parents=True, exist_ok=True)
page.write_bytes(b"candidate shell")
if a.mode == "page-directory":
 page.unlink(); page.mkdir()
if "asset_output" in expected:
 relative = expected["asset_output"].removeprefix("_assets/")
 asset = pub / expected["asset_output"]
 asset.parent.mkdir(parents=True, exist_ok=True)
 shutil.copyfile(content / relative, asset)
if a.mode == "artifact":
 (out / "dependencies.json").write_bytes(b"{{}}\\n")
if a.mode == "empty-directory":
 (pub / "empty").mkdir()
if a.mode == "shell":
 (pub / "_bloodmark").mkdir()
 (pub / "_bloodmark" / "site-v1.css").write_bytes(b"css")
if a.mode == "shell-island":
 (pub / "_bloodmark").mkdir()
 (pub / "_bloodmark" / "site-v1.css").write_bytes(b"css")
 (pub / "_bloodmark" / "islands-v1.js").write_bytes(b"js")
if a.mode == "shell-invalid":
 (pub / "_bloodmark").mkdir()
 (pub / "_bloodmark" / "unexpected.js").write_bytes(b"js")
sys.exit(0)
''', encoding="utf-8")
        adapter.chmod(0o755)
        return adapter

    def run_adapter(self, adapter: Path, mode: str, timeout: float = 5) -> list[str]:
        return runner.run([sys.executable, str(adapter), mode], timeout=timeout)

    def test_exact_adapter_passes_every_case(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            adapter = self.fake_adapter(Path(temp))
            self.assertEqual(self.run_adapter(adapter, "exact"), [])

    def test_render_assets_must_match_the_published_shell_inventory(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            adapter = self.fake_adapter(Path(temp))
            for mode in ("shell", "shell-island"):
                with self.subTest(mode=mode):
                    self.assertEqual(self.run_adapter(adapter, mode), [])
            errors = self.run_adapter(adapter, "shell-invalid")
            self.assertTrue(any("invalid render asset inventory" in error for error in errors), errors)

    def test_adapter_mutations_are_failures(self) -> None:
        expectations = {
            "diagnostic": "stderr differs",
            "warning": "stderr differs",
            "artifact": "bytes differ in dependencies.json",
            "publication": "failure created a publication tree",
            "failure-artifact": "failure emitted artifact paths",
            "missing-artifact-directory": "failure missing artifact directory",
            "route": "publication URL report differs",
            "page-directory": "publication path is not a file",
            "empty-directory": "publication inventory differs",
            "stdout": "unexpected stdout",
        }
        with tempfile.TemporaryDirectory() as temp:
            adapter = self.fake_adapter(Path(temp))
            for mode, expected in expectations.items():
                with self.subTest(mode=mode):
                    errors = self.run_adapter(adapter, mode)
                    self.assertTrue(any(expected in error for error in errors), errors)

    def test_command_line_entry_point(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            adapter = self.fake_adapter(Path(temp))
            proc = subprocess.run(
                [sys.executable, str(RUN), "--", sys.executable, str(adapter), "exact"],
                capture_output=True, timeout=30, check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stderr.decode(errors="replace"))
        count = len([path for path in (CASE / "cases").iterdir() if path.is_dir()])
        self.assertIn(f"publication adapter passed all {count} cases".encode(), proc.stdout)

    def test_timeout_is_a_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            adapter = self.fake_adapter(Path(temp))
            errors = self.run_adapter(adapter, "timeout", timeout=1)
        self.assertTrue(any("timed out" in error for error in errors), errors)

    def test_verification_precedes_adapter_invocation(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "publication-cases"
            shutil.copytree(CASE, root)
            shutil.copytree(CASE.parent / "ir-contract", base / "ir-contract")
            manifest = root / "manifest.json"
            data = json.loads(manifest.read_text(encoding="utf-8"))
            data["files"][0]["size"] += 1
            manifest.write_text(json.dumps(data), encoding="utf-8")
            marker = base / "started"
            adapter = base / "marker.py"
            adapter.write_text(f"from pathlib import Path; Path({str(marker)!r}).touch()", encoding="utf-8")
            errors = runner.run([sys.executable, str(adapter)], root=root)
            self.assertFalse(marker.exists())
            self.assertTrue(any("verification failed before adapter invocation" in error for error in errors), errors)

    def test_asset_expectation_points_to_whole_figure_record(self) -> None:
        case = CASE / "cases" / "route-and-asset-url"
        source = (case / "source.bmark").read_bytes()
        figure = 'Figure { src: "asset:img/a & 雪%20.png", alt: "Snow", caption: "Image" }'.encode("utf-8")
        self.assertEqual(source.index(figure), 169)
        graph = json.loads((case / "expected" / "dependencies.json").read_bytes())
        self.assertEqual(graph["edges"][0]["at"], {"path": "source.bmark", "start": 169, "end": 242})
        self.assertEqual(source[169:242], figure)


if __name__ == "__main__":
    unittest.main()
