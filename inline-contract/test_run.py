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
TEST = Path(__file__).resolve()
RUN = CASE / "run.py"
SPEC = importlib.util.spec_from_file_location("inline_contract_run", RUN)
run = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(run)
IR = CASE.parent / "ir-contract"
sys.path.insert(0, str(IR))
from check_semantics import _walk, canonical_bytes


def fixtures() -> list[dict]:
    return json.loads((CASE / "fixtures.json").read_text(encoding="utf-8"))


def expected_body(item: dict) -> dict:
    return {
        "format": "bloodmark-body/1",
        "page": "inline-contract",
        "blocks": [
            {
                "kind": "heading",
                "level": 1,
                "id": "inline-contract",
                "children": [{"kind": "text", "text": "Inline Contract"}],
            },
            {"kind": "paragraph", "children": item["inline"]},
        ],
        "endnotes": [],
    }


def origin(start: int, end: int) -> dict:
    return {
        "span": {"path": "page.bmark", "start": start, "end": end},
        "include_chain": [],
    }


def fake_provenance(body: dict, page: bytes, item: dict) -> dict:
    document = (page.index(b"Document {"), page.rindex(b"}") + 1)
    page_id_token = b'"inline-contract"'
    page_id_start = page.index(page_id_token)
    page_id = (page_id_start, page_id_start + len(page_id_token))

    heading_start = page.index(b"Heading {")
    heading = (heading_start, page.index(b"\n", heading_start) - 1)
    level_start = page.index(b"1", page.index(b"level:", heading_start) + len(b"level:"))
    level = (level_start, level_start + 1)
    heading_id_start = page.index(page_id_token, heading_start)
    heading_id = (heading_id_start, heading_id_start + len(page_id_token))
    heading_text_token = b'"Inline Contract"'
    heading_text_start = page.index(heading_text_token, heading_start)
    heading_text = (heading_text_start, heading_text_start + len(heading_text_token))

    paragraph_start = page.index(b"Paragraph {")
    paragraph = (paragraph_start, page.index(b"\n", paragraph_start) - 1)
    inline_start = page.index(b"InlineMarkdown {", paragraph_start)
    literal = run.escaped_blood(item["source"]).encode("utf-8")
    literal_start = page.index(literal, inline_start)
    inline_literal = (literal_start, literal_start + len(literal))

    entries = []
    pointers = (pair for pair in _walk(body) if not isinstance(pair[1], list))
    for pointer, _ in sorted(pointers, key=lambda pair: pair[0].encode("utf-8")):
        if pointer in ("", "/format"):
            span = document
        elif pointer == "/page":
            span = page_id
        elif pointer in ("/blocks/0", "/blocks/0/kind"):
            span = heading
        elif pointer == "/blocks/0/level":
            span = level
        elif pointer == "/blocks/0/id":
            span = heading_id
        elif pointer.startswith("/blocks/0/children/0"):
            span = heading_text
        elif pointer in ("/blocks/1", "/blocks/1/kind"):
            span = paragraph
        elif pointer.startswith("/blocks/1/children/"):
            span = inline_literal
        else:
            raise AssertionError(f"unmapped fake provenance pointer: {pointer}")
        entries.append({"pointer": pointer, "origins": [origin(*span)]})
    return {
        "format": "bloodmark-provenance/1",
        "page": body["page"],
        "entries": entries,
    }


