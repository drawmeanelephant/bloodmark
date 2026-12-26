"""Stability checks for the complete candidate IR artifact sets."""
import copy
import unittest
from pathlib import Path

from check_relations import SemanticError, validate_endnotes, validate_graph
from check_semantics import canonical_bytes, load_json, verify_bytes


ROOT = Path(__file__).parent


def artifact_set(directory, names):
    return {
        name: load_json((directory / (name + ".json")).read_bytes(), name)
        for name in names
    }


def reverse_object_keys(value):
    """Return an equivalent JSON value with every object's insertion order reversed."""
    if isinstance(value, dict):
        return {key: reverse_object_keys(value[key]) for key in reversed(list(value))}
    if isinstance(value, list):
        return [reverse_object_keys(item) for item in value]
    return value


class StabilityTests(unittest.TestCase):
    def test_canonical_bytes_ignore_object_key_order_in_both_artifact_sets(self):
        roundtrip = artifact_set(ROOT / "roundtrip", ("body", "provenance", "sources", "dependencies"))
        pony = artifact_set(ROOT / "pony", ("body",))

        starter = artifact_set(ROOT.parent / "acceptance/cases/01-success",
                               ("body", "provenance", "sources", "dependencies"))
        for artifacts in (roundtrip, starter, pony):
            for name, value in artifacts.items():
                with self.subTest(artifact=name):
                    reordered = reverse_object_keys(value)
                    self.assertEqual(canonical_bytes(reordered), canonical_bytes(value))
                    self.assertEqual(load_json(canonical_bytes(reordered), name), value)

        verify_bytes(canonical_bytes(roundtrip["body"]), canonical_bytes(roundtrip["provenance"]))
        validate_graph(roundtrip["dependencies"], roundtrip["sources"])
        validate_endnotes(roundtrip["body"])
        validate_endnotes(pony["body"])

    def test_repeated_include_occurrence_is_valid_only_in_edge_order(self):
        artifacts = artifact_set(ROOT / "roundtrip", ("dependencies", "sources"))
        graph = artifacts["dependencies"]
        repeated = copy.deepcopy(graph["edges"][0])
        repeated["at"]["start"] += 10
        repeated["at"]["end"] += 10
        graph["edges"].append(repeated)

        validate_graph(graph, artifacts["sources"])
        graph["edges"].reverse()
        with self.assertRaisesRegex(SemanticError, "unsorted graph edges"):
            validate_graph(graph, artifacts["sources"])

    def test_endnote_identity_number_and_count_mutations_fail(self):
        fixture = load_json((ROOT / "pony/body.json").read_bytes(), "pony body")
        mutations = (
            ("duplicate identity", lambda body: (
                body["endnotes"].append(dict(copy.deepcopy(body["endnotes"][0]), number=2)),
                body["blocks"][2]["children"].append({"kind": "endnote_ref", "number": 2, "occurrence": 1}),
            ), "duplicate endnote identity"),
            ("note number", lambda body: body["endnotes"][0].update(number=2), "endnote number or count mismatch"),
            ("note occurrence count", lambda body: body["endnotes"][0].update(occurrences=2), "endnote number or count mismatch"),
            ("reference occurrence", lambda body: body["blocks"][2]["children"][1].update(occurrence=2), "invalid endnote occurrence"),
            ("reference number", lambda body: body["blocks"][2]["children"][1].update(number=2), "endnote first-reference order"),
        )
        for label, mutate, message in mutations:
            with self.subTest(mutation=label):
                body = copy.deepcopy(fixture)
                mutate(body)
                with self.assertRaisesRegex(SemanticError, message):
                    validate_endnotes(body)


if __name__ == "__main__":
    unittest.main()
