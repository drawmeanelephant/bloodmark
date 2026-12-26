#!/usr/bin/env python3
"""Check candidate InlineMarkdown fixtures offline or against a markpage binary."""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).with_name("fixtures.json")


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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, help="candidate markpage executable")
    args = parser.parse_args()
    fixtures = json.loads(FIXTURES.read_text(encoding="utf-8"))
    accepts = [item for item in fixtures if item["status"] == "accept"]
    rejects = [item for item in fixtures if item["status"] == "reject"]
    if not accepts or not rejects or len(accepts) + len(rejects) != len(fixtures):
        raise SystemExit("expected both accept and reject fixtures with known statuses")
    if len({item["name"] for item in fixtures}) != len(fixtures):
        raise SystemExit("duplicate fixture name")
    for item in fixtures:
        if not item["source"] or (item["status"] == "reject" and not item["error"]):
            raise SystemExit(f"incomplete fixture: {item['name']}")
    for item in accepts:
        if render(item["inline"]) != item["html"]:
            raise SystemExit(f"offline mismatch: {item['name']} HTML disagrees with inline IR")
    print(f"offline consistency: {len(accepts)} accepted expectations and {len(rejects)} rejection cases")
    if not args.binary:
        return 0

    adapter = ROOT / "host-checks" / "structured_adapter.py"
    with tempfile.TemporaryDirectory(prefix="inline-contract-") as temp:
        base = Path(temp)
        content = base / "content"
        content.mkdir()
        publication = base / "publication"
        for index, item in enumerate(accepts + rejects):
            output = base / str(index)
            page = source_page(item["source"]).encode()
            (content / "page.bmark").write_bytes(page)
            proc = subprocess.run(
                [sys.executable, str(adapter), str(args.binary), "--content-root", content,
                 "--output-dir", output, "--publication-dir", publication],
                capture_output=True, timeout=30,
            )
            if proc.stdout or publication.exists():
                raise SystemExit(f"unexpected output or publication: {item['name']}")
            if item["status"] == "reject":
                if proc.returncode != 1 or output.exists():
                    raise SystemExit(f"expected rejection: {item['name']}")
                diagnostic, = json.loads(proc.stderr)
                start = page.index(b"InlineMarkdown")
                end = page.index(b" }]", start) + 2
                if (diagnostic["path"] != "page.bmark" or not diagnostic["code"]
                        or not start <= diagnostic["start"] < diagnostic["end"] <= end):
                    raise SystemExit(f"expected inline diagnostic: {item['name']}")
                continue
            if proc.returncode or proc.stderr:
                raise SystemExit(f"candidate failed for {item['name']}: {proc.stderr.decode(errors='replace')}")
            body = json.loads((output / "body.json").read_bytes())
            expected = {"kind": "paragraph", "children": item["inline"]}
            if body["blocks"][1:] != [expected]:
                raise SystemExit(f"candidate IR mismatch: {item['name']}")
            heading = '<h1 id="inline-contract">Inline Contract</h1>\n'
            if (output / "html.html").read_bytes() != (heading + f"<p>{item['html']}</p>\n").encode():
                raise SystemExit(f"candidate HTML mismatch: {item['name']}")
    print(f"candidate passed all {len(fixtures)} cases")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
