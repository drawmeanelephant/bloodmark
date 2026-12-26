import json
import unittest

from check_semantics import (
    SemanticError,
    _walk,
    canonical_bytes,
    validate_pair,
    verify_bytes,
)


def fixture_pair():
    body = {
        "format": "bloodmark-body/1",
        "page": "p",
        "blocks": [{"kind": "callout", "style": "note", "title": "a/b~c", "text": "x"}],
        "endnotes": [],
    }
    provenance = {
        "format": "bloodmark-provenance/1",
        "page": "p",
        "entries": [],
    }
    for pointer, _ in sorted((pair for pair in _walk(body) if not isinstance(pair[1], list)), key=lambda item: item[0].encode("utf-8")):
        provenance["entries"].append({
            "pointer": pointer,
            "origins": [{"span": {"path": "p.bmark", "start": 0, "end": 1}, "include_chain": []}],
        })
    return body, provenance


class SemanticCheckerTests(unittest.TestCase):
    def test_complete_pair_and_canonical_bytes_pass(self):
        body, provenance = fixture_pair()
        verify_bytes(canonical_bytes(body), canonical_bytes(provenance))

    def test_pointer_escapes_are_decoded_and_resolved(self):
        body, provenance = fixture_pair()
        body["blocks"][0]["a/b~c"] = "extra"
        provenance["entries"] = []
        for pointer, _ in sorted((pair for pair in _walk(body) if not isinstance(pair[1], list)), key=lambda item: item[0].encode("utf-8")):
            provenance["entries"].append({
                "pointer": pointer,
                "origins": [{"span": {"path": "p", "start": 0, "end": 0}, "include_chain": []}],
            })
        self.assertIn("/blocks/0/a~1b~0c", [entry["pointer"] for entry in provenance["entries"]])
        validate_pair(body, provenance)

    def test_array_entry_fails(self):
        body, provenance = fixture_pair()
        provenance["entries"].insert(1, {
            "pointer": "/blocks", "origins": provenance["entries"][0]["origins"]
        })
        with self.assertRaisesRegex(SemanticError, "unexpected array pointer"):
            validate_pair(body, provenance)

    def test_missing_scalar_coverage_fails(self):
        body, provenance = fixture_pair()
        provenance["entries"].pop()
        with self.assertRaisesRegex(SemanticError, "missing provenance coverage"):
            validate_pair(body, provenance)

    def test_unresolved_pointer_fails(self):
        body, provenance = fixture_pair()
        provenance["entries"][0]["pointer"] = "/missing"
        with self.assertRaisesRegex(SemanticError, "unresolved provenance pointer"):
            validate_pair(body, provenance)

    def test_pointer_order_and_duplicate_fail(self):
        body, provenance = fixture_pair()
        provenance["entries"][0], provenance["entries"][1] = provenance["entries"][1], provenance["entries"][0]
        with self.assertRaisesRegex(SemanticError, "not strictly sorted"):
            validate_pair(body, provenance)
        body, provenance = fixture_pair()
        provenance["entries"][1]["pointer"] = provenance["entries"][0]["pointer"]
        with self.assertRaises(SemanticError):
            validate_pair(body, provenance)

    def test_invalid_span_and_page_mismatch_fail(self):
        body, provenance = fixture_pair()
        provenance["entries"][0]["origins"][0]["span"]["start"] = 2
        provenance["entries"][0]["origins"][0]["span"]["end"] = 1
        with self.assertRaisesRegex(SemanticError, "ordered uint32"):
            validate_pair(body, provenance)
        body, provenance = fixture_pair()
        provenance["page"] = "other"
        with self.assertRaisesRegex(SemanticError, "page IDs differ"):
            validate_pair(body, provenance)

    def test_noncanonical_bytes_fail(self):
        body, provenance = fixture_pair()
        body_bytes = json.dumps(body, indent=2).encode("utf-8")
        with self.assertRaisesRegex(SemanticError, "body is not in canonical"):
            verify_bytes(body_bytes, canonical_bytes(provenance))

    def test_canonical_controls_use_lowercase_u_escape(self):
        self.assertEqual(canonical_bytes({"x": "\n\t"}), b'{"x":"\\u000a\\u0009"}\n')


if __name__ == "__main__":
    unittest.main()
