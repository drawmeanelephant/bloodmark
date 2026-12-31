#!/usr/bin/env python3
"""Check escapes, multibyte source mapping, merged origins and empty text omission."""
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
E = "pages/escapes.bmark"
ARTIFACTS = ("body", "provenance", "dependencies", "sources")
PAIRS = (("body", "provenance"),)

ROOT = (E, 27, 289)
PAGE_ID = (E, 44, 53)
HEADING = (E, 102, 154)
LEVEL = (E, 119, 120)
HEADING_ID = (E, 126, 135)
HEADING_TEXT = (E, 143, 152)
PARAGRAPH = (E, 160, 281)
TEXT1 = (E, 182, 226)
LITERAL1 = (E, 195, 224)
TEXT2 = (E, 228, 245)
LITERAL2 = (E, 241, 243)
TEXT3 = (E, 247, 278)
LITERAL3 = (E, 260, 276)


def decode_literal(token: bytes, base: int):
    """Decode one Blood string literal to bytes with absolute per-byte source spans."""
    if len(token) < 2 or token[:1] != b'"' or token[-1:] != b'"':
        raise SemanticError("not a complete string literal token")
    simple = {
        b'"': b'"', b"\\": b"\\", b"n": b"\n",
        b"r": b"\r", b"t": b"\t",
    }
    decoded = bytearray()
    spans: list[tuple[int, int]] = []
    i = 1
    while i < len(token) - 1:
        start = i
        if token[i:i + 1] == b"\\":
            nxt = token[i + 1:i + 2]
            if nxt == b"u":
                if token[i:i + 6] != b"\\u{24}":
                    raise SemanticError(f"unsupported escape at {base + i}")
                scalar = b"$"
                i += 6
            elif nxt in simple:
                scalar = simple[nxt]
                i += 2
            else:
                raise SemanticError(f"invalid escape at {base + i}")
        else:
            first = token[i]
            if first == 0:
                raise SemanticError("NUL in literal")
            length = 1 if first < 0x80 else 2 if first < 0xE0 else 3 if first < 0xF0 else 4
            scalar = token[i:i + length]
            try:
                character = scalar.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise SemanticError("invalid UTF-8 scalar in literal") from exc
            if len(character) != 1 or character in '\0$"\\\r\n':
                raise SemanticError("forbidden literal scalar")
            i += length
        decoded.extend(scalar)
        spans.extend([(base + start, base + i)] * len(scalar))
    if i != len(token) - 1:
        raise SemanticError("literal token did not end at closing quote")
    return bytes(decoded), spans


