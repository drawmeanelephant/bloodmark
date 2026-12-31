#!/usr/bin/env python3
"""Check dependency edge ordering, multiple owners/relations and resolved URLs."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_semantics import SemanticError
from fixture_checks import (
    EXPECT,
    check_origins,
    source_span_matches,
    validate_case,
)

CASE = Path(__file__).resolve().parent
M = "pages/main.bmark"
A = "pages/alpha.bmark"
F = "includes/part.bmark"
ARTIFACTS = (
    "body", "provenance", "alpha.body", "alpha.provenance",
    "dependencies", "sources",
)
PAIRS = (("body", "provenance"), ("alpha.body", "alpha.provenance"))

ROOT_M = (M, 27, 697)
ID_M = (M, 44, 50)
HEAD_M = (M, 316, 362)
LEVEL_M = (M, 333, 334)
IDLIT_M = (M, 340, 346)
TEXTLIT_M = (M, 354, 360)
FIG_B = (M, 368, 454)
SRC_B = (M, 382, 402)
ALT_B = (M, 409, 418)
CAP_B = (M, 429, 433)
DEC_B = (M, 447, 452)
FIG_A = (M, 460, 546)
SRC_A = (M, 474, 494)
ALT_A = (M, 501, 510)
CAP_A = (M, 521, 525)
DEC_A = (M, 539, 544)
PARA_M = (M, 552, 644)
TEXT_CITE = (M, 574, 596)
LIT_CITE = (M, 587, 594)
CITE_M = (M, 598, 621)
TEXT_DOT_M = (M, 623, 641)
LIT_DOT_M = (M, 636, 639)
INC_M = (M, 650, 689)
SRC_BOOK = (M, 201, 295)
SRC_ID = (M, 214, 220)
SRC_TITLE = (M, 229, 241)
SRC_AUTHOR = (M, 251, 259)
SRC_URL = (M, 266, 293)

ROOT_A = (A, 27, 278)
ID_A = (A, 44, 51)
HEAD_A = (A, 109, 157)
LEVEL_A = (A, 126, 127)
IDLIT_A = (A, 133, 140)
TEXTLIT_A = (A, 148, 155)
PARA_A = (A, 163, 270)
TEXT_BACK = (A, 185, 207)
LIT_BACK = (A, 198, 205)
WIKI_A = (A, 209, 247)
TGT_A = (A, 224, 230)
LBL_A = (A, 239, 245)
TEXT_DOT_A = (A, 249, 267)
LIT_DOT_A = (A, 262, 265)

PARA_F1 = (F, 92, 200)
TEXT_SEE = (F, 114, 135)
LIT_SEE = (F, 127, 133)
WIKI1 = (F, 137, 177)
TGT1 = (F, 152, 159)
LBL1 = (F, 168, 175)
TEXT_DOT_F1 = (F, 179, 197)
LIT_DOT_F1 = (F, 192, 195)
PARA_F2 = (F, 206, 365)
TEXT_AGAIN = (F, 228, 251)
LIT_AGAIN = (F, 241, 249)
WIKI2 = (F, 253, 293)
TGT2 = (F, 268, 275)
LBL2 = (F, 284, 291)
TEXT_AND = (F, 295, 317)
LIT_AND = (F, 308, 315)
CITE_F = (F, 319, 342)
TEXT_DOT_F2 = (F, 344, 362)
LIT_DOT_F2 = (F, 357, 360)


def span(anchor):
    return {"path": anchor[0], "start": anchor[1], "end": anchor[2]}


def _text_record(provenance, base, record, literal, chain=()):
    check_origins(provenance, base, [EXPECT(record, chain)])
    check_origins(provenance, base + "/kind", [EXPECT(record, chain)])
    check_origins(provenance, base + "/text", [EXPECT(literal, chain)])


def _wiki_link(provenance, base, wiki, target, label, chain=()):
    check_origins(provenance, base, [EXPECT(wiki, chain)])
    check_origins(provenance, base + "/kind", [EXPECT(wiki, chain)])
    check_origins(provenance, base + "/destination", [EXPECT(target, chain)])
    check_origins(provenance, base + "/title", [EXPECT(wiki, chain)])
    for suffix in ("", "/kind", "/text"):
        check_origins(provenance, base + "/children/0" + suffix, [EXPECT(label, chain)])


def _figure(provenance, base, record, src, alt, caption, decorative):
    check_origins(provenance, base, [EXPECT(record)])
    check_origins(provenance, base + "/kind", [EXPECT(record)])
    check_origins(provenance, base + "/src", [EXPECT(src)])
    check_origins(provenance, base + "/alt", [EXPECT(alt)])
    check_origins(provenance, base + "/caption", [EXPECT(caption)])
    check_origins(provenance, base + "/decorative", [EXPECT(decorative)])


def check_artifacts(artifacts, inputs):
    body = artifacts["body"]
    provenance = artifacts["provenance"]
    alpha_body = artifacts["alpha.body"]
    alpha_provenance = artifacts["alpha.provenance"]
    dependencies = artifacts["dependencies"]
    sources = artifacts["sources"]

    if body["page"] != "main" or alpha_body["page"] != "alpha":
        raise SemanticError("unexpected edges page ids")

    source_span_matches(inputs, FIG_B, b'Figure { src: "asset:images/b.png", alt: "Image B", caption: "B.", decorative: false }')
    source_span_matches(inputs, FIG_A, b'Figure { src: "asset:images/a.png", alt: "Image A", caption: "A.", decorative: false }')
    source_span_matches(inputs, INC_M, b'Include { path: "includes/part.bmark" }')
    source_span_matches(inputs, WIKI1, b'Wiki { target: "alpha", label: "Alpha" }')
    source_span_matches(inputs, WIKI2, b'Wiki { target: "alpha", label: "Again" }')
    source_span_matches(inputs, CITE_F, b'Cite { source: "book" }')
    source_span_matches(inputs, CITE_M, b'Cite { source: "book" }')
    source_span_matches(inputs, WIKI_A, b'Wiki { target: "main", label: "Main" }')
    source_span_matches(inputs, SRC_BOOK, b'Source { id: "book", title: "Book title", author: "Author", url: "https://example.test/book" }')

    # Main page body and rendered target order.
    blocks = body["blocks"]
    if [block["kind"] for block in blocks] != ["heading", "figure", "figure", "paragraph", "paragraph", "paragraph"]:
        raise SemanticError("unexpected edges main block sequence")
    if blocks[0] != {
        "kind": "heading", "level": 1, "id": "main",
        "children": [{"kind": "text", "text": "Main"}],
    }:
        raise SemanticError("unexpected edges main heading")
    if blocks[1] != {
        "kind": "figure", "src": "/_assets/images/b.png", "alt": "Image B",
        "caption": "B.", "decorative": False,
    } or blocks[2] != {
        "kind": "figure", "src": "/_assets/images/a.png", "alt": "Image A",
        "caption": "A.", "decorative": False,
    }:
        raise SemanticError("figure asset URLs must be resolved output URLs")
    if blocks[3]["children"] != [
        {"kind": "text", "text": "Cite "},
        {"kind": "endnote_ref", "number": 1, "occurrence": 1},
        {"kind": "text", "text": "."},
    ]:
        raise SemanticError("unexpected main citation paragraph")
    if blocks[4]["children"] != [
        {"kind": "text", "text": "See "},
        {"kind": "link", "destination": "/alpha/", "title": None,
         "children": [{"kind": "text", "text": "Alpha"}]},
        {"kind": "text", "text": "."},
    ]:
        raise SemanticError("unexpected first wiki paragraph")
    if blocks[5]["children"] != [
        {"kind": "text", "text": "Again "},
        {"kind": "link", "destination": "/alpha/", "title": None,
         "children": [{"kind": "text", "text": "Again"}]},
        {"kind": "text", "text": " and "},
        {"kind": "endnote_ref", "number": 1, "occurrence": 2},
        {"kind": "text", "text": "."},
    ]:
        raise SemanticError("unexpected second wiki paragraph")
    url = "https://example.test/book"
    if body["endnotes"] != [{
        "number": 1, "kind": "citation", "id": "book",
        "children": [
            {"kind": "text", "text": "Author. Book title. "},
            {"kind": "link", "destination": url, "title": None,
             "children": [{"kind": "text", "text": url}]},
        ],
        "occurrences": 2,
    }]:
        raise SemanticError("citation endnote children or counts differ")

    # Main provenance.
    check_origins(provenance, "", [EXPECT(ROOT_M)])
    check_origins(provenance, "/format", [EXPECT(ROOT_M)])
    check_origins(provenance, "/page", [EXPECT(ID_M)])
    for suffix in ("", "/kind"):
        check_origins(provenance, "/blocks/0" + suffix, [EXPECT(HEAD_M)])
    check_origins(provenance, "/blocks/0/level", [EXPECT(LEVEL_M)])
    check_origins(provenance, "/blocks/0/id", [EXPECT(IDLIT_M)])
    for suffix in ("", "/kind", "/text"):
        check_origins(provenance, "/blocks/0/children/0" + suffix, [EXPECT(TEXTLIT_M)])
    _figure(provenance, "/blocks/1", FIG_B, SRC_B, ALT_B, CAP_B, DEC_B)
    _figure(provenance, "/blocks/2", FIG_A, SRC_A, ALT_A, CAP_A, DEC_A)

    chain = [INC_M]
    for suffix in ("", "/kind"):
        check_origins(provenance, "/blocks/3" + suffix, [EXPECT(PARA_M)])
    _text_record(provenance, "/blocks/3/children/0", TEXT_CITE, LIT_CITE)
    for suffix in ("", "/kind", "/number", "/occurrence"):
        check_origins(provenance, "/blocks/3/children/1" + suffix, [EXPECT(CITE_M)])
    _text_record(provenance, "/blocks/3/children/2", TEXT_DOT_M, LIT_DOT_M)

    for suffix in ("", "/kind"):
        check_origins(provenance, "/blocks/4" + suffix, [EXPECT(PARA_F1, chain)])
    _text_record(provenance, "/blocks/4/children/0", TEXT_SEE, LIT_SEE, chain)
    _wiki_link(provenance, "/blocks/4/children/1", WIKI1, TGT1, LBL1, chain)
    _text_record(provenance, "/blocks/4/children/2", TEXT_DOT_F1, LIT_DOT_F1, chain)

    for suffix in ("", "/kind"):
        check_origins(provenance, "/blocks/5" + suffix, [EXPECT(PARA_F2, chain)])
    _text_record(provenance, "/blocks/5/children/0", TEXT_AGAIN, LIT_AGAIN, chain)
    _wiki_link(provenance, "/blocks/5/children/1", WIKI2, TGT2, LBL2, chain)
    _text_record(provenance, "/blocks/5/children/2", TEXT_AND, LIT_AND, chain)
    for suffix in ("", "/kind", "/number", "/occurrence"):
        check_origins(provenance, "/blocks/5/children/3" + suffix, [EXPECT(CITE_F, chain)])
    _text_record(provenance, "/blocks/5/children/4", TEXT_DOT_F2, LIT_DOT_F2, chain)

    # Endnote provenance: defining Source record, id literal, author then title, then url.
    for suffix in ("", "/kind", "/number", "/occurrences"):
        check_origins(provenance, "/endnotes/0" + suffix, [EXPECT(SRC_BOOK)])
    check_origins(provenance, "/endnotes/0/id", [EXPECT(SRC_ID)])
    for suffix in ("", "/kind", "/text"):
        check_origins(provenance, "/endnotes/0/children/0" + suffix,
                      [EXPECT(SRC_AUTHOR), EXPECT(SRC_TITLE)])
    for suffix in ("", "/kind", "/destination", "/title"):
        check_origins(provenance, "/endnotes/0/children/1" + suffix, [EXPECT(SRC_URL)])
    for suffix in ("", "/kind", "/text"):
        check_origins(provenance, "/endnotes/0/children/1/children/0" + suffix, [EXPECT(SRC_URL)])

    # Alpha page body and provenance.
    if alpha_body["blocks"] != [
        {"kind": "heading", "level": 1, "id": "alpha",
         "children": [{"kind": "text", "text": "Alpha"}]},
        {"kind": "paragraph", "children": [
            {"kind": "text", "text": "Back "},
            {"kind": "link", "destination": "/main/", "title": None,
             "children": [{"kind": "text", "text": "Main"}]},
            {"kind": "text", "text": "."},
        ]},
    ] or alpha_body["endnotes"] != []:
        raise SemanticError("unexpected alpha page body")
    check_origins(alpha_provenance, "", [EXPECT(ROOT_A)])
    check_origins(alpha_provenance, "/format", [EXPECT(ROOT_A)])
    check_origins(alpha_provenance, "/page", [EXPECT(ID_A)])
    for suffix in ("", "/kind"):
        check_origins(alpha_provenance, "/blocks/0" + suffix, [EXPECT(HEAD_A)])
    check_origins(alpha_provenance, "/blocks/0/level", [EXPECT(LEVEL_A)])
    check_origins(alpha_provenance, "/blocks/0/id", [EXPECT(IDLIT_A)])
    for suffix in ("", "/kind", "/text"):
        check_origins(alpha_provenance, "/blocks/0/children/0" + suffix, [EXPECT(TEXTLIT_A)])
    for suffix in ("", "/kind"):
        check_origins(alpha_provenance, "/blocks/1" + suffix, [EXPECT(PARA_A)])
    _text_record(alpha_provenance, "/blocks/1/children/0", TEXT_BACK, LIT_BACK)
    _wiki_link(alpha_provenance, "/blocks/1/children/1", WIKI_A, TGT_A, LBL_A)
    _text_record(alpha_provenance, "/blocks/1/children/2", TEXT_DOT_A, LIT_DOT_A)

    # Publication-level graph and registry, exact sorted order.
    node_asset_a = {"kind": "asset_file", "id": "images/a.png"}
    node_asset_b = {"kind": "asset_file", "id": "images/b.png"}
    node_part = {"kind": "include_file", "id": "includes/part.bmark"}
    node_alpha = {"kind": "page", "id": "alpha"}
    node_main = {"kind": "page", "id": "main"}
    node_book = {"kind": "reference_source", "id": "book"}
    expected_nodes = [
        node_asset_a, node_asset_b, node_part, node_alpha, node_main, node_book,
    ]
    expected_edges = [
        {"from": node_part, "relation": "cites", "to": node_book,
         "at": span(CITE_F), "include_chain": [span(INC_M)]},
        {"from": node_part, "relation": "links", "to": node_alpha,
         "at": span(WIKI1), "include_chain": [span(INC_M)]},
        {"from": node_part, "relation": "links", "to": node_alpha,
         "at": span(WIKI2), "include_chain": [span(INC_M)]},
        {"from": node_alpha, "relation": "links", "to": node_main,
         "at": span(WIKI_A), "include_chain": []},
        {"from": node_main, "relation": "cites", "to": node_book,
         "at": span(CITE_M), "include_chain": []},
        {"from": node_main, "relation": "includes", "to": node_part,
         "at": span(INC_M), "include_chain": []},
        {"from": node_main, "relation": "uses_asset", "to": node_asset_a,
         "at": span(FIG_A), "include_chain": []},
        {"from": node_main, "relation": "uses_asset", "to": node_asset_b,
         "at": span(FIG_B), "include_chain": []},
    ]
    if dependencies["nodes"] != expected_nodes:
        raise SemanticError("unexpected edges graph nodes or sort order")
    if dependencies["edges"] != expected_edges:
        raise SemanticError("unexpected edges graph edge order or content")
    if sources != {
        "format": "bloodmark-sources/1",
        "sources": [{"id": "book", "title": "Book title", "author": "Author",
                     "url": "https://example.test/book"}],
    }:
        raise SemanticError("unexpected edges source registry")

    # Every fragment provenance origin uses the page include chain.
    for entry in provenance["entries"]:
        for origin in entry["origins"]:
            span_path = origin["span"]["path"]
            chain_tuples = [(c["path"], c["start"], c["end"]) for c in origin["include_chain"]]
            if span_path == F and chain_tuples != [INC_M]:
                raise SemanticError(f"fragment origin lacks page include chain: {entry['pointer']}")
            if span_path != F and chain_tuples:
                raise SemanticError(f"page origin has include chain: {entry['pointer']}")




def check_case():
    artifacts, inputs = validate_case(CASE, ARTIFACTS, PAIRS)
    check_artifacts(artifacts, inputs)
    return artifacts, inputs


if __name__ == "__main__":
    check_case()
    print("PASS edges fixture")
