#!/usr/bin/env python3
"""Mutation and subprocess tests for the InlineMarkdown fixture runner."""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


CASE = Path(__file__).resolve().parent
RUN = CASE / "run.py"
SPEC = importlib.util.spec_from_file_location("inline_contract_run", RUN)
run = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(run)


def fixtures() -> list[dict]:
    return json.loads((CASE / "fixtures.json").read_text(encoding="utf-8"))


class InlineContractTests(unittest.TestCase):
    def test_fixture_offsets_and_source_maps(self) -> None:
        accepts, rejects = run.validate_fixtures(fixtures())
        self.assertEqual((len(accepts), len(rejects)), (5, 6))
        by_name = {item["name"]: item for item in rejects}
        line = by_name["line-ending"]["diagnostic"]
        page = run.source_page("one\ntwo").encode("utf-8")
        self.assertEqual(page[line["start"]:line["end"]], b"\\n")
        multibyte = by_name["multibyte-link"]["diagnostic"]
        page = run.source_page("雪 [label](https://example.test/)").encode("utf-8")
        self.assertEqual(page[multibyte["start"]:multibyte["end"]], b"[label](https://example.test/)")
        self.assertEqual(multibyte["markdown_start"], len("雪 ".encode("utf-8")))

    def test_original_offset_mutation_fails(self) -> None:
        changed = copy.deepcopy(fixtures())
        item = next(item for item in changed if item["name"] == "multibyte-link")
        item["diagnostic"]["start"] += 1
        with self.assertRaisesRegex(ValueError, "original byte span mismatch"):
            run.validate_fixtures(changed)

    def test_decoded_offset_mutation_fails(self) -> None:
        changed = copy.deepcopy(fixtures())
        item = next(item for item in changed if item["name"] == "line-ending")
        item["diagnostic"]["markdown_start"] = 2
        with self.assertRaisesRegex(ValueError, "decoded Markdown span mismatch"):
            run.validate_fixtures(changed)

    def fake_binary(self, base: Path, mode: str) -> Path:
        binary = base / f"fake-{mode}.py"
        binary.write_text(f'''#!/usr/bin/env python3
import importlib.util, json, pathlib, sys
spec = importlib.util.spec_from_file_location("inline_run", {str(RUN)!r})
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
items = json.loads(pathlib.Path({str(CASE / 'fixtures.json')!r}).read_text(encoding="utf-8"))
page = pathlib.Path(sys.argv[1]).read_bytes()
item = next(item for item in items if module.source_page(item["source"]).encode("utf-8") == page)
if item["status"] == "reject":
 d = item["diagnostic"]
 record = {{"code": d["code"], "path": "page.bmark", "start": d["start"], "end": d["end"], "message": d["message"]}}
 mode = {mode!r}
 if mode == "code": record["code"] = "EWRONG"
 if mode == "span": record["start"] += 1
 if mode == "message": record["message"] += "!"
 sys.stderr.buffer.write(json.dumps([record], ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\\n")
 sys.exit(1)
body = {{"blocks": [{{}}, {{"kind": "paragraph", "children": item["inline"]}}]}}
heading = '<h1 id="inline-contract">Inline Contract</h1>\\n'
html = heading + '<p>' + item["html"] + '</p>\\n'
records = [json.dumps(body, ensure_ascii=False), "{{}}", "{{}}", "{{}}", json.dumps(html, ensure_ascii=False)]
sys.stdout.write("\\n".join(records) + "\\n")
''', encoding="utf-8")
        binary.chmod(0o755)
        return binary

    def run_binary(self, binary: Path) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(RUN), "--binary", str(binary)],
            capture_output=True, timeout=30, check=False,
        )

    def test_candidate_subprocess_accepts_exact_diagnostics(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            proc = self.run_binary(self.fake_binary(Path(temp), "exact"))
        self.assertEqual(proc.returncode, 0, proc.stderr.decode(errors="replace"))
        self.assertIn(b"candidate passed all 11 cases", proc.stdout)

    def test_candidate_subprocess_rejects_diagnostic_mutations(self) -> None:
        for mode in ("code", "span", "message"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temp:
                proc = self.run_binary(self.fake_binary(Path(temp), mode))
                self.assertEqual(proc.returncode, 1)
                self.assertIn(b"candidate diagnostic mismatch", proc.stderr)


if __name__ == "__main__":
    unittest.main()
