"""Mutation tests for the hand-authored canonical IR fixture set."""
from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from check_relations import validate_endnotes
from check_semantics import SemanticError, canonical_bytes, load_json
from check_fixtures import FIXTURES, load_checker
from fixture_checks import validate_raw

ROOT = Path(__file__).parent


def reverse_object_keys(value):
    if isinstance(value, dict):
        return {key: reverse_object_keys(value[key]) for key in reversed(list(value))}
    if isinstance(value, list):
        return [reverse_object_keys(item) for item in value]
    return value


def baseline(name):
    checker = load_checker(name)
    artifacts, inputs = checker.check_case()
    raw = {artifact: canonical_bytes(artifacts[artifact]) for artifact in checker.ARTIFACTS}
    return checker, artifacts, inputs, raw


def validate_modified(checker, artifacts, inputs, name, value):
    raw = {artifact: canonical_bytes(artifacts[artifact]) for artifact in checker.ARTIFACTS}
    raw[name] = canonical_bytes(value)
    return validate_raw(checker.CASE, raw, checker.PAIRS, inputs)


class FixtureTests(unittest.TestCase):
    def test_all_canonical_fixture_checkers_pass(self):
        for name in FIXTURES:
            with self.subTest(fixture=name):
                checker = load_checker(name)
                checker.check_case()

    def test_mutated_page_scalar_fails_fixture_check(self):
        for name in FIXTURES:
            checker, artifacts, inputs, raw = baseline(name)
            for body_name, provenance_name in checker.PAIRS:
                with self.subTest(fixture=name, pair=body_name):
                    modified = copy.deepcopy(artifacts)
                    modified[body_name]["page"] = "mutated"
                    modified[provenance_name]["page"] = "mutated"
                    changed_raw = dict(raw)
                    changed_raw[body_name] = canonical_bytes(modified[body_name])
                    changed_raw[provenance_name] = canonical_bytes(modified[provenance_name])
                    validated = validate_raw(checker.CASE, changed_raw, checker.PAIRS, inputs)
                    with self.assertRaisesRegex(SemanticError, "unexpected .*page id"):
                        checker.check_artifacts(validated, inputs)

    def test_missing_and_extra_provenance_pointers_fail(self):
        checker, artifacts, inputs, _ = baseline("escapes")

        provenance = copy.deepcopy(artifacts["provenance"])
        provenance["entries"] = [
            entry for entry in provenance["entries"]
            if entry["pointer"] != "/blocks/1/children/0/text"
        ]
        with self.assertRaisesRegex(SemanticError, "missing provenance coverage"):
            validate_modified(checker, artifacts, inputs, "provenance", provenance)

        provenance = copy.deepcopy(artifacts["provenance"])
        extra = copy.deepcopy(provenance["entries"][0])
        extra["pointer"] = "/blocks/1/children/0/xtra"
        provenance["entries"].append(extra)
        provenance["entries"].sort(key=lambda entry: entry["pointer"].encode("utf-8"))
        with self.assertRaisesRegex(SemanticError, "unresolved provenance pointer"):
            validate_modified(checker, artifacts, inputs, "provenance", provenance)

    def test_wrong_root_and_format_spans_fail_anchor_checks(self):
        checker, artifacts, inputs, _ = baseline("escapes")
        for pointer in ("", "/format"):
            for start, end in ((0, 289), (27, 288)):
                with self.subTest(pointer=pointer, start=start, end=end):
                    provenance = copy.deepcopy(artifacts["provenance"])
                    entry = next(e for e in provenance["entries"] if e["pointer"] == pointer)
                    entry["origins"][0]["span"]["start"] = start
                    entry["origins"][0]["span"]["end"] = end
                    modified = dict(artifacts)
                    modified["provenance"] = provenance
                    with self.assertRaisesRegex(SemanticError, "unexpected origins"):
                        checker.check_artifacts(modified, inputs)

    def test_noncanonical_bytes_and_reordered_keys_fail(self):
        checker, artifacts, inputs, raw = baseline("escapes")
        pretty = (json.dumps(artifacts["body"], indent=2, ensure_ascii=False) + "\n").encode()
        changed = dict(raw)
        changed["body"] = pretty
        with self.assertRaisesRegex(SemanticError, "not in canonical serialization"):
            validate_raw(checker.CASE, changed, checker.PAIRS, inputs)

        reordered = reverse_object_keys(artifacts["body"])
        reordered_bytes = (
            json.dumps(reordered, ensure_ascii=False, separators=(",", ":")) + "\n"
        ).encode("utf-8")
        self.assertNotEqual(reordered_bytes, canonical_bytes(artifacts["body"]))
        self.assertEqual(canonical_bytes(reordered), raw["body"])
        changed = dict(raw)
        changed["body"] = reordered_bytes
        with self.assertRaisesRegex(SemanticError, "not in canonical serialization"):
            validate_raw(checker.CASE, changed, checker.PAIRS, inputs)

        changed = dict(raw)
        changed["body"] = raw["body"][:-1] + b" \n"
        with self.assertRaisesRegex(SemanticError, "not in canonical serialization"):
            validate_raw(checker.CASE, changed, checker.PAIRS, inputs)

    def test_unsorted_graph_edges_and_missing_endpoint_fail(self):
        checker, artifacts, inputs, _ = baseline("edges")

        dependencies = copy.deepcopy(artifacts["dependencies"])
        dependencies["edges"] = list(reversed(dependencies["edges"]))
        with self.assertRaisesRegex(SemanticError, "unsorted graph edges"):
            validate_modified(checker, artifacts, inputs, "dependencies", dependencies)

        dependencies = copy.deepcopy(artifacts["dependencies"])
        dependencies["edges"][0]["to"]["id"] = "missing"
        with self.assertRaisesRegex(SemanticError, "missing graph endpoint"):
            validate_modified(checker, artifacts, inputs, "dependencies", dependencies)

        dependencies = copy.deepcopy(artifacts["dependencies"])
        dependencies["nodes"].reverse()
        with self.assertRaisesRegex(SemanticError, "unique and sorted"):
            validate_modified(checker, artifacts, inputs, "dependencies", dependencies)

    def test_wrong_citation_children_fail_fixture_check(self):
        checker, artifacts, inputs, _ = baseline("citations")
        for mutate in (
            lambda body: body["endnotes"][0]["children"][0].update(text="Wrong. "),
            lambda body: body["endnotes"][0]["children"][1].update(destination="https://example.test/wrong"),
            lambda body: body["endnotes"][0]["children"][1]["children"][0].update(text="wrong"),
        ):
            with self.subTest(mutate=mutate):
                body = copy.deepcopy(artifacts["body"])
                mutate(body)
                modified = dict(artifacts)
                modified["body"] = body
                with self.assertRaisesRegex(SemanticError, "endnote stream order"):
                    checker.check_artifacts(modified, inputs)

    def test_wrong_endnote_occurrence_and_count_fail(self):
        checker, artifacts, inputs, _ = baseline("citations")

        body = copy.deepcopy(artifacts["body"])
        body["blocks"][1]["children"][1]["occurrence"] = 2
        with self.assertRaisesRegex(SemanticError, "invalid endnote occurrence"):
            validate_modified(checker, artifacts, inputs, "body", body)

        body = copy.deepcopy(artifacts["body"])
        body["endnotes"][0]["occurrences"] = 1
        with self.assertRaisesRegex(SemanticError, "endnote number or count mismatch"):
            validate_modified(checker, artifacts, inputs, "body", body)

        body = copy.deepcopy(artifacts["body"])
        body["endnotes"][0]["number"] = 4
        with self.assertRaisesRegex(SemanticError, "endnote number or count mismatch"):
            validate_modified(checker, artifacts, inputs, "body", body)

        body = copy.deepcopy(artifacts["body"])
        body["blocks"][1]["children"][1]["number"] = 2
        with self.assertRaisesRegex(SemanticError, "endnote first-reference order"):
            validate_modified(checker, artifacts, inputs, "body", body)

    def test_include_chain_mutations_fail(self):
        checker, artifacts, inputs, _ = baseline("repeated-includes")

        provenance = copy.deepcopy(artifacts["provenance"])
        entry = next(e for e in provenance["entries"] if e["pointer"] == "/blocks/2")
        entry["origins"][0]["include_chain"][0]["start"] = 318
        entry["origins"][0]["include_chain"][0]["end"] = 358
        modified = dict(artifacts)
        modified["provenance"] = provenance
        with self.assertRaisesRegex(SemanticError, "unexpected origins"):
            checker.check_artifacts(modified, inputs)

        dependencies = copy.deepcopy(artifacts["dependencies"])
        dependencies["edges"][0]["include_chain"][0]["start"] += 1
        with self.assertRaisesRegex(SemanticError, "does not match an include edge"):
            validate_modified(checker, artifacts, inputs, "dependencies", dependencies)

    def test_merged_text_origins_and_empty_text_omission(self):
        checker, artifacts, inputs, _ = baseline("escapes")

        body = copy.deepcopy(artifacts["body"])
        body["blocks"][1]["children"].append({"kind": "text", "text": ""})
        modified = dict(artifacts)
        modified["body"] = body
        with self.assertRaisesRegex(SemanticError, "merged text node"):
            checker.check_artifacts(modified, inputs)

        body = copy.deepcopy(artifacts["body"])
        text = body["blocks"][1]["children"][0]["text"]
        body["blocks"][1]["children"] = [
            {"kind": "text", "text": text[:3]},
            {"kind": "text", "text": text[3:]},
        ]
        modified["body"] = body
        with self.assertRaisesRegex(SemanticError, "merged text node"):
            checker.check_artifacts(modified, inputs)

        provenance = copy.deepcopy(artifacts["provenance"])
        entry = next(
            e for e in provenance["entries"]
            if e["pointer"] == "/blocks/1/children/0/text"
        )
        entry["origins"] = entry["origins"][:1]
        modified = dict(artifacts)
        modified["provenance"] = provenance
        with self.assertRaisesRegex(SemanticError, "unexpected origins"):
            checker.check_artifacts(modified, inputs)

    def test_pony_fixture_keeps_endnotes_before_pony(self):
        pony = ROOT / "pony"
        body = load_json((pony / "body.json").read_bytes(), "pony body")
        html = (pony / "body.html").read_bytes()
        validate_endnotes(body)
        if [block["kind"] for block in body["blocks"]] != ["heading", "pony", "paragraph"]:
            raise AssertionError("Pony source position must stay in body IR")
        if [(note["id"], note["number"], note["occurrences"]) for note in body["endnotes"]] != [("aside", 1, 1)]:
            raise AssertionError("unexpected Pony fixture endnote stream")
        if not html.index(b"<p>After") < html.index(b"<section") < html.index(b"<footer"):
            raise AssertionError("endnotes must precede the collected pony footer")
        footer = '<footer class="pony">🐎 This page has been checked by a very small horse.</footer>\n'.encode()
        if html.count(b"<footer") != 1 or not html.endswith(footer):
            raise AssertionError("pony footer bytes or uniqueness differ")


if __name__ == "__main__":
    unittest.main()
