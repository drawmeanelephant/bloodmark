#!/usr/bin/env python3
"""Verify the pinned CommonMark and GFM fixture corpus without network access."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CM_DIR = ROOT / "upstream/commonmark/0.31.2"
GFM_DIR = ROOT / "upstream/gfm/0.29-gfm"

PINNED_SHA256 = {
    "upstream/commonmark/0.31.2/spec.txt": "257c41ad946f7a1414a499aca402a1aa8fdac3678532266611348c1cf54f4b80",
    "upstream/commonmark/0.31.2/spec.json": "d431b29d97b6f73e69d547109cf5081578fac931e72afe95639ebe766c1b2a20",
    "upstream/gfm/0.29-gfm/spec.txt": "7d8e5814befec287ac116786d81ff14e0adc9b13295b4494649e995408fd871c",
    "upstream/gfm/0.29-gfm/4.10-tables.json": "c669aaab2f1971ac67944c4ed0f9eea2cedd4caf5b11e18df94e584104d475cb",
    "upstream/gfm/0.29-gfm/5.3-task-list-items.json": "fa52c18cf4bbcf3ba4f4f7ee4d717d4d894d3aded4a6c00058f2943315b9394c",
    "upstream/gfm/0.29-gfm/6.5-strikethrough.json": "128f290b03d5143b77ae922a945fb6f593d6a6295ce891cebd669e3ef1985880",
    "upstream/gfm/0.29-gfm/6.9-autolinks.json": "1e045698bf863b1d70dc8331aaded90c9ae7ee1a623e56e672e8932ab0bca97c",
}

GFM_SECTIONS = {
    "4.10-tables": ("Tables (extension)", 8),
    "5.3-task-list-items": ("Task list items (extension)", 2),
    "6.5-strikethrough": ("Strikethrough (extension)", 2),
    "6.9-autolinks": ("Autolinks (extension)", 11),
}


def parse_examples(path: Path, *, gfm: bool) -> list[dict]:
    """Reproduce upstream spec_tests.py's example extraction convention."""
    state = 0  # 0 prose, 1 Markdown input, 2 expected HTML
    section = ""
    example = 0
    start_line = 0
    markdown: list[str] = []
    html: list[str] = []
    extensions: list[str] = []
    result: list[dict] = []

    with path.open("r", encoding="utf-8", newline="\n") as source:
        for line_number, line in enumerate(source, start=1):
            stripped = line.strip()
            if stripped.startswith("`" * 32 + " example") and (gfm or stripped == "`" * 32 + " example"):
                state = 1
                extensions = stripped[32 + len(" example"):].split() if gfm else []
                markdown, html, start_line = [], [], 0
            elif (state == 2 if not gfm else state != 0) and stripped == "`" * 32:
                example += 1
                record = {
                    "markdown": "".join(markdown).replace("→", "\t"),
                    "html": "".join(html).replace("→", "\t"),
                    "example": example,
                    "start_line": start_line,
                    "end_line": line_number,
                    "section": section,
                }
                if gfm:
                    record["extensions"] = extensions
                    record["disabled"] = "disabled" in extensions
                result.append(record)
                state = 0
                markdown, html, start_line = [], [], 0
            elif stripped == "." and state:
                state = 2
            elif state == 1:
                if not start_line:
                    start_line = line_number - 1
                markdown.append(line)
            elif state == 2:
                html.append(line)
            elif state == 0 and re.match(r"#+ ", line):
                section = re.sub(r"#+ ", "", line).strip()
    return result


def json_bytes(value: object, *, newline: bool) -> bytes:
    rendered = json.dumps(value, ensure_ascii=False, indent=2)
    if newline:
        rendered += "\n"
    return rendered.encode("utf-8")


def fail(message: str) -> None:
    raise ValueError(message)


def main() -> int:
    try:
        for relative, expected in PINNED_SHA256.items():
            path = ROOT / relative
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
            if actual != expected:
                fail(f"SHA-256 mismatch: {relative}: {actual}")

        commonmark = parse_examples(CM_DIR / "spec.txt", gfm=False)
        if len(commonmark) != 652:
            fail(f"CommonMark example count is {len(commonmark)}, expected 652")
        if json_bytes(commonmark, newline=False) != (CM_DIR / "spec.json").read_bytes():
            fail("CommonMark spec.json does not reproduce from pinned spec.txt")

        gfm = parse_examples(GFM_DIR / "spec.txt", gfm=True)
        for stem, (section, expected_count) in GFM_SECTIONS.items():
            selected = [item for item in gfm if item["section"] == section]
            if len(selected) != expected_count:
                fail(f"{section}: found {len(selected)} examples, expected {expected_count}")
            path = GFM_DIR / f"{stem}.json"
            if json_bytes(selected, newline=True) != path.read_bytes():
                fail(f"{path.relative_to(ROOT)} does not reproduce from pinned spec.txt")

        if sum(1 for item in gfm if item["section"] in {s for s, _ in GFM_SECTIONS.values()}) != 23:
            fail("GFM selected section total is not 23")
        disabled = [item for item in gfm if item["section"] == "Task list items (extension)" and item["disabled"]]
        if len(disabled) != 2:
            fail(f"GFM disabled task-list example count is {len(disabled)}, expected 2")

        print("Corpus verified: CommonMark 0.31.2 (652); GFM 0.29-gfm (23 across 4 sections, 2 disabled).")
        return 0
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
        print(f"corpus verification failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
