#!/usr/bin/env python3
"""Check source registry sorting, citations, mixed endnotes and rendered tail bytes."""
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
C = "pages/citations.bmark"
ARTIFACTS = ("body", "provenance", "dependencies", "sources")
PAIRS = (("body", "provenance"),)

ROOT = (C, 27, 767)
PAGE = (C, 44, 55)
HEAD = (C, 351, 407)
LEVEL = (C, 368, 369)
HEAD_ID = (C, 375, 386)
HEAD_TEXT = (C, 394, 405)
PARA = (C, 413, 655)
TEXT_START = (C, 435, 458)
LIT_START = (C, 448, 456)
CITE1 = (C, 460, 483)
TEXT_AND_NOTE = (C, 485, 511)
LIT_AND_NOTE = (C, 498, 509)
NOTE_SECOND = (C, 513, 534)
TEXT_AGAIN = (C, 536, 560)
LIT_AGAIN = (C, 549, 558)
NOTE_FIRST = (C, 562, 582)
TEXT_PLUS = (C, 584, 607)
LIT_PLUS = (C, 597, 605)
CITE2 = (C, 609, 632)
TEXT_DOT = (C, 634, 652)
LIT_DOT = (C, 647, 650)

SOURCE_ZETA = (C, 122, 221)
ZETA_ID = (C, 135, 141)
ZETA_TITLE = (C, 150, 162)
ZETA_AUTHOR = (C, 172, 185)
ZETA_URL = (C, 192, 219)
SOURCE_ALPHA = (C, 227, 330)
ALPHA_ID = (C, 240, 247)
ALPHA_TITLE = (C, 256, 269)
ALPHA_AUTHOR = (C, 279, 293)
ALPHA_URL = (C, 300, 328)

FOOT_FIRST = (C, 661, 706)
FOOT_FIRST_ID = (C, 676, 683)
FOOT_FIRST_TEXT = (C, 691, 704)
FOOT_SECOND = (C, 712, 759)
FOOT_SECOND_ID = (C, 727, 735)
FOOT_SECOND_TEXT = (C, 743, 757)


