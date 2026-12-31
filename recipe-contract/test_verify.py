#!/usr/bin/env python3
"""Mutation tests for the offline recipe fixture verifier."""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CASE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("recipe_verify", CASE / "verify.py")
assert SPEC is not None and SPEC.loader is not None
verify = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verify)


class RecipeFixtureMutations(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="recipe-verify-")
        self.cases = Path(self.temp.name) / "cases"
        shutil.copytree(CASE / "cases", self.cases)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def read_json(self, case: str) -> dict:
        return json.loads((self.cases / case / "expected.json").read_text(encoding="utf-8"))

    def write_json(self, case: str, value: dict) -> None:
        (self.cases / case / "expected.json").write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    def assert_rejected(self) -> None:
        with self.assertRaises(verify.VerificationError):
            verify.verify_tree(self.cases)

    def test_baseline_passes(self) -> None:
        self.assertEqual(verify.verify_tree(self.cases), len(verify.REQUIRED_CASES))

    def test_cli_baseline_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(CASE / "verify.py")],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"{len(verify.REQUIRED_CASES)} recipe fixture cases pass", result.stdout)

    def test_diagnostic_span_mutation(self) -> None:
        expected = self.read_json("empty-timer")
        expected["diagnostics"][0]["start"] += 1
        self.write_json("empty-timer", expected)
        self.assert_rejected()

    def test_diagnostic_span_text_mutation(self) -> None:
        expected = self.read_json("empty-timer")
        expected["diagnostics"][0]["span_text"] = "!"
        self.write_json("empty-timer", expected)
        self.assert_rejected()

    def test_invalid_page_id_reason_mutation(self) -> None:
        expected = self.read_json("recipe-ref-invalid-id")
        expected["diagnostics"][0]["message"] = 'recipe reference target "sauces/Hollandaise" not found in the page graph'
        self.write_json("recipe-ref-invalid-id", expected)
        self.assert_rejected()

    def test_missing_post_adapter_artifact(self) -> None:
        expected = self.read_json("recipe-ref-missing")
        del expected["recipe"]["facet_path"]
        self.write_json("recipe-ref-missing", expected)
        self.assert_rejected()

    def test_warning_message_mutation(self) -> None:
        expected = self.read_json("unclosed-braces")
        expected["diagnostics"][0]["message"] = "unclosed-braces: unclosed `{` (no `}` on the line)"
        self.write_json("unclosed-braces", expected)
        self.assert_rejected()

    def test_fatal_message_mutation(self) -> None:
        expected = self.read_json("empty-timer")
        expected["diagnostics"][0]["message"] = "Cooklang refused the body"
        self.write_json("empty-timer", expected)
        self.assert_rejected()

    def test_mapping_check_mutation(self) -> None:
        expected = self.read_json("source-map")
        expected["mapping_checks"][0]["start"] += 1
        self.write_json("source-map", expected)
        self.assert_rejected()

    def test_frontmatter_adapter_flag_mutation(self) -> None:
        expected = self.read_json("frontmatter")
        expected["adapter_invoked"] = True
        self.write_json("frontmatter", expected)
        self.assert_rejected()

    def test_noncanonical_recipe_node(self) -> None:
        path = self.cases / "preparation-timer/expected/recipe-node.json"
        node = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps(node, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self.assert_rejected()

    def test_facet_mutation(self) -> None:
        path = self.cases / "preparation-timer/expected/facet.json"
        facet = json.loads(path.read_text(encoding="utf-8"))
        facet["ingredients"][0]["quantity"]["amount"] = "2"
        path.write_bytes(verify.canonical_bytes(facet))
        self.assert_rejected()

    def test_html_mutation(self) -> None:
        path = self.cases / "preparation-timer/expected/page.html"
        path.write_bytes(path.read_bytes().replace(b"onion", b"onions", 1))
        self.assert_rejected()

    def test_adapter_markdown_mutation(self) -> None:
        path = self.cases / "preparation-timer/expected/adapter.md"
        path.write_bytes(path.read_bytes().replace(b"minutes", b"hours", 1))
        self.assert_rejected()

    def test_heading_id_mutation(self) -> None:
        path = self.cases / "preparation-timer/expected/recipe-node.json"
        node = json.loads(path.read_text(encoding="utf-8"))
        node["blocks"][0]["id"] = "wrong"
        path.write_bytes(verify.canonical_bytes(node))
        self.assert_rejected()

    def test_link_destination_mutation(self) -> None:
        path = self.cases / "recipe-reference/expected/recipe-node.json"
        node = json.loads(path.read_text(encoding="utf-8"))
        node["blocks"][1]["items"][0]["children"][0]["children"][0]["destination"] = "/elsewhere/"
        path.write_bytes(verify.canonical_bytes(node))
        self.assert_rejected()

    def test_graph_edge_span_mutation(self) -> None:
        path = self.cases / "recipe-reference/expected/dependencies.json"
        graph = json.loads(path.read_text(encoding="utf-8"))
        graph["edges"][0]["at"]["start"] += 1
        path.write_bytes(verify.canonical_bytes(graph))
        self.assert_rejected()

    def test_page_metadata_mutation(self) -> None:
        expected = self.read_json("preparation-timer")
        expected["page"]["id"] = "other"
        self.write_json("preparation-timer", expected)
        self.assert_rejected()

    def test_literal_text_mutation(self) -> None:
        expected = self.read_json("preparation-timer")
        expected["recipe"]["text"] = expected["recipe"]["text"].replace("onion", "shallot")
        self.write_json("preparation-timer", expected)
        self.assert_rejected()

    def test_extra_expected_artifact(self) -> None:
        (self.cases / "preparation-timer/expected/extra.json").write_text("{}\n", encoding="utf-8")
        self.assert_rejected()

    def test_missing_case(self) -> None:
        shutil.rmtree(self.cases / "source-map")
        self.assert_rejected()


if __name__ == "__main__":
    unittest.main()