def check_artifacts(artifacts, inputs):
    data = inputs[E]
    body = artifacts["body"]
    provenance = artifacts["provenance"]

    if body["page"] != "escapes":
        raise SemanticError("unexpected escapes page id")

    token1 = data[LITERAL1[1]:LITERAL1[2]]
    token2 = data[LITERAL2[1]:LITERAL2[2]]
    token3 = data[LITERAL3[1]:LITERAL3[2]]
    source_span_matches(inputs, TEXT1, b'Text { text: "q\\" b\\\\ t\\t r\\r n\\n d\\u{24}" }')
    source_span_matches(inputs, TEXT2, b'Text { text: "" }')
    source_span_matches(inputs, TEXT3, 'Text { text: " café 雪😀" }'.encode())
    if token2 != b'""':
        raise SemanticError("empty text literal anchor mismatch")
    if token1 != b'"q\\" b\\\\ t\\t r\\r n\\n d\\u{24}"':
        raise SemanticError("escaped text literal anchor mismatch")
    if token3 != '" café 雪😀"'.encode():
        raise SemanticError("multibyte text literal anchor mismatch")

    decoded1, spans1 = decode_literal(token1, LITERAL1[1])
    decoded2, spans2 = decode_literal(token2, LITERAL2[1])
    decoded3, spans3 = decode_literal(token3, LITERAL3[1])
    expected1 = 'q" b\\ t\t r\r n\n d$'.encode()
    if decoded1 != expected1 or decoded2 != b"" or decoded3 != " café 雪😀".encode():
        raise SemanticError("decoded literal bytes differ from contract expectations")
    if len(spans1) != len(decoded1) or len(spans2) != 0 or len(spans3) != len(decoded3):
        raise SemanticError("decoded byte span map length mismatch")

    # Each escape's decoded byte maps to the complete original escape span.
    for value, source in (
        (b'"', b'\\"'), (b"\\", b"\\\\"), (b"\t", b"\\t"),
        (b"\r", b"\\r"), (b"\n", b"\\n"), (b"$", b"\\u{24}"),
    ):
        index = decoded1.index(value[0])
        start, end = spans1[index]
        if data[start:end] != source:
            raise SemanticError(
                f"escape {source!r} mapped to {data[start:end]!r} at [{start},{end})"
            )
    # Every decoded byte of a multibyte literal scalar maps to that scalar's full UTF-8 span.
    merged = decoded1 + decoded3
    merged_spans = spans1 + spans3
    for sequence, expected_length in (("é".encode(), 2), ("雪".encode(), 3), ("😀".encode(), 4)):
        start_index = merged.index(sequence)
        mapped = set(merged_spans[start_index:start_index + len(sequence)])
        if len(mapped) != 1:
            raise SemanticError(f"multibyte scalar {sequence!r} has inconsistent mapped span")
        span_start, span_end = mapped.pop()
        if span_end - span_start != expected_length or data[span_start:span_end] != sequence:
            raise SemanticError(f"multibyte scalar {sequence!r} span mismatch")

    if body["blocks"][0] != {
        "kind": "heading", "level": 1, "id": "escapes",
        "children": [{"kind": "text", "text": "Escapes"}],
    }:
        raise SemanticError("unexpected escapes heading block")
    paragraph = body["blocks"][1]
    if paragraph != {
        "kind": "paragraph", "children": [{"kind": "text", "text": merged.decode()}],
    }:
        raise SemanticError("escapes paragraph must be one merged text node")
    if body["endnotes"] != []:
        raise SemanticError("escapes fixture must have no endnotes")

    def assert_no_empty_text(value):
        if isinstance(value, list):
            for item in value:
                assert_no_empty_text(item)
        elif isinstance(value, dict):
            if value.get("kind") == "text" and value.get("text") == "":
                raise SemanticError("empty text node was not omitted")
            for item in value.values():
                assert_no_empty_text(item)

    assert_no_empty_text(body)
    if "".join([decoded1.decode(), decoded2.decode(), decoded3.decode()]) != merged.decode():
        raise SemanticError("merged text does not concatenate authored strings")

    check_origins(provenance, "", [EXPECT(ROOT)])
    check_origins(provenance, "/format", [EXPECT(ROOT)])
    check_origins(provenance, "/page", [EXPECT(PAGE_ID)])
    check_origins(provenance, "/blocks/0", [EXPECT(HEADING)])
    check_origins(provenance, "/blocks/0/kind", [EXPECT(HEADING)])
    check_origins(provenance, "/blocks/0/level", [EXPECT(LEVEL)])
    check_origins(provenance, "/blocks/0/id", [EXPECT(HEADING_ID)])
    for suffix in ("", "/kind", "/text"):
        check_origins(provenance, "/blocks/0/children/0" + suffix, [EXPECT(HEADING_TEXT)])
    check_origins(provenance, "/blocks/1", [EXPECT(PARAGRAPH)])
    check_origins(provenance, "/blocks/1/kind", [EXPECT(PARAGRAPH)])
    check_origins(provenance, "/blocks/1/children/0", [EXPECT(TEXT1), EXPECT(TEXT3)])
    check_origins(provenance, "/blocks/1/children/0/kind", [EXPECT(TEXT1), EXPECT(TEXT3)])
    check_origins(provenance, "/blocks/1/children/0/text", [EXPECT(LITERAL1), EXPECT(LITERAL3)])

    entries = entries_map(provenance)
    for origins in entries.values():
        for origin in origins:
            spans = [origin["span"], *origin["include_chain"]]
            for span in spans:
                if (span["path"], span["start"], span["end"]) in (TEXT2, LITERAL2):
                    raise SemanticError("omitted empty Text record appears in provenance")
                if span["path"] != E:
                    raise SemanticError("unexpected non-page source path in provenance")
    deps = artifacts["dependencies"]
    if deps != {
        "format": "bloodmark-dependencies/1",
        "nodes": [{"kind": "page", "id": "escapes"}],
        "edges": [],
    }:
        raise SemanticError("unexpected escapes dependency graph")
    if artifacts["sources"] != {"format": "bloodmark-sources/1", "sources": []}:
        raise SemanticError("unexpected escapes source registry")


def check_case():
    artifacts, inputs = validate_case(CASE, ARTIFACTS, PAIRS)
    check_artifacts(artifacts, inputs)
    return artifacts, inputs


if __name__ == "__main__":
    check_case()
    print("PASS escapes fixture")
