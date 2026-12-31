#!/usr/bin/env python3
"""Tests for differential host comparison and its provenance boundary."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CASE = Path(__file__).resolve().parent
RUN = CASE / "compare_hosts.py"
SPEC = importlib.util.spec_from_file_location("compare_hosts", RUN)
compare_hosts = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(compare_hosts)


class CompareHostsTests(unittest.TestCase):
    def metadata(self, base: Path, label: str, revision: str, adapter: str, toolchain: str) -> Path:
        path = base / f"{label}.json"
        path.write_text(json.dumps({
            "repository": f"https://example.test/{label}.git",
            "revision": revision * 40,
            "toolchain": toolchain,
            "adapter_revision": adapter * 40,
            "dirty": False,
            "adapter_dirty": False,
        }), encoding="utf-8")
        return path

    def content(self, base: Path) -> Path:
        content = base / "content"
        content.mkdir()
        (content / "page.bmark").write_bytes(b"original input\n")
        (content / "empty").mkdir()
        return content

    def fake_adapter(self, base: Path, content: Path) -> Path:
        adapter = base / "fake_adapter.py"
        adapter.write_text(f'''#!/usr/bin/env python3
import argparse, pathlib, sys, time
p = argparse.ArgumentParser()
p.add_argument("mode")
p.add_argument("--content-root", required=True)
p.add_argument("--output-dir", required=True)
p.add_argument("--publication-dir", required=True)
a = p.parse_args()
content = pathlib.Path(a.content_root)
out = pathlib.Path(a.output_dir)
pub = pathlib.Path(a.publication_dir)
if a.mode == "timeout":
 time.sleep(2)
if a.mode == "mutate-source":
 pathlib.Path({str(content / 'page.bmark')!r}).write_bytes(b"changed during comparison")
payload = content.joinpath("page.bmark").read_bytes()
if a.mode == "reject":
 sys.stderr.buffer.write(b'[{{"code":"ETYPE","path":"page.bmark","start":0,"end":1,"message":"no"}}]\\n')
 sys.exit(1)
if a.mode == "error":
 sys.exit(2)
if a.mode == "stdout":
 print("noise")
if a.mode == "paths":
 payload = str(content).encode("utf-8")
if a.mode == "different":
 payload += b"different"
(out / "body.json").write_bytes(payload)
pub.mkdir()
(pub / "index.html").write_bytes(payload)
if a.mode == "unsafe":
 (out / "link").symlink_to(content / "page.bmark")
sys.exit(0)
''', encoding="utf-8")
        adapter.chmod(0o755)
        return adapter

    def execute(self, base: Path, blood_mode: str, zig_mode: str, timeout: float = 5):
        content = self.content(base)
        adapter = self.fake_adapter(base, content)
        blood_metadata = self.metadata(base, "blood", "1", "a", "Blood 0.0.28")
        zig_metadata = self.metadata(base, "zig", "2", "b", "Zig 0.17.1")
        actual = base / "actual"
        result = compare_hosts.compare(
            content, actual,
            [sys.executable, str(adapter), blood_mode],
            [sys.executable, str(adapter), zig_mode],
            blood_metadata, zig_metadata, timeout=timeout,
        )
        return result, actual, content

    def report(self, actual: Path) -> tuple[dict, str]:
        raw = (actual / "provenance.json").read_text(encoding="utf-8")
        return json.loads(raw), raw

    def test_match_uses_frozen_inputs_and_shareable_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            result, actual, content = self.execute(base, "mutate-source", "mutate-source")
            report, raw = self.report(actual)
            self.assertEqual(result, "match")
            self.assertEqual((content / "page.bmark").read_bytes(), b"changed during comparison")
            self.assertEqual(report["result"], "match")
            self.assertEqual(report["legacy_parity"], "not-evaluated")
            self.assertEqual(report["blood"]["revision"], "1" * 40)
            self.assertEqual(report["zig"]["toolchain"], "Zig 0.17.1")
            self.assertEqual(report["blood"]["adapter_repository"], compare_hosts.ADAPTER_REPOSITORY)
            self.assertIs(report["blood"]["dirty"], False)
            self.assertIs(report["zig"]["adapter_dirty"], False)
            self.assertEqual(report["inputs"]["directories"], ["empty"])
            self.assertEqual(
                report["inputs"]["files"],
                [{"path": "page.bmark", "sha256": hashlib.sha256(b"original input\n").hexdigest()}],
            )
            self.assertNotIn(str(content), raw)
            self.assertNotIn(str(actual), raw)
            self.assertNotIn(str(base / "fake_adapter.py"), raw)
            self.assertEqual((actual / "blood/artifacts/body.json").read_bytes(),
                             (actual / "zig/artifacts/body.json").read_bytes())

    def test_identical_absolute_paths_do_not_create_false_differences(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            result, actual, _ = self.execute(Path(temp), "paths", "paths")
            self.assertEqual(result, "match")
            self.assertEqual((actual / "blood/artifacts/body.json").read_bytes(),
                             (actual / "zig/artifacts/body.json").read_bytes())

    def test_content_failure_streams_are_compared(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            result, actual, _ = self.execute(Path(temp), "reject", "reject")
            self.assertEqual(result, "match")
            self.assertEqual(json.loads((actual / "blood/status.json").read_bytes())["exit_code"], 1)
            self.assertEqual((actual / "blood/stderr").read_bytes(), (actual / "zig/stderr").read_bytes())
            self.assertFalse((actual / "blood/publication").exists())

    def test_different_output_is_not_a_match(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            result, actual, _ = self.execute(Path(temp), "same", "different")
            report, _ = self.report(actual)
            self.assertEqual(result, "different")
            self.assertEqual(report["result"], "different")
            self.assertEqual(report["errors"], [])

    def test_adapter_failures_are_errors(self) -> None:
        for mode in ("error", "stdout", "unsafe", "timeout"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temp:
                result, actual, _ = self.execute(Path(temp), mode, mode, timeout=1)
                report, _ = self.report(actual)
                self.assertEqual(result, "error")
                self.assertEqual(report["result"], "error")
                self.assertTrue(report["errors"])

    def test_invalid_metadata_precedes_adapter_invocation(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            content = self.content(base)
            blood = self.metadata(base, "blood", "1", "a", "Blood 0.0.28")
            zig = self.metadata(base, "zig", "2", "b", "Zig 0.17.1")
            data = json.loads(blood.read_text(encoding="utf-8"))
            data["revision"] = "short"
            blood.write_text(json.dumps(data), encoding="utf-8")
            marker = base / "started"
            adapter = base / "marker.py"
            adapter.write_text(f"from pathlib import Path; Path({str(marker)!r}).touch()", encoding="utf-8")
            actual = base / "actual"
            with self.assertRaises(ValueError):
                compare_hosts.compare(content, actual, [sys.executable, str(adapter)],
                                      [sys.executable, str(adapter)], blood, zig)
            self.assertFalse(marker.exists())
            self.assertFalse(actual.exists())

    def test_dirty_metadata_is_boolean_and_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = self.metadata(Path(temp), "blood", "1", "a", "Blood 0.0.28")
            data = json.loads(path.read_text(encoding="utf-8"))
            data["dirty"] = "false"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "dirty must be boolean"):
                compare_hosts.load_metadata(path)
            data["dirty"] = True
            data["adapter_dirty"] = True
            path.write_text(json.dumps(data), encoding="utf-8")
            loaded = compare_hosts.load_metadata(path)
            self.assertIs(loaded["dirty"], True)
            self.assertIs(loaded["adapter_dirty"], True)

    def test_existing_actual_precedes_adapter_invocation(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            content = self.content(base)
            blood = self.metadata(base, "blood", "1", "a", "Blood 0.0.28")
            zig = self.metadata(base, "zig", "2", "b", "Zig 0.17.1")
            marker = base / "started"
            adapter = base / "marker.py"
            adapter.write_text(f"from pathlib import Path; Path({str(marker)!r}).touch()", encoding="utf-8")
            actual = base / "actual"
            actual.mkdir()
            with self.assertRaises(ValueError):
                compare_hosts.compare(content, actual, [sys.executable, str(adapter)],
                                      [sys.executable, str(adapter)], blood, zig)
            self.assertFalse(marker.exists())

    def test_nonpositive_timeout_precedes_io(self) -> None:
        with self.assertRaisesRegex(ValueError, "timeout must be positive"):
            compare_hosts.compare(
                Path("unused-content"), Path("unused-actual"), ["blood"], ["zig"],
                Path("unused-blood"), Path("unused-zig"), timeout=0,
            )

    def test_command_line_entry_point(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            content = self.content(base)
            adapter = self.fake_adapter(base, content)
            blood = self.metadata(base, "blood", "1", "a", "Blood 0.0.28")
            zig = self.metadata(base, "zig", "2", "b", "Zig 0.17.1")
            actual = base / "actual"
            proc = subprocess.run([
                sys.executable, str(RUN), "--content-root", str(content), "--actual", str(actual),
                "--blood-adapter", f"{sys.executable} {adapter} same",
                "--zig-adapter", f"{sys.executable} {adapter} same",
                "--blood-metadata", str(blood), "--zig-metadata", str(zig),
            ], capture_output=True, timeout=30, check=False)
            self.assertEqual(proc.returncode, 0, proc.stderr.decode(errors="replace"))
            self.assertIn(b"host comparison: match", proc.stdout)
            self.assertTrue((actual / "provenance.json").is_file())


if __name__ == "__main__":
    unittest.main()
