#!/usr/bin/env python3
"""Black-box integration checks for parser behavior outside the fixture corpus.

Run with the parser executable as argv, for example:
    python3 parser-contract/test_adapter.py ./build/blood-parser --projection-json
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import unittest


COMMAND = sys.argv[1:]


def byte_span(source: bytes, needle: bytes, start: int = 0) -> list[int]:
    at = source.index(needle, start)
    return [at, at + len(needle)]


def record(source: bytes, name: bytes, fields: list[dict]) -> dict:
    start = source.index(name, source.index(b"= ") + 2)
    return {
        "root": "DOCUMENT",
        "value": {"kind": "record", "name": name.decode("ascii"),
                  "span": [start, len(source)], "fields": fields},
    }


def field(source: bytes, name: bytes, node: dict, from_pos: int = 0) -> dict:
    return {"name": name.decode("ascii"), "name_span": byte_span(source, name, from_pos), "value": node}


def diagnostic(code: str, source: bytes, token: bytes | None = None, start: int = 0) -> dict:
    if token is None:
        at = len(source)
        return {"code": code, "start": at, "end": at}
    a, b = byte_span(source, token, start)
    return {"code": code, "start": a, "end": b}


class ParserAdapter(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not COMMAND:
            raise RuntimeError("pass the parser executable as argv")

    def parse(self, source: bytes) -> dict:
        result = subprocess.run(COMMAND, input=source, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, check=False, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        return json.loads(result.stdout.decode("utf-8"))

    def assert_parse(self, source: str, expected: dict) -> None:
        raw = source.encode("utf-8")
        self.assertEqual(self.parse(raw), expected)

    def assert_projection(self, source: bytes, expected: dict) -> None:
        self.assertEqual(self.parse(source), expected)

    def test_accepts_identifiers_nested_values_and_single_trailing_commas(self) -> None:
        text = 'const DOCUMENT: Document = Document {_x2: [true, Item {a_b: 7,},], z: false,}'
        source = text.encode()
        arr_start, arr_end = byte_span(source, b"[true, Item {a_b: 7,},]")
        rec_start, rec_end = byte_span(source, b"Item {a_b: 7,}")
        int_start, int_end = byte_span(source, b"7")
        fields = [
            field(source, b"_x2", {"kind": "array", "span": [arr_start, arr_end], "items": [
                {"kind": "boolean", "span": byte_span(source, b"true"), "value": True},
                {"kind": "record", "name": "Item", "span": [rec_start, rec_end], "fields": [
                    field(source, b"a_b", {"kind": "integer", "span": [int_start, int_end], "value": 7})
                ]},
            ]}),
            field(source, b"z", {"kind": "boolean", "span": byte_span(source, b"false"), "value": False}),
        ]
        self.assert_parse(text, record(source, b"Document", fields))

    def test_preserves_duplicate_field_order_and_mixed_utf8_escape_anchors(self) -> None:
        text = 'const DOCUMENT: Document = Document {x: "é\\n🩸\\u{24}", x: 2}'
        source = text.encode("utf-8")
        string_token = '"é\\n🩸\\u{24}"'.encode()
        string_start, string_end = byte_span(source, string_token)
        literal_e = byte_span(source, "é".encode(), string_start)
        escaped_n = byte_span(source, b"\\n", literal_e[1])
        literal_emoji = byte_span(source, "🩸".encode(), escaped_n[1])
        escaped_dollar = byte_span(source, b"\\u{24}", literal_emoji[1])
        second_x = byte_span(source, b"x", source.index(b", x:") + 2)
        second_two = byte_span(source, b"2", second_x[1])
        fields = [
            field(source, b"x", {"kind": "string", "span": [string_start, string_end],
                                  "value": "é\n🩸$",
                                  "map": [literal_e, literal_e, escaped_n,
                                          *([literal_emoji] * 4), escaped_dollar]}),
            {"name": "x", "name_span": second_x,
             "value": {"kind": "integer", "span": second_two, "value": 2}},
        ]
        self.assert_parse(text, record(source, b"Document", fields))

    def test_lexical_error_takes_priority_over_earlier_parse_error(self) -> None:
        source = b'const DOCUMENT: Document = Document {x: ] @}'
        self.assert_projection(source, diagnostic("ELEX", source, b"@"))

    def test_lexer_reports_first_of_multiple_lexical_errors(self) -> None:
        source = b'const DOCUMENT: Document = Document {x: @, y: #}'
        self.assert_projection(source, diagnostic("ELEX", source, b"@"))

    def test_parser_reports_first_of_multiple_syntax_errors(self) -> None:
        source = b'const DOCUMENT: Document = Document {x: ], y: [}'
        self.assert_projection(source, diagnostic("ESYNTAX", source, b"]"))

    def test_crlf_is_valid_between_tokens_and_spans_remain_byte_based(self) -> None:
        source = b'const DOCUMENT: Document = Document {\r\nx: 1\r\n}'
        root_start = source.index(b"Document {", source.index(b"= "))
        root_end = source.rindex(b"}") + 1
        x = byte_span(source, b"x:")
        one = byte_span(source, b"1")
        expected = {"root": "DOCUMENT", "value": {"kind": "record", "name": "Document",
                    "span": [root_start, root_end], "fields": [
                        {"name": "x", "name_span": [x[0], x[0] + 1],
                         "value": {"kind": "integer", "span": one, "value": 1}}]}}
        self.assert_projection(source, expected)

    def test_invalid_sequence_starts_after_valid_prefix(self) -> None:
        prefix = "// café🩸".encode()
        for bad in (b"\x80", b"\xe2(\xa1", b"\xed\xa0\x80", b"\xf0\x90\x80", b"\xe2\x82x", b"\xff"):
            with self.subTest(bad=bad):
                self.assert_projection(prefix + bad, {"code": "EUTF8", "start": len(prefix), "end": len(prefix)+1})

    def test_bad_escape_spans_complete_scalar(self) -> None:
        bad = "\\雪".encode()
        source = b'const DOCUMENT: Document = Document {x: "' + bad + b'"}'
        self.assert_projection(source, diagnostic("ELEX", source, bad))

    def test_actual_page_and_fragment_anchors(self) -> None:
        project = Path(__file__).resolve().parents[1]
        fixtures = project / "ir-contract/roundtrip/inputs"
        for path, root in ((project / "acceptance/cases/01-success/source.bmark", "Document"),
                           (fixtures / "pages/roundtrip.bmark", "Document"),
                           (fixtures / "includes/detail.bmark", "Fragment")):
            raw = path.read_bytes()
            tree = self.parse(raw)
            self.assertEqual(tree["root"], root.upper())
            self.assertEqual(tree["value"]["span"],
                             [raw.index(root.encode() + b" {"), raw.rindex(b"}") + 1])
        fields = tree["value"]["fields"]
        paragraph = fields[1]["value"]["items"][0]
        first, second = paragraph["fields"][0]["value"]["items"]
        self.assertEqual(first["fields"][0]["value"]["map"][2:4], [[103, 105], [103, 105]])
        self.assertEqual(second["fields"][0]["value"]["map"][4], [131, 133])

    def test_reserved_word_cannot_be_a_field_identifier(self) -> None:
        source = b'const DOCUMENT: Document = Document {true: 1}'
        self.assert_projection(source, diagnostic("ESYNTAX", source, b"true"))

    def test_second_trailing_comma_is_rejected(self) -> None:
        source = b'const DOCUMENT: Document = Document {x: 1,,}'
        self.assert_projection(source, diagnostic("ESYNTAX", source, b",",
                                                   source.index(b",,") + 1))

    def test_document_root_type_must_match_declaration(self) -> None:
        source = b'const DOCUMENT: Document = Fragment {}'
        self.assert_projection(source, diagnostic("ESYNTAX", source, b"Fragment", source.index(b"= ")))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