def _escape_text(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _escape_attr(value: str) -> str:
    return _escape_text(value).replace('"', "&quot;")


def _render_inline(nodes) -> str:
    out = []
    for node in nodes:
        kind = node["kind"]
        if kind == "text":
            out.append(_escape_text(node["text"]))
        elif kind == "link":
            out.append(
                '<a href="' + _escape_attr(node["destination"]) + '">'
                + _render_inline(node["children"]) + "</a>"
            )
        elif kind == "endnote_ref":
            number, occurrence = node["number"], node["occurrence"]
            out.append(
                f'<sup id="fnref-{number}-{occurrence}">'
                f'<a href="#fn-{number}">{number}</a></sup>'
            )
        else:
            raise SemanticError(f"citations fixture renderer does not support {kind}")
    return "".join(out)


def _render_body(body) -> bytes:
    out = []
    for block in body["blocks"]:
        if block["kind"] == "heading":
            out.append(
                f'<h{block["level"]} id="{_escape_attr(block["id"])}">'
                + _render_inline(block["children"])
                + f'</h{block["level"]}>\n'
            )
        elif block["kind"] == "paragraph":
            out.append("<p>" + _render_inline(block["children"]) + "</p>\n")
        else:
            raise SemanticError(f"citations fixture renderer does not support {block['kind']}")
    if body["endnotes"]:
        out.append('<section class="endnotes"><ol>\n')
        for note in body["endnotes"]:
            number = note["number"]
            backlinks = "".join(
                f' <a href="#fnref-{number}-{occurrence}" '
                f'aria-label="Back to reference {number}.{occurrence}">↩</a>'
                for occurrence in range(1, note["occurrences"] + 1)
            )
            out.append(
                f'<li id="fn-{number}">' + _render_inline(note["children"])
                + backlinks + "</li>\n"
            )
        out.append("</ol></section>\n")
    return "".join(out).encode("utf-8")


def check_artifacts(artifacts, inputs):
    body = artifacts["body"]
    provenance = artifacts["provenance"]
    dependencies = artifacts["dependencies"]
    sources = artifacts["sources"]

    if body["page"] != "citations":
        raise SemanticError("unexpected citations page id")

    for anchor, expected in [
        (ROOT, None),
        (SOURCE_ZETA, b'Source { id: "zeta", title: "Zeta title", author: "Zeta Author", url: "https://example.test/zeta" }'),
        (SOURCE_ALPHA, b'Source { id: "alpha", title: "Alpha title", author: "Alpha Author", url: "https://example.test/alpha" }'),
        (FOOT_FIRST, b'Footnote { id: "first", text: "First note." }'),
        (FOOT_SECOND, b'Footnote { id: "second", text: "Second note." }'),
        (CITE1, b'Cite { source: "zeta" }'),
        (CITE2, b'Cite { source: "zeta" }'),
        (NOTE_SECOND, b'Note { id: "second" }'),
        (NOTE_FIRST, b'Note { id: "first" }'),
    ]:
        if expected is not None:
            source_span_matches(inputs, anchor, expected)
    if not inputs[C][ROOT[1]:ROOT[2]].startswith(b"Document {") or not inputs[C][ROOT[1]:ROOT[2]].endswith(b"}"):
        raise SemanticError("citations root anchor is not the whole Document record")

    zeta_url = "https://example.test/zeta"
    expected_children = [
        {"kind": "text", "text": "Start "},
        {"kind": "endnote_ref", "number": 1, "occurrence": 1},
        {"kind": "text", "text": " and note"},
        {"kind": "endnote_ref", "number": 2, "occurrence": 1},
        {"kind": "text", "text": ", again"},
        {"kind": "endnote_ref", "number": 3, "occurrence": 1},
        {"kind": "text", "text": " plus "},
        {"kind": "endnote_ref", "number": 1, "occurrence": 2},
        {"kind": "text", "text": "."},
    ]
    if body["blocks"][0] != {
        "kind": "heading", "level": 1, "id": "citations",
        "children": [{"kind": "text", "text": "Citations"}],
    } or body["blocks"][1] != {"kind": "paragraph", "children": expected_children}:
        raise SemanticError("unexpected citations body blocks or reference order")
    if body["endnotes"] != [
        {
            "number": 1, "kind": "citation", "id": "zeta",
            "children": [
                {"kind": "text", "text": "Zeta Author. Zeta title. "},
                {"kind": "link", "destination": zeta_url, "title": None,
                 "children": [{"kind": "text", "text": zeta_url}]},
            ],
            "occurrences": 2,
        },
        {
            "number": 2, "kind": "footnote", "id": "second",
            "children": [{"kind": "text", "text": "Second note."}],
            "occurrences": 1,
        },
        {
            "number": 3, "kind": "footnote", "id": "first",
            "children": [{"kind": "text", "text": "First note."}],
            "occurrences": 1,
        },
    ]:
        raise SemanticError("endnote stream order, identity or children differ")

    check_origins(provenance, "", [EXPECT(ROOT)])
    check_origins(provenance, "/format", [EXPECT(ROOT)])
    check_origins(provenance, "/page", [EXPECT(PAGE)])
    for suffix in ("", "/kind"):
        check_origins(provenance, "/blocks/0" + suffix, [EXPECT(HEAD)])
    check_origins(provenance, "/blocks/0/level", [EXPECT(LEVEL)])
    check_origins(provenance, "/blocks/0/id", [EXPECT(HEAD_ID)])
    for suffix in ("", "/kind", "/text"):
        check_origins(provenance, "/blocks/0/children/0" + suffix, [EXPECT(HEAD_TEXT)])
    for suffix in ("", "/kind"):
        check_origins(provenance, "/blocks/1" + suffix, [EXPECT(PARA)])

    text_children = {
        0: (TEXT_START, LIT_START),
        2: (TEXT_AND_NOTE, LIT_AND_NOTE),
        4: (TEXT_AGAIN, LIT_AGAIN),
        6: (TEXT_PLUS, LIT_PLUS),
        8: (TEXT_DOT, LIT_DOT),
    }
    ref_children = {1: CITE1, 3: NOTE_SECOND, 5: NOTE_FIRST, 7: CITE2}
    for index, (record, literal) in text_children.items():
        base = f"/blocks/1/children/{index}"
        check_origins(provenance, base, [EXPECT(record)])
        check_origins(provenance, base + "/kind", [EXPECT(record)])
        check_origins(provenance, base + "/text", [EXPECT(literal)])
    for index, record in ref_children.items():
        base = f"/blocks/1/children/{index}"
        for suffix in ("", "/kind", "/number", "/occurrence"):
            check_origins(provenance, base + suffix, [EXPECT(record)])

    for suffix in ("", "/kind", "/number", "/occurrences"):
        check_origins(provenance, "/endnotes/0" + suffix, [EXPECT(SOURCE_ZETA)])
    check_origins(provenance, "/endnotes/0/id", [EXPECT(ZETA_ID)])
    for suffix in ("", "/kind", "/text"):
        check_origins(provenance, "/endnotes/0/children/0" + suffix,
                      [EXPECT(ZETA_AUTHOR), EXPECT(ZETA_TITLE)])
    for suffix in ("", "/kind", "/destination", "/title"):
        check_origins(provenance, "/endnotes/0/children/1" + suffix, [EXPECT(ZETA_URL)])
    for suffix in ("", "/kind", "/text"):
        check_origins(provenance, "/endnotes/0/children/1/children/0" + suffix, [EXPECT(ZETA_URL)])

    for base, record, ident, text in [
        ("/endnotes/1", FOOT_SECOND, FOOT_SECOND_ID, FOOT_SECOND_TEXT),
        ("/endnotes/2", FOOT_FIRST, FOOT_FIRST_ID, FOOT_FIRST_TEXT),
    ]:
        for suffix in ("", "/kind", "/number", "/occurrences"):
            check_origins(provenance, base + suffix, [EXPECT(record)])
        check_origins(provenance, base + "/id", [EXPECT(ident)])
        for suffix in ("", "/kind", "/text"):
            check_origins(provenance, base + "/children/0" + suffix, [EXPECT(text)])

    for entry in provenance["entries"]:
        for origin in entry["origins"]:
            spans = [(origin["span"]["path"], origin["span"]["start"], origin["span"]["end"])]
            spans += [(s["path"], s["start"], s["end"]) for s in origin["include_chain"]]
            for span_tuple in spans:
                if span_tuple in (SOURCE_ALPHA, ALPHA_ID, ALPHA_TITLE, ALPHA_AUTHOR, ALPHA_URL):
                    raise SemanticError("unreferenced source must not contribute body provenance")
                if span_tuple[0] != C:
                    raise SemanticError("unexpected non-page provenance path")
            if origin["include_chain"]:
                raise SemanticError("citations page must have no include chains")

    node_page = {"kind": "page", "id": "citations"}
    node_alpha = {"kind": "reference_source", "id": "alpha"}
    node_zeta = {"kind": "reference_source", "id": "zeta"}

    def span(anchor):
        return {"path": anchor[0], "start": anchor[1], "end": anchor[2]}

    expected_deps = {
        "format": "bloodmark-dependencies/1",
        "nodes": [node_page, node_alpha, node_zeta],
        "edges": [
            {"from": node_page, "relation": "cites", "to": node_zeta,
             "at": span(CITE1), "include_chain": []},
            {"from": node_page, "relation": "cites", "to": node_zeta,
             "at": span(CITE2), "include_chain": []},
        ],
    }
    if dependencies != expected_deps:
        raise SemanticError("unexpected citations dependency graph")
    expected_sources = {
        "format": "bloodmark-sources/1",
        "sources": [
            {"id": "alpha", "title": "Alpha title", "author": "Alpha Author",
             "url": "https://example.test/alpha"},
            {"id": "zeta", "title": "Zeta title", "author": "Zeta Author",
             "url": "https://example.test/zeta"},
        ],
    }
    if sources != expected_sources:
        raise SemanticError("source registry must include every source sorted by ID")

    html = (CASE / "body.html").read_bytes()
    expected_html = _render_body(body)
    if html != expected_html:
        raise SemanticError("citations body.html does not match RENDER-CONTRACT bytes")
    if b"\r" in html or not html.endswith(b"\n"):
        raise SemanticError("citations body.html must be LF-terminated UTF-8")
    if html.count(b'<section class="endnotes">') != 1 or html.count(b"<li id=") != 3:
        raise SemanticError("expected one endnote section with three notes")
    expected_labels = [b"Back to reference 1.1", b"Back to reference 1.2",
                       b"Back to reference 2.1", b"Back to reference 3.1"]
    positions = [html.index(label) for label in expected_labels]
    if positions != sorted(positions):
        raise SemanticError("backlink order must follow endnote and occurrence order")
    if b'<li id="fn-1">Zeta Author. Zeta title. <a href="https://example.test/zeta">https://example.test/zeta</a>' not in html:
        raise SemanticError("citation endnote rendered content mismatch")


def check_case():
    artifacts, inputs = validate_case(CASE, ARTIFACTS, PAIRS)
    check_artifacts(artifacts, inputs)
    return artifacts, inputs


if __name__ == "__main__":
    check_case()
    print("PASS citations fixture")
