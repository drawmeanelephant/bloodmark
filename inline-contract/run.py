#!/usr/bin/env python3
"""Check candidate InlineMarkdown fixtures offline or against a markpage binary."""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).with_name("fixtures.json")
IR = ROOT / "ir-contract"
sys.path.insert(0, str(IR))
from check_semantics import canonical_bytes, verify_bytes
from check_relations import validate_endnotes, validate_graph

ARTIFACT_NAMES = ("body.json", "provenance.json", "dependencies.json", "sources.json", "html.html")
DIAGNOSTIC_FIELDS = {
    "code", "message", "markdown_start", "markdown_end", "markdown_span_text",
    "start", "end", "span_text",
}


def render(nodes: list[dict]) -> str:
    out = []
    for node in nodes:
        kind = node["kind"]
        if kind == "text":
            out.append(html.escape(node["text"], quote=False))
        elif kind == "code":
            out.append("<code>" + html.escape(node["text"], quote=False) + "</code>")
        elif kind in ("emph", "strong"):
            tag = "em" if kind == "emph" else "strong"
            out.append(f"<{tag}>{render(node['children'])}</{tag}>")
        else:
            raise ValueError(f"unsupported fixture IR kind: {kind}")
    return "".join(out)


def escaped_blood(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def source_page(source: str) -> str:
    return (
        'const DOCUMENT: Document = Document {\n'
        '  id: "inline-contract",\n  title: "Inline Contract",\n'
        '  needs: [],\n  body: [\n'
        f'    Heading {{ level: 1, id: "inline-contract", text: "Inline Contract" }},\n'
        f'    Paragraph {{ content: [InlineMarkdown {{ text: {escaped_blood(source)} }}] }},\n'
        '  ],\n}\n'
    )


def blood_string_map(source: str) -> tuple[bytes, bytes, list[tuple[int, int]]]:
    """Return the generated literal, decoded bytes, and each byte's original span."""
    token = escaped_blood(source).encode("utf-8")
    if len(token) < 2 or token[:1] != b'"' or token[-1:] != b'"':
        raise ValueError("invalid generated Blood string")
    decoded = bytearray()
    spans: list[tuple[int, int]] = []
    simple = {
        b'"': '"', b"\\": "\\", b"/": "/", b"b": "\b",
        b"f": "\f", b"n": "\n", b"r": "\r", b"t": "\t",
    }
    index = 1
    while index < len(token) - 1:
        start = index
        if token[index] != ord("\\"):
            first = token[index]
            length = (1 if first < 0x80 else 2 if first < 0xE0 else
                      3 if first < 0xF0 else 4)
            scalar = token[index:index + length].decode("utf-8")
            index += length
        else:
            index += 1
            escape = token[index:index + 1]
            index += 1
            if escape == b"u":
                value = int(token[index:index + 4], 16)
                index += 4
                if 0xD800 <= value <= 0xDBFF:
                    if token[index:index + 2] != b"\\u":
                        raise ValueError("unpaired high surrogate in generated string")
                    index += 2
                    low = int(token[index:index + 4], 16)
                    index += 4
                    if not 0xDC00 <= low <= 0xDFFF:
                        raise ValueError("invalid surrogate pair in generated string")
                    value = 0x10000 + ((value - 0xD800) << 10) + low - 0xDC00
                scalar = chr(value)
            else:
                scalar = simple[escape]
        encoded = scalar.encode("utf-8")
        decoded.extend(encoded)
        # Every decoded byte maps to the whole original scalar or escape span.
        spans.extend([(start, index)] * len(encoded))
    if index != len(token) - 1 or bytes(decoded) != source.encode("utf-8"):
        raise ValueError("generated Blood string does not decode to its fixture source")
    return token, bytes(decoded), spans


def mapped_range(page: bytes, source: str, start: int, end: int) -> tuple[int, int]:
    token, decoded, spans = blood_string_map(source)
    if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(decoded):
        raise ValueError("invalid nonempty decoded Markdown range")
    record = page.index(b"InlineMarkdown")
    literal = page.index(token, record)
    return literal + spans[start][0], literal + spans[end - 1][1]


def validate_fixtures(fixtures: list[dict]) -> tuple[list[dict], list[dict]]:
    accepts = [item for item in fixtures if item.get("status") == "accept"]
    rejects = [item for item in fixtures if item.get("status") == "reject"]
    if not accepts or not rejects or len(accepts) + len(rejects) != len(fixtures):
        raise ValueError("expected both accept and reject fixtures with known statuses")
    if len({item["name"] for item in fixtures}) != len(fixtures):
        raise ValueError("duplicate fixture name")
    for item in fixtures:
        if not item["source"]:
            raise ValueError(f"empty fixture source: {item['name']}")
        if item["status"] == "accept":
            if set(item) != {"name", "source", "status", "inline", "html"}:
                raise ValueError(f"invalid accepted fixture shape: {item['name']}")
            if render(item["inline"]) != item["html"]:
                raise ValueError(f"offline mismatch: {item['name']} HTML disagrees with inline IR")
            continue
        if set(item) != {"name", "source", "status", "diagnostic"}:
            raise ValueError(f"invalid rejection fixture shape: {item['name']}")
        diagnostic = item["diagnostic"]
        if set(diagnostic) != DIAGNOSTIC_FIELDS:
            raise ValueError(f"invalid diagnostic fixture shape: {item['name']}")
        if not re.fullmatch(r"E[A-Z]+", diagnostic["code"]) or not diagnostic["message"]:
            raise ValueError(f"invalid diagnostic code or message: {item['name']}")
        source = item["source"].encode("utf-8")
        markdown_start = diagnostic["markdown_start"]
        markdown_end = diagnostic["markdown_end"]
        if source[markdown_start:markdown_end] != diagnostic["markdown_span_text"].encode("utf-8"):
            raise ValueError(f"decoded Markdown span mismatch: {item['name']}")
        page = source_page(item["source"]).encode("utf-8")
        expected = mapped_range(page, item["source"], markdown_start, markdown_end)
        actual = (diagnostic["start"], diagnostic["end"])
        if actual != expected:
            raise ValueError(f"original byte span mismatch: {item['name']}: expected {expected}, got {actual}")
        if page[actual[0]:actual[1]] != diagnostic["span_text"].encode("utf-8"):
            raise ValueError(f"original span text mismatch: {item['name']}")
        record_start = page.index(b"InlineMarkdown")
        record_end = page.index(b" }]", record_start) + 2
        if not record_start <= actual[0] < actual[1] <= record_end:
            raise ValueError(f"diagnostic escapes inline record: {item['name']}")
    return accepts, rejects


def expected_stderr(item: dict) -> bytes:
    diagnostic = item["diagnostic"]
    record = {
        "code": diagnostic["code"], "path": "page.bmark",
        "start": diagnostic["start"], "end": diagnostic["end"],
        "message": diagnostic["message"],
    }
    return json.dumps([record], ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"


def expected_body(item: dict) -> dict:
    return {
        "format": "bloodmark-body/1",
        "page": "inline-contract",
        "blocks": [
            {
                "kind": "heading",
                "level": 1,
                "id": "inline-contract",
                "children": [{"kind": "text", "text": "Inline Contract"}],
            },
            {"kind": "paragraph", "children": item["inline"]},
        ],
        "endnotes": [],
    }


def expected_dependencies() -> dict:
    return {
        "format": "bloodmark-dependencies/1",
        "nodes": [{"kind": "page", "id": "inline-contract"}],
        "edges": [],
    }


def expected_sources() -> dict:
    return {"format": "bloodmark-sources/1", "sources": []}


def validate_candidate_artifacts(output: Path, item: dict) -> None:
    actual_names = {path.name for path in output.iterdir()}
    if actual_names != set(ARTIFACT_NAMES):
        raise ValueError(
            f"candidate artifact inventory mismatch: {item['name']}: "
            f"expected {sorted(ARTIFACT_NAMES)}, got {sorted(actual_names)}"
        )
    data = {name: (output / name).read_bytes() for name in ARTIFACT_NAMES}
    body = json.loads(data["body.json"])
    if canonical_bytes(body) != canonical_bytes(expected_body(item)):
        raise ValueError(f"candidate IR mismatch: {item['name']}")
    verify_bytes(data["body.json"], data["provenance.json"])
    validate_endnotes(body)

    dependencies = json.loads(data["dependencies.json"])
    sources = json.loads(data["sources.json"])
    for name, value in (("dependencies.json", dependencies), ("sources.json", sources)):
        if canonical_bytes(value) != data[name]:
            raise ValueError(f"candidate {name} is not canonically serialized: {item['name']}")
    if canonical_bytes(dependencies) != canonical_bytes(expected_dependencies()):
        raise ValueError(f"candidate dependency graph mismatch: {item['name']}")
    if canonical_bytes(sources) != canonical_bytes(expected_sources()):
        raise ValueError(f"candidate source registry mismatch: {item['name']}")
    validate_graph(dependencies, sources)

    heading = '<h1 id="inline-contract">Inline Contract</h1>\n'
    expected_html = (heading + f"<p>{item['html']}</p>\n").encode()
    if data["html.html"] != expected_html:
        raise ValueError(f"candidate HTML mismatch: {item['name']}")


def run_candidate(binary: Path, fixtures: list[dict]) -> None:
    accepts, rejects = validate_fixtures(fixtures)
    adapter = ROOT / "host-checks" / "structured_adapter.py"
    with tempfile.TemporaryDirectory(prefix="inline-contract-") as temp:
        base = Path(temp)
        content = base / "content"
        content.mkdir()
        publication = base / "publication"
        for index, item in enumerate(accepts + rejects):
            output = base / str(index)
            page = source_page(item["source"]).encode("utf-8")
            (content / "page.bmark").write_bytes(page)
            proc = subprocess.run(
                [sys.executable, str(adapter), str(binary), "--content-root", content,
                 "--output-dir", output, "--publication-dir", publication],
                capture_output=True, timeout=30,
            )
            if proc.stdout or publication.exists():
                raise ValueError(f"unexpected output or publication: {item['name']}")
            if item["status"] == "reject":
                if proc.returncode != 1 or output.exists():
                    raise ValueError(f"expected rejection: {item['name']}")
                expected = expected_stderr(item)
                if proc.stderr != expected:
                    raise ValueError(
                        f"candidate diagnostic mismatch: {item['name']}: "
                        f"expected {expected!r}, got {proc.stderr!r}"
                    )
                continue
            if proc.returncode or proc.stderr:
                raise ValueError(f"candidate failed for {item['name']}: {proc.stderr.decode(errors='replace')}")
            validate_candidate_artifacts(output, item)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, help="candidate markpage executable")
    args = parser.parse_args()
    try:
        fixtures = json.loads(FIXTURES.read_text(encoding="utf-8"))
        accepts, rejects = validate_fixtures(fixtures)
        print(f"offline consistency: {len(accepts)} accepted expectations and {len(rejects)} exact rejection cases")
        if args.binary:
            run_candidate(args.binary, fixtures)
            print(f"candidate passed all {len(fixtures)} cases")
    except (OSError, KeyError, TypeError, ValueError, UnicodeError, json.JSONDecodeError) as exc:
        print(f"inline contract failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
