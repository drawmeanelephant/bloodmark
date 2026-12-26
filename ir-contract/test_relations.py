import json
import unittest
from pathlib import Path

from check_relations import SemanticError, validate_graph, validate_endnotes


def example(name):
    return json.loads((Path(__file__).parent / "examples" / "valid" / (name + ".json")).read_bytes())


class RelationTests(unittest.TestCase):
    def test_registry_and_graph(self):
        graph, registry = example("dependencies"), example("sources")
        validate_graph(graph, registry)
        for mutate in (
            lambda g: g["nodes"].reverse(),
            lambda g: g["nodes"].append(g["nodes"][-1]),
            lambda g: g["edges"][0]["to"].update(id="missing"),
            lambda g: g["edges"][0].update(relation="links"),
            lambda g: g["edges"][0]["at"].update(end=0, start=2),
        ):
            graph = example("dependencies")
            mutate(graph)
            with self.assertRaises(SemanticError):
                validate_graph(graph, registry)
        with self.assertRaises(SemanticError):
            validate_graph(example("dependencies"), {"sources": []})

    def test_included_citation(self):
        graph, registry = example("dependencies"), example("sources")
        fragment = {"kind": "include_file", "id": "includes/n.bmark"}
        graph["nodes"].insert(0, fragment)
        citation = graph["edges"][0]
        site = citation["at"]
        graph["edges"].append({"from": citation["from"], "relation": "includes",
                               "to": fragment, "at": site, "include_chain": []})
        citation.update({"from": fragment, "at": dict(site, path=fragment["id"]),
                         "include_chain": [dict(site)]})
        validate_graph(graph, registry)
        citation["include_chain"][0]["start"] += 1
        with self.assertRaisesRegex(SemanticError, "does not match"):
            validate_graph(graph, registry)

    def test_endnote_order_and_counts(self):
        body = example("body")
        validate_endnotes(body)
        children = body["blocks"][1]["children"]
        children.append(dict(children[-1], occurrence=2))
        with self.assertRaisesRegex(SemanticError, "count"):
            validate_endnotes(body)
        body["endnotes"][0]["occurrences"] = 2
        validate_endnotes(body)
        children[-1]["occurrence"] = 1
        with self.assertRaisesRegex(SemanticError, "occurrence"):
            validate_endnotes(body)
        children[-2]["number"] = 2
        with self.assertRaisesRegex(SemanticError, "first-reference"):
            validate_endnotes(body)
