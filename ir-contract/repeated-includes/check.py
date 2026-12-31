#!/usr/bin/env python3
"""Check repeated and nested include chains, provenance chains and graph edges."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_semantics import SemanticError
from fixture_checks import (
    EXPECT,
    check_origins,
    entries_map,
    source_span_matches,
    validate_case,
)

CASE = Path(__file__).resolve().parent
P = "pages/repeated.bmark"
O = "includes/outer.bmark"
I = "includes/inner.bmark"
ARTIFACTS = ("body", "provenance", "dependencies", "sources")
PAIRS = (("body", "provenance"),)

ROOT = (P, 27, 412)
PAGE_ID = (P, 44, 54)
HEADING = (P, 166, 220)
LEVEL = (P, 183, 184)
HEADING_ID = (P, 190, 200)
HEADING_TEXT = (P, 208, 218)
P_OUT1 = (P, 226, 266)
P_IN1 = (P, 272, 312)
P_OUT2 = (P, 318, 358)
P_IN2 = (P, 364, 404)
O_INC = (O, 149, 189)
O_PARA = (O, 95, 143)
O_TEXT = (O, 117, 140)
O_LITERAL = (O, 130, 138)
I_PARA = (I, 65, 113)
I_TEXT = (I, 87, 110)
I_LITERAL = (I, 100, 108)

OUTER_INCLUDE = b'Include { path: "includes/outer.bmark" }'
INNER_INCLUDE = b'Include { path: "includes/inner.bmark" }'


def _paragraph_origins(provenance, base, para, text_record, literal, chain):
    check_origins(provenance, base, [EXPECT(para, chain)])
    check_origins(provenance, base + "/kind", [EXPECT(para, chain)])
    check_origins(provenance, base + "/children/0", [EXPECT(text_record, chain)])
    check_origins(provenance, base + "/children/0/kind", [EXPECT(text_record, chain)])
    check_origins(provenance, base + "/children/0/text", [EXPECT(literal, chain)])


def check_artifacts(artifacts, inputs):
    body = artifacts["body"]
    provenance = artifacts["provenance"]
    dependencies = artifacts["dependencies"]
    sources = artifacts["sources"]

    if body["page"] != "repeated":
        raise SemanticError("unexpected repeated-include page id")

    expected_texts = ["Repeated", "Outer.", "Inner.", "Inner.", "Outer.", "Inner.", "Inner."]
    if [block["kind"] for block in body["blocks"]] != ["heading"] + ["paragraph"] * 6:
        raise SemanticError("unexpected repeated-include block kinds")
    if body["blocks"][0] != {
        "kind": "heading", "level": 1, "id": "repeated",
        "children": [{"kind": "text", "text": "Repeated"}],
    }:
        raise SemanticError("unexpected heading block")
    for index, text in enumerate(expected_texts[1:], 1):
        if body["blocks"][index] != {
            "kind": "paragraph", "children": [{"kind": "text", "text": text}]
        }:
            raise SemanticError(f"unexpected paragraph block {index}")
    if body["endnotes"] != []:
        raise SemanticError("repeated-includes fixture must have no endnotes")

    if not inputs[P][ROOT[1]:ROOT[2]].startswith(b"Document {") or not inputs[P][ROOT[1]:ROOT[2]].endswith(b"}"):
        raise SemanticError("Document root anchor is not the whole Document record")
    source_span_matches(inputs, PAGE_ID, b'"repeated"')

    entries = entries_map(provenance)
    check_origins(provenance, "", [EXPECT(ROOT)])
    check_origins(provenance, "/format", [EXPECT(ROOT)])
    check_origins(provenance, "/page", [EXPECT(PAGE_ID)])
    check_origins(provenance, "/blocks/0", [EXPECT(HEADING)])
    check_origins(provenance, "/blocks/0/kind", [EXPECT(HEADING)])
    check_origins(provenance, "/blocks/0/level", [EXPECT(LEVEL)])
    check_origins(provenance, "/blocks/0/id", [EXPECT(HEADING_ID)])
    for suffix in ("", "/kind", "/text"):
        check_origins(provenance, "/blocks/0/children/0" + suffix, [EXPECT(HEADING_TEXT)])

    _paragraph_origins(provenance, "/blocks/1", O_PARA, O_TEXT, O_LITERAL, [P_OUT1])
    _paragraph_origins(provenance, "/blocks/2", I_PARA, I_TEXT, I_LITERAL, [P_OUT1, O_INC])
    _paragraph_origins(provenance, "/blocks/3", I_PARA, I_TEXT, I_LITERAL, [P_IN1])
    _paragraph_origins(provenance, "/blocks/4", O_PARA, O_TEXT, O_LITERAL, [P_OUT2])
    _paragraph_origins(provenance, "/blocks/5", I_PARA, I_TEXT, I_LITERAL, [P_OUT2, O_INC])
    _paragraph_origins(provenance, "/blocks/6", I_PARA, I_TEXT, I_LITERAL, [P_IN2])

    if len(entries) != 3 + 7 + 6 * 5:
        raise SemanticError("unexpected provenance entry count for repeated includes")
    for pointer in entries:
        if pointer.startswith("/endnotes"):
            raise SemanticError("unexpected endnote provenance")

    for span in (P_OUT1, P_OUT2):
        source_span_matches(inputs, span, OUTER_INCLUDE)
    for span in (P_IN1, P_IN2, O_INC):
        source_span_matches(inputs, span, INNER_INCLUDE)

    inner_node = {"kind": "include_file", "id": "includes/inner.bmark"}
    outer_node = {"kind": "include_file", "id": "includes/outer.bmark"}
    page_node = {"kind": "page", "id": "repeated"}

    def span(anchor):
        return {"path": anchor[0], "start": anchor[1], "end": anchor[2]}

    expected_nodes = [inner_node, outer_node, page_node]
    expected_edges = [
        {"from": outer_node, "relation": "includes", "to": inner_node,
         "at": span(O_INC), "include_chain": [span(P_OUT1)]},
        {"from": outer_node, "relation": "includes", "to": inner_node,
         "at": span(O_INC), "include_chain": [span(P_OUT2)]},
        {"from": page_node, "relation": "includes", "to": inner_node,
         "at": span(P_IN1), "include_chain": []},
        {"from": page_node, "relation": "includes", "to": inner_node,
         "at": span(P_IN2), "include_chain": []},
        {"from": page_node, "relation": "includes", "to": outer_node,
         "at": span(P_OUT1), "include_chain": []},
        {"from": page_node, "relation": "includes", "to": outer_node,
         "at": span(P_OUT2), "include_chain": []},
    ]
    if dependencies["nodes"] != expected_nodes:
        raise SemanticError("unexpected repeated-include graph nodes")
    if dependencies["edges"] != expected_edges:
        raise SemanticError("unexpected repeated-include graph edge order or content")
    if sources != {"format": "bloodmark-sources/1", "sources": []}:
        raise SemanticError("unexpected repeated-include source registry")

    if entries["/blocks/2"][0]["include_chain"] != [span(P_OUT1), span(O_INC)]:
        raise SemanticError("first nested include chain differs from graph")
    if entries["/blocks/5"][0]["include_chain"] != [span(P_OUT2), span(O_INC)]:
        raise SemanticError("second nested include chain differs from graph")


def check_case():
    artifacts, inputs = validate_case(CASE, ARTIFACTS, PAIRS)
    check_artifacts(artifacts, inputs)
    return artifacts, inputs


if __name__ == "__main__":
    check_case()
    print("PASS repeated-includes fixture")