def fake_artifacts(item: dict, page: bytes, mode: str = "exact") -> dict[str, bytes]:
    body = expected_body(item)
    if mode == "root":
        body["page"] = "other"
    elif mode == "level-type":
        body["blocks"][0]["level"] = True
    elif mode == "heading":
        body["blocks"][0]["children"][0]["text"] = "Wrong"
    elif mode == "paragraph":
        body["blocks"][1]["children"] = []
    provenance = fake_provenance(body, page, item)
    dependencies = {
        "format": "bloodmark-dependencies/1",
        "nodes": [{"kind": "page", "id": "inline-contract"}],
        "edges": [],
    }
    sources = {"format": "bloodmark-sources/1", "sources": []}
    heading = '<h1 id="inline-contract">Inline Contract</h1>\n'
    html = heading + "<p>" + item["html"] + "</p>\n"

    if mode == "provenance-pointer":
        provenance["entries"].pop()
    elif mode == "provenance-origin":
        provenance["entries"][0]["origins"] = []
    elif mode == "graph":
        dependencies["nodes"] = []
    elif mode == "sources":
        sources["sources"] = [{
            "id": "extra", "title": "Extra", "author": "Author",
            "url": "https://example.test/",
        }]
    elif mode == "html":
        html += "extra"

    artifacts = {
        "body.json": canonical_bytes(body),
        "provenance.json": canonical_bytes(provenance),
        "dependencies.json": canonical_bytes(dependencies),
        "sources.json": canonical_bytes(sources),
        "html.html": html.encode("utf-8"),
    }
    if mode == "noncanonical":
        artifacts["dependencies.json"] = json.dumps(
            dependencies, ensure_ascii=False, separators=(", ", ": ")
        ).encode("utf-8") + b"\n"
    return artifacts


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
spec = importlib.util.spec_from_file_location("inline_fake_test", {str(TEST)!r})
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
items = json.loads(pathlib.Path({str(CASE / 'fixtures.json')!r}).read_text(encoding="utf-8"))
page = pathlib.Path(sys.argv[1]).read_bytes()
item = next(item for item in items if module.run.source_page(item["source"]).encode("utf-8") == page)
mode = {mode!r}
if item["status"] == "reject":
 d = item["diagnostic"]
 record = {{"code": d["code"], "path": "page.bmark", "start": d["start"], "end": d["end"], "message": d["message"]}}
 if mode == "code": record["code"] = "EWRONG"
 if mode == "span": record["start"] += 1
 if mode == "message": record["message"] += "!"
 sys.stderr.buffer.write(json.dumps([record], ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\\n")
 sys.exit(1)
artifacts = module.fake_artifacts(item, page, mode)
records = [artifacts[name] for name in ("body.json", "provenance.json", "dependencies.json", "sources.json")]
records.append(json.dumps(artifacts["html.html"].decode("utf-8"), ensure_ascii=False).encode("utf-8") + b"\\n")
sys.stdout.buffer.write(b"".join(records))
''', encoding="utf-8")
        binary.chmod(0o755)
        return binary

    def run_binary(self, binary: Path) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(RUN), "--binary", str(binary)],
            capture_output=True, timeout=30, check=False,
        )

    def test_candidate_artifact_inventory_mutations_fail(self) -> None:
        item = next(item for item in fixtures() if item["status"] == "accept")
        page = run.source_page(item["source"]).encode("utf-8")
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            for name, data in fake_artifacts(item, page).items():
                (output / name).write_bytes(data)
            run.validate_candidate_artifacts(output, item)
            (output / "extra").write_bytes(b"extra")
            with self.assertRaisesRegex(ValueError, "artifact inventory mismatch"):
                run.validate_candidate_artifacts(output, item)
            (output / "extra").unlink()
            (output / "sources.json").unlink()
            with self.assertRaisesRegex(ValueError, "artifact inventory mismatch"):
                run.validate_candidate_artifacts(output, item)

    def test_candidate_subprocess_accepts_complete_artifacts(self) -> None:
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

    def test_candidate_subprocess_rejects_artifact_mutations(self) -> None:
        expectations = {
            "root": b"candidate IR mismatch",
            "level-type": b"candidate IR mismatch",
            "heading": b"candidate IR mismatch",
            "paragraph": b"candidate IR mismatch",
            "provenance-pointer": b"missing provenance coverage",
            "provenance-origin": b"origins must be nonempty",
            "graph": b"candidate dependency graph mismatch",
            "sources": b"candidate source registry mismatch",
            "noncanonical": b"not canonically serialized",
            "html": b"candidate HTML mismatch",
        }
        for mode, error in expectations.items():
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temp:
                proc = self.run_binary(self.fake_binary(Path(temp), mode))
                self.assertEqual(proc.returncode, 1)
                self.assertIn(error, proc.stderr)


if __name__ == "__main__":
    unittest.main()
