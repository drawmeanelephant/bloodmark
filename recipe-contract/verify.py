#!/usr/bin/env python3
"""Offline consistency verifier for the hand-authored recipe-contract fixtures.

This checks fixture shape, source maps, canonical JSON, graph/link consistency
and pinned HTML bytes. It does not run a Blood Mark compiler or the Cooklang
adapter, and it does not prove host conformance.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "ir-contract"))
from check_semantics import canonical_bytes, load_json  # noqa: E402
from check_relations import validate_graph  # noqa: E402

ADAPTER_IDENTITY = "boris-cooklang-seam-v1"
REQUIRED_CASES = {
    "empty-timer",
    "frontmatter",
    "frontmatter-trailing-space",
    "preparation-timer",
    "recipe-ref-invalid-id",
    "recipe-ref-missing",
    "recipe-reference",
    "recipe-reference-repeated",
    "recipe-url-text",
    "source-map",
    "unclosed-braces",
}

ADAPTER_FATAL_MESSAGES = {
    "control characters are unsupported in Cooklang bodies",
    "Cooklang recipe reference is not a valid page id: use `./` plus a content-root-relative path without traversal, whitespace, or `|`, `[`, `]`, `#`, `?`, `%`",
    "Cooklang recipe reference is not a valid page id: remove traversal, whitespace, and `|`, `[`, `]`, `#`, `?`, `%`",
    "Cooklang timer needs a name or a `{duration}`",
    "Cooklang token name is too long",
    "Cooklang section needs a name between its `=` markers",
    "too many ingredients in one recipe",
    "too many cookware items in one recipe",
    "too many timers in one recipe",
}

ADAPTER_WARNING_DETAILS = {
    "unclosed-braces": {"unclosed `{` (no `}` on the line)"},
    "unclosed-preparation": {"unclosed preparation `(` (no `)` on the line)"},
    "unclosed-block-comment": {"unclosed block comment `[-` (no `-]` in the step)"},
}

PAGE_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*(?:/[a-z0-9]+(?:-[a-z0-9]+)*)*$")
RECIPE_REF_ELINK = re.compile(
    r'^recipe reference target "([^"]+)" (not found in the page graph|is not a valid page id)$'
)
PARAGRAPH_FIELDS = {"children", "kind"}
TEXT_FIELDS = {"kind", "text"}
HEADING_FIELDS = {"children", "id", "kind", "level"}
LIST_FIELDS = {"items", "kind", "ordered", "start", "tight"}
LIST_ITEM_FIELDS = {"checked", "children"}
LINK_FIELDS = {"children", "destination", "kind", "title"}
RECIPE_FIELDS = {"blocks", "cookware", "ingredients", "kind", "timers"}
QUANTITY_FIELDS = {"amount", "unit"}
INGREDIENT_FIELDS = {"name", "preparation", "quantity", "recipe_ref"}
COOKWARE_FIELDS = {"name", "quantity"}
TIMER_FIELDS = {"name", "quantity"}


class VerificationError(ValueError):
    pass


def check(condition: bool, message: str) -> None:
    if not condition:
        raise VerificationError(message)


def decode_blood_string(data: bytes, quote: int) -> tuple[bytes, list[tuple[int, int]], int, int]:
    """Decode one parser-contract string literal and map each decoded byte."""
    check(data[quote : quote + 1] == b'"', "expected string literal opening quote")
    out = bytearray()
    mapping: list[tuple[int, int]] = []
    simple = {
        ord("\\"): b"\\",
        ord('"'): b'"',
        ord("n"): b"\n",
        ord("r"): b"\r",
        ord("t"): b"\t",
    }
    i = quote + 1
    while i < len(data):
        byte = data[i]
        if byte == ord('"'):
            return bytes(out), mapping, quote, i + 1
        if byte == ord("\\"):
            start = i
            i += 1
            check(i < len(data), "truncated string escape")
            esc = data[i]
            if esc == ord("u"):
                check(data[i : i + 5] == b"{24}", "invalid string escape")
                value = b"$"
                i += 5
            elif esc in simple:
                value = simple[esc]
                i += 1
            else:
                raise VerificationError("invalid string escape")
            out.extend(value)
            mapping.extend([(start, i)] * len(value))
            continue
        start = i
        if byte < 0x80:
            length = 1
        elif byte < 0xE0:
            length = 2
        elif byte < 0xF0:
            length = 3
        else:
            length = 4
        raw = data[i : i + length]
        check(len(raw) == length, "truncated UTF-8 scalar")
        try:
            scalar = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise VerificationError("invalid UTF-8 in string literal") from exc
        check(len(scalar) == 1, "invalid UTF-8 scalar")
        check(scalar not in {"\0", "$", '"', "\\", "\r", "\n"}, "forbidden literal string scalar")
        out.extend(raw)
        mapping.extend([(start, i + length)] * length)
        i += length
    raise VerificationError("unterminated string literal")


def map_decoded_range(
    decoded: bytes,
    mapping: list[tuple[int, int]],
    closing_quote: int,
    start: int,
    end: int,
) -> tuple[int, int]:
    check(isinstance(start, int) and isinstance(end, int), "decoded range bounds must be integers")
    check(0 <= start <= end <= len(decoded), "decoded range out of bounds")
    if start == end:
        if start < len(mapping):
            return mapping[start][0], mapping[start][0]
        return closing_quote, closing_quote
    return mapping[start][0], mapping[end - 1][1]


def decoded_offset_for_line_col(decoded: bytes, line: int, column: int) -> int | None:
    """Map adapter 1-based line and byte column to a decoded byte offset."""
    if not isinstance(line, int) or not isinstance(column, int) or line < 1 or column < 1:
        return None
    start = 0
    current = 1
    i = 0
    while current < line and i < len(decoded):
        if decoded[i] == 0x0A:
            current += 1
            i += 1
            start = i
        elif decoded[i] == 0x0D:
            current += 1
            i += 1
            if i < len(decoded) and decoded[i] == 0x0A:
                i += 1
            start = i
        else:
            i += 1
    if current != line:
        return None
    line_end = start
    while line_end < len(decoded) and decoded[line_end] not in (0x0A, 0x0D):
        line_end += 1
    offset = start + column - 1
    if offset >= line_end or offset >= len(decoded):
        return None
    return offset


def locate_recipe_literal(source: bytes) -> tuple[bytes, list[tuple[int, int]], int, int]:
    matches = list(re.finditer(rb"\bRecipe\s*\{\s*text\s*:\s*", source))
    check(len(matches) == 1, "expected exactly one Recipe { text: ... } record")
    quote = matches[0].end()
    while quote < len(source) and source[quote] in b" \t\r\n":
        quote += 1
    decoded, mapping, start, end = decode_blood_string(source, quote)
    check(re.match(rb"[ \t\r\n]*\}", source[end:]) is not None, "Recipe record does not close after text")
    return decoded, mapping, start, end


def parse_document_metadata(source: bytes, label: str) -> dict:
    check(source.startswith(b"const DOCUMENT: Document = Document {"), f"{label}: invalid Document envelope")
    head = source.split(b"body:", 1)[0]
    id_match = re.search(rb'\bid\s*:\s*"([^"]+)"', head)
    title_match = re.search(rb'\btitle\s*:\s*"([^"]+)"', head)
    needs_match = re.search(rb"\bneeds\s*:\s*\[([^\]]*)\]", head)
    check(id_match is not None and title_match is not None, f"{label}: missing Document id or title")
    page_id = id_match.group(1).decode("utf-8")
    title = title_match.group(1).decode("utf-8")
    needs = []
    if needs_match is not None:
        needs = [item.decode("utf-8") for item in re.findall(rb'"([^"]*)"', needs_match.group(1))]
    headings = []
    for match in re.finditer(rb"Heading\s*\{([^{}]*)\}", source):
        fields = match.group(1)
        level = re.search(rb"\blevel\s*:\s*(\d+)", fields)
        ident = re.search(rb'\bid\s*:\s*"([^"]*)"', fields)
        text = re.search(rb'\btext\s*:\s*"([^"]*)"', fields)
        check(level and ident and text, f"{label}: malformed Heading record")
        headings.append((int(level.group(1)), ident.group(1).decode(), text.group(1).decode()))
    h1 = [heading for heading in headings if heading[0] == 1]
    check(len(h1) == 1, f"{label}: expected one level-1 heading")
    check(h1[0][2] == title, f"{label}: first heading text differs from title")
    return {
        "id": page_id,
        "title": title,
        "needs": needs,
        "h1": {"id": h1[0][1], "text": h1[0][2]},
    }


def generated_slug(text: str) -> str:
    lowered = "".join(ch.lower() if ch.isascii() else ch for ch in text)
    slug = re.sub(r"[^a-z0-9]+", "-", lowered).strip("-")
    check(slug and len(slug.encode("utf-8")) <= 64, "generated heading ID is empty or too long")
    return slug


def plain_text(children: list) -> str:
    out = []
    for child in children:
        if child.get("kind") == "text":
            out.append(child["text"])
        else:
            raise VerificationError("fixture heading expects plain text children")
    return "".join(out)


def unescape_markdown(text: str) -> str:
    text = re.sub(r"\\([!-/:-@\[-`{-~])", r"\1", text)
    return html.unescape(text)


def inline_from_adapter(text: str, target_pages: dict) -> list:
    match = re.match(r"^\[\[([A-Za-z0-9/_.-]+)\]\](.*)$", text)
    if not match:
        return [{"kind": "text", "text": unescape_markdown(text)}] if text else []
    target = match.group(1)
    check(target in target_pages, f"generated recipe link target {target!r} has no declared page")
    result = [{
        "kind": "link",
        "destination": f"/{target}/",
        "title": None,
        "children": [{"kind": "text", "text": target_pages[target]["title"]}],
    }]
    rest = match.group(2)
    if rest:
        result.append({"kind": "text", "text": unescape_markdown(rest)})
    return result


def adapter_blocks(markdown: bytes, target_pages: dict) -> list:
    try:
        text = markdown.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise VerificationError("adapter Markdown is not UTF-8") from exc
    check("\0" not in text, "adapter Markdown contains NUL")
    check(text.endswith("\n"), "adapter Markdown lacks final LF")
    lines = text.splitlines()
    blocks = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line:
            i += 1
            continue
        heading = re.match(r"^(##|###) (.*)$", line)
        if heading:
            level = len(heading.group(1))
            content = unescape_markdown(heading.group(2))
            blocks.append({
                "kind": "heading",
                "level": level,
                "id": generated_slug(content),
                "children": [{"kind": "text", "text": content}],
            })
            i += 1
            continue
        if line.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                raw = lines[i][2:]
                items.append({"checked": None, "children": [{"kind": "paragraph", "children": inline_from_adapter(raw, target_pages)}]})
                i += 1
            blocks.append({"kind": "list", "ordered": False, "start": None, "tight": True, "items": items})
            continue
        ordered = re.match(r"^(\d+)\. (.*)$", line)
        if ordered:
            start = int(ordered.group(1))
            items = []
            while i < len(lines):
                match = re.match(r"^(\d+)\. (.*)$", lines[i])
                if not match:
                    break
                items.append({"checked": None, "children": [{"kind": "paragraph", "children": inline_from_adapter(match.group(2), target_pages)}]})
                i += 1
            blocks.append({"kind": "list", "ordered": True, "start": start, "tight": True, "items": items})
            continue
        raise VerificationError(f"unsupported adapter Markdown line: {line!r}")
    return blocks


def validate_node(node: object, label: str) -> None:
    check(isinstance(node, dict) and set(node) == RECIPE_FIELDS, f"{label}: invalid recipe node fields")
    check(node["kind"] == "recipe", f"{label}: kind must be recipe")
    for field in ("ingredients", "cookware", "timers", "blocks"):
        check(isinstance(node[field], list), f"{label}: {field} must be an array")
    for ingredient in node["ingredients"]:
        check(isinstance(ingredient, dict) and set(ingredient) == INGREDIENT_FIELDS, f"{label}: invalid ingredient fields")
        for field in ("name", "preparation", "recipe_ref"):
            check(isinstance(ingredient[field], str), f"{label}: ingredient {field} must be a string")
        check(isinstance(ingredient["quantity"], dict) and set(ingredient["quantity"]) == QUANTITY_FIELDS, f"{label}: invalid quantity")
        check(all(isinstance(ingredient["quantity"][key], str) for key in ("amount", "unit")), f"{label}: quantity fields must be strings")
    for field, expected_fields in (("cookware", COOKWARE_FIELDS), ("timers", TIMER_FIELDS)):
        for item in node[field]:
            check(isinstance(item, dict) and set(item) == expected_fields, f"{label}: invalid {field} item")
            check(isinstance(item["name"], str), f"{label}: {field} name must be a string")
            check(isinstance(item["quantity"], dict) and set(item["quantity"]) == QUANTITY_FIELDS, f"{label}: invalid quantity")
            check(all(isinstance(item["quantity"][key], str) for key in ("amount", "unit")), f"{label}: quantity fields must be strings")
    ids = set()
    for block in node["blocks"]:
        validate_block(block, label, ids)


def validate_block(block: object, label: str, ids: set[str]) -> None:
    check(isinstance(block, dict), f"{label}: block must be an object")
    kind = block.get("kind")
    if kind == "heading":
        check(set(block) == HEADING_FIELDS, f"{label}: invalid heading fields")
        check(isinstance(block["level"], int) and 1 <= block["level"] <= 6, f"{label}: invalid heading level")
        text = plain_text(block["children"])
        check(block["id"] == generated_slug(text), f"{label}: generated heading ID mismatch for {text!r}")
        check(block["id"] not in ids, f"{label}: duplicate generated heading ID {block['id']!r}")
        ids.add(block["id"])
    elif kind == "paragraph":
        check(set(block) == PARAGRAPH_FIELDS, f"{label}: invalid paragraph fields")
        validate_inlines(block["children"], label)
    elif kind == "list":
        check(set(block) == LIST_FIELDS, f"{label}: invalid list fields")
        check(isinstance(block["ordered"], bool) and isinstance(block["tight"], bool), f"{label}: invalid list flags")
        if block["ordered"]:
            check(isinstance(block["start"], int) and block["start"] >= 0, f"{label}: ordered list needs numeric start")
        else:
            check(block["start"] is None, f"{label}: unordered list start must be null")
        check(isinstance(block["items"], list) and block["items"], f"{label}: list needs items")
        for item in block["items"]:
            check(isinstance(item, dict) and set(item) == LIST_ITEM_FIELDS, f"{label}: invalid list item fields")
            check(item["checked"] is None, f"{label}: fixture list items are not task items")
            check(isinstance(item["children"], list), f"{label}: list item children must be an array")
            for child in item["children"]:
                validate_block(child, label, ids)
    else:
        raise VerificationError(f"{label}: unsupported fixture block kind {kind!r}")


def validate_inlines(children: object, label: str) -> None:
    check(isinstance(children, list), f"{label}: children must be an array")
    for child in children:
        check(isinstance(child, dict), f"{label}: inline must be an object")
        kind = child.get("kind")
        if kind == "text":
            check(set(child) == TEXT_FIELDS and isinstance(child["text"], str) and child["text"], f"{label}: invalid text node")
        elif kind == "link":
            check(set(child) == LINK_FIELDS, f"{label}: invalid link fields")
            check(isinstance(child["destination"], str) and child["destination"].startswith("/"), f"{label}: link destination must be a root-relative URL")
            check(child["title"] is None, f"{label}: fixture link titles are null")
            validate_inlines(child["children"], label)
        else:
            raise VerificationError(f"{label}: unsupported fixture inline kind {kind!r}")


def escape_text(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def escape_attr(value: str) -> str:
    return escape_text(value).replace('"', "&quot;")


def render_inlines(children: list) -> str:
    out = []
    for child in children:
        if child["kind"] == "text":
            out.append(escape_text(child["text"]))
        elif child["kind"] == "link":
            out.append(f'<a href="{escape_attr(child["destination"])}">{render_inlines(child["children"])}</a>')
        else:
            raise VerificationError(f"unsupported inline for fixture serializer: {child['kind']}")
    return "".join(out)


def render_block(block: dict) -> str:
    kind = block["kind"]
    if kind == "heading":
        level = block["level"]
        return f'<h{level} id="{escape_attr(block["id"])}">{render_inlines(block["children"])}</h{level}>\n'
    if kind == "paragraph":
        return f'<p>{render_inlines(block["children"])}</p>\n'
    if kind == "list":
        tag = "ol" if block["ordered"] else "ul"
        out = f"<{tag}>\n"
        for item in block["items"]:
            inner_blocks = item["children"]
            if len(inner_blocks) == 1 and inner_blocks[0]["kind"] == "paragraph":
                inner = render_inlines(inner_blocks[0]["children"])
            else:
                inner = "".join(render_block(child) for child in inner_blocks).rstrip("\n")
            out += f"<li>{inner}</li>\n"
        out += f"</{tag}>\n"
        return out
    raise VerificationError(f"unsupported block for fixture serializer: {kind}")


def render_page(title: str, h1: dict, recipe_blocks: list) -> bytes:
    body = f'<h1 id="{escape_attr(h1["id"])}">{escape_text(h1["text"])}</h1>\n'
    body += "".join(render_block(block) for block in recipe_blocks)
    page = (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{escape_text(title)}</title>\n"
        '<link rel="stylesheet" href="/_bloodmark/site-v1.css">\n'
        "</head>\n"
        "<body>\n"
        "<main>\n"
        f"{body}</main>\n"
        "</body>\n"
        "</html>\n"
    )
    return page.encode("utf-8")


def load_canonical(path: Path, label: str) -> object:
    data = path.read_bytes()
    try:
        value = load_json(data, str(path))
    except Exception as exc:
        raise VerificationError(f"{label}: invalid JSON: {exc}") from exc
    check(data == canonical_bytes(value), f"{label}: expected artifact is not canonical JSON")
    return value


def case_expected_paths(expected: dict) -> set[str]:
    recipe = expected["recipe"]
    paths = set()
    for key in ("adapter_markdown_path", "facet_path", "node_path", "html_path", "dependencies_path", "sources_path"):
        value = recipe.get(key)
        if value is not None:
            check(isinstance(value, str) and value.startswith("expected/"), f"{expected['name']}: invalid {key}")
            paths.add(value)
    return paths


def validate_diagnostic(
    diag: dict,
    expected: dict,
    decoded: bytes,
    mapping: list[tuple[int, int]],
    closing_quote: int,
    source: bytes,
    target_pages: dict,
) -> None:
    name = expected["name"]
    check(isinstance(diag, dict), f"{name}: diagnostic must be an object")
    origin = diag.get("origin")
    base = {"code", "path", "start", "end", "message", "span_text", "origin"}
    extra = {
        "frontmatter": {"decoded_start", "decoded_end"},
        "adapter-warning": {"decoded_start", "decoded_end", "adapter_line", "adapter_column"},
        "adapter-fatal": {"decoded_start", "decoded_end", "adapter_line", "adapter_column"},
        "recipe-ref-fallback": set(),
    }
    check(origin in extra, f"{name}: unknown diagnostic origin {origin!r}")
    check(set(diag) == base | extra[origin], f"{name}: invalid diagnostic fields for origin {origin}")
    check(re.fullmatch(r"[EW][A-Z]+", diag["code"]) is not None, f"{name}: invalid diagnostic code")
    check(diag["path"] == "source.bmark", f"{name}: fixture diagnostics must point to source.bmark")
    check(isinstance(diag["message"], str) and diag["message"], f"{name}: diagnostic message is empty")
    start, end = diag["start"], diag["end"]
    check(type(start) is int and type(end) is int and 0 <= start <= end <= len(source), f"{name}: diagnostic span out of bounds")
    check(isinstance(diag["span_text"], str) and source[start:end] == diag["span_text"].encode("utf-8"), f"{name}: span_text does not select source bytes")

    if origin == "frontmatter":
        check(diag["code"] == "ERECIPE", f"{name}: frontmatter diagnostic code")
        check(diag["message"] == "recipe frontmatter is forbidden", f"{name}: frontmatter message")
        check(expected.get("adapter_invoked") is False, f"{name}: frontmatter rejection must precede the adapter")
        check(diag["decoded_start"] == 0 and diag["decoded_end"] == 3, f"{name}: frontmatter decoded span")
        check(decoded.startswith(b"---"), f"{name}: fixture does not start with a frontmatter fence")
        fence_end = 3
        while fence_end < len(decoded) and decoded[fence_end] in (0x20, 0x09):
            fence_end += 1
        check(
            fence_end == len(decoded) or decoded[fence_end : fence_end + 1] in (b"\n", b"\r"),
            f"{name}: fixture fence is not an initial line",
        )
        expected_span = map_decoded_range(decoded, mapping, closing_quote, 0, 3)
        check((start, end) == expected_span, f"{name}: frontmatter mapped span mismatch")
        return

    if origin == "adapter-warning":
        check(diag["code"] == "WRECIPE", f"{name}: warning diagnostic code must be WRECIPE")
        prefix = ADAPTER_IDENTITY + ": "
        check(diag["message"].startswith(prefix), f"{name}: WRECIPE message must start with adapter identity")
        rest = diag["message"][len(prefix):]
        check(": " in rest, f"{name}: WRECIPE message lacks warning identity")
        identity, detail = rest.split(": ", 1)
        check(identity in ADAPTER_WARNING_DETAILS, f"{name}: unknown adapter warning identity {identity!r}")
        check(detail in ADAPTER_WARNING_DETAILS[identity], f"{name}: unexpected adapter warning detail")
        check(expected.get("adapter_invoked", True) is True, f"{name}: adapter warning requires adapter invocation")
        offset = decoded_offset_for_line_col(decoded, diag["adapter_line"], diag["adapter_column"])
        check(offset is not None, f"{name}: adapter warning position is not reliable")
        check(diag["decoded_start"] == offset and diag["decoded_end"] == offset + 1, f"{name}: decoded warning range mismatch")
        mapped = map_decoded_range(decoded, mapping, closing_quote, offset, offset + 1)
        check((start, end) == mapped, f"{name}: warning source span mismatch")
        return

    if origin == "adapter-fatal":
        check(diag["code"] == "ERECIPE", f"{name}: fatal diagnostic code must be ERECIPE")
        check(diag["message"] in ADAPTER_FATAL_MESSAGES, f"{name}: unpinned adapter fatal message")
        check(expected.get("adapter_invoked") is True, f"{name}: adapter fatal requires adapter invocation")
        offset = decoded_offset_for_line_col(decoded, diag["adapter_line"], diag["adapter_column"])
        check(offset is not None, f"{name}: adapter fatal position is not reliable")
        check(diag["decoded_start"] == offset and diag["decoded_end"] == offset + 1, f"{name}: decoded fatal range mismatch")
        mapped = map_decoded_range(decoded, mapping, closing_quote, offset, offset + 1)
        check((start, end) == mapped, f"{name}: fatal source span mismatch")
        return

    check(diag["code"] == "ELINK", f"{name}: recipe reference fallback code must be ELINK")
    match = RECIPE_REF_ELINK.match(diag["message"])
    check(match is not None, f"{name}: unpinned recipe reference diagnostic message")
    target, reason = match.groups()
    if reason == "not found in the page graph":
        check(target not in target_pages, f"{name}: target exists so missing-target ELINK is wrong")
        check(PAGE_ID.fullmatch(target) is not None, f"{name}: missing fixture target is not a valid ID")
    else:
        check(PAGE_ID.fullmatch(target) is None, f"{name}: invalid-page-id ELINK targets a valid ID")
    literal = expected["recipe"]["literal_span"]
    check((start, end) == (literal["start"], literal["end"]), f"{name}: recipe-ref fallback must select the enclosing recipe string")
    check(diag["span_text"] == literal["span_text"], f"{name}: recipe-ref fallback span text")


def validate_case(case_dir: Path, name: str) -> None:
    source_path = case_dir / "source.bmark"
    check(source_path.is_file(), f"{name}: missing source.bmark")
    source = source_path.read_bytes()
    try:
        source.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise VerificationError(f"{name}: source.bmark is not UTF-8") from exc
    expected_path = case_dir / "expected.json"
    check(expected_path.is_file(), f"{name}: missing expected.json")
    expected = json.loads(expected_path.read_text(encoding="utf-8"))
    check(isinstance(expected, dict), f"{name}: expected.json must be an object")
    check(expected.get("name") == name, f"{name}: expected name mismatch")
    kind = expected.get("kind")
    check(kind in {"accept", "reject"}, f"{name}: invalid kind")
    desired_exit = 0 if kind == "accept" else 1
    check(expected.get("exit_code") == desired_exit, f"{name}: exit_code mismatch")
    allowed_top = {"name", "kind", "exit_code", "page", "recipe", "diagnostics", "needs", "mapping_checks", "adapter_invoked"}
    required_top = {"name", "kind", "exit_code", "recipe", "diagnostics"}
    if kind == "accept":
        required_top |= {"page"}
    else:
        required_top |= {"adapter_invoked"}
    check(required_top <= set(expected) <= allowed_top, f"{name}: invalid top-level fields")

    decoded, mapping, literal_start, literal_end = locate_recipe_literal(source)
    recipe = expected["recipe"]
    check(isinstance(recipe, dict), f"{name}: recipe must be an object")
    accept_recipe_fields = {
        "text", "literal_span", "adapter_markdown_path", "facet_path",
        "node_path", "html_path", "recipe_ref_edges",
    }
    reject_recipe_fields = {"text", "literal_span"}
    if kind == "accept":
        check(set(recipe) <= accept_recipe_fields | {"dependencies_path", "sources_path"} and accept_recipe_fields <= set(recipe), f"{name}: invalid accepted recipe fields")
    else:
        check(set(recipe) <= reject_recipe_fields | {"adapter_markdown_path", "facet_path"} and reject_recipe_fields <= set(recipe), f"{name}: invalid rejected recipe fields")
    check(isinstance(recipe["text"], str) and recipe["text"].encode("utf-8") == decoded, f"{name}: decoded recipe text mismatch")
    literal = recipe["literal_span"]
    check(isinstance(literal, dict) and set(literal) == {"path", "start", "end", "span_text"}, f"{name}: invalid literal_span shape")
    check(literal["path"] == "source.bmark", f"{name}: literal path")
    check((literal["start"], literal["end"]) == (literal_start, literal_end), f"{name}: literal byte span mismatch")
    check(literal["span_text"] == source[literal_start:literal_end].decode("utf-8"), f"{name}: literal span_text mismatch")

    # Every other .bmark file is a target page in the same snapshot.
    target_pages = {}
    for path in sorted(case_dir.rglob("*.bmark")):
        if path == source_path:
            continue
        rel = path.relative_to(case_dir).as_posix()
        data = path.read_bytes()
        meta = parse_document_metadata(data, f"{name}/{rel}")
        check(meta["id"] not in target_pages, f"{name}: duplicate target page id")
        check(PAGE_ID.fullmatch(meta["id"]) is not None, f"{name}: invalid target page id")
        target_pages[meta["id"]] = {**meta, "path": rel}

    meta = parse_document_metadata(source, name)
    if "needs" in expected:
        check(expected["needs"] == meta["needs"], f"{name}: expected needs differ from source")
        check(expected["needs"] == sorted(set(expected["needs"]), key=lambda item: item.encode("utf-8")), f"{name}: needs duplicate or unsorted")

    referenced = case_expected_paths(expected)
    expected_dir = case_dir / "expected"
    if expected_dir.exists():
        actual_expected_files = {
            p.relative_to(case_dir).as_posix() for p in expected_dir.rglob("*") if p.is_file()
        }
        check(actual_expected_files == referenced, f"{name}: expected artifact inventory mismatch")

    # Diagnostics: codes, mapping, ordering.
    diagnostics = expected["diagnostics"]
    check(isinstance(diagnostics, list), f"{name}: diagnostics must be an array")
    if kind == "accept":
        check(all(d["code"].startswith("W") for d in diagnostics), f"{name}: accepted case has an error diagnostic")
    else:
        check(diagnostics and all(d["code"].startswith("E") for d in diagnostics), f"{name}: rejected case needs error diagnostics")
    previous = None
    for diag in diagnostics:
        validate_diagnostic(diag, expected, decoded, mapping, literal_end, source, target_pages)
        key = (
            diag["path"].encode("utf-8"), diag["start"], diag["code"].encode("utf-8"),
            diag["message"].encode("utf-8"), diag["end"],
        )
        check(previous is None or key >= previous, f"{name}: diagnostics are not sorted")
        previous = key

    for index, check_spec in enumerate(expected.get("mapping_checks", [])):
        check(set(check_spec) == {"decoded_start", "decoded_end", "start", "end", "span_text"}, f"{name}: mapping check {index} shape")
        start, end = check_spec["decoded_start"], check_spec["decoded_end"]
        mapped = map_decoded_range(decoded, mapping, literal_end, start, end)
        check(mapped == (check_spec["start"], check_spec["end"]), f"{name}: mapping check {index} span mismatch")
        a, b = check_spec["start"], check_spec["end"]
        check(source[a:b].decode("utf-8") == check_spec["span_text"], f"{name}: mapping check {index} span_text mismatch")

    if kind == "reject":
        check("page" not in expected, f"{name}: rejected case must not claim page output")
        if expected.get("adapter_invoked") is False:
            check("adapter_markdown_path" not in recipe and "facet_path" not in recipe, f"{name}: pre-adapter rejection cannot have adapter artifacts")
        elif any(diag.get("origin") == "recipe-ref-fallback" for diag in diagnostics):
            check(
                {"adapter_markdown_path", "facet_path"} <= set(recipe),
                f"{name}: post-adapter rejection must pin adapter artifacts",
            )
            adapter_md_path = case_dir / recipe["adapter_markdown_path"]
            facet_path = case_dir / recipe["facet_path"]
            check(adapter_md_path.is_file(), f"{name}: missing expected adapter Markdown")
            check(facet_path.is_file(), f"{name}: missing expected facet")
            facet = load_canonical(facet_path, f"{name}/facet")
            check(isinstance(facet, dict) and set(facet) == {"ingredients", "cookware", "timers"}, f"{name}: facet fields")
            refs = [item["recipe_ref"] for item in facet["ingredients"] if isinstance(item, dict) and item.get("recipe_ref")]
            messages = [diag["message"] for diag in diagnostics]
            check(len(refs) == 1 and any(f'"{refs[0]}"' in message for message in messages), f"{name}: recipe reference diagnostic does not name the facet reference")
        return

    # Accepted case expectations.
    page = expected["page"]
    check(isinstance(page, dict) and set(page) == {"id", "title", "output_path", "url"}, f"{name}: page fields")
    check(page["id"] == meta["id"] and page["title"] == meta["title"], f"{name}: page metadata differs from source")
    check(page["output_path"] == f'{meta["id"]}/index.html', f"{name}: page output path mismatch")
    check(page["url"] == f'/{meta["id"]}/', f"{name}: page URL mismatch")

    adapter_md_path = case_dir / recipe["adapter_markdown_path"]
    facet_path = case_dir / recipe["facet_path"]
    node_path = case_dir / recipe["node_path"]
    html_path = case_dir / recipe["html_path"]
    for path in (adapter_md_path, facet_path, node_path, html_path):
        check(path.is_file(), f"{name}: missing expected artifact {path.relative_to(case_dir)}")
    adapter_md = adapter_md_path.read_bytes()
    facet = load_canonical(facet_path, f"{name}/facet")
    node = load_canonical(node_path, f"{name}/recipe node")
    check(isinstance(facet, dict) and set(facet) == {"ingredients", "cookware", "timers"}, f"{name}: facet fields")
    validate_node(node, f"{name}: recipe node")
    for field in ("ingredients", "cookware", "timers"):
        check(facet[field] == node[field], f"{name}: facet differs from recipe node {field}")
    derived_blocks = adapter_blocks(adapter_md, target_pages)
    check(derived_blocks == node["blocks"], f"{name}: adapter Markdown and recipe node blocks disagree")

    h1 = meta["h1"]
    expected_html = render_page(meta["title"], h1, node["blocks"])
    check(html_path.read_bytes() == expected_html, f"{name}: page.html differs from pinned shell/block serialization")
    check(h1["id"] not in {block["id"] for block in node["blocks"] if block["kind"] == "heading"}, f"{name}: page heading ID collides with generated heading ID")

    # Recipe references: page IDs, edge occurrences, URLs, and needs.
    refs = [item["recipe_ref"] for item in facet["ingredients"] if item["recipe_ref"]]
    edges = recipe.get("recipe_ref_edges", [])
    check(isinstance(edges, list) and len(edges) == len(refs), f"{name}: recipe_ref edges must match occurrences")
    expected_destinations = []
    for ref in refs:
        check(PAGE_ID.fullmatch(ref) is not None, f"{name}: recipe reference is not a valid page id")
        check(ref in target_pages, f"{name}: accepted recipe reference target {ref!r} is missing")
        url = f"/{ref}/"
        expected_destinations.append(url)
        if "needs" in expected:
            check(f"page:{ref}" in expected["needs"], f"{name}: recipe reference need is missing")
    for edge in edges:
        check(set(edge) == {"from", "relation", "to", "at", "include_chain"}, f"{name}: invalid recipe_ref edge fields")
        check(edge["from"] == {"kind": "page", "id": meta["id"]}, f"{name}: recipe_ref edge owner")
        check(edge["relation"] == "recipe_ref", f"{name}: edge relation")
        check(edge["to"]["kind"] == "page" and edge["to"]["id"] in refs, f"{name}: recipe_ref edge target")
        check(edge["at"] == {"path": "source.bmark", "start": literal_start, "end": literal_end}, f"{name}: recipe_ref edge span must be the enclosing recipe string")
        check(edge["include_chain"] == [], f"{name}: fixture include_chain must be empty")

    dests = []
    def collect_links(children):
        for child in children:
            if child["kind"] == "link":
                dests.append(child["destination"])
            if child["kind"] == "link":
                collect_links(child["children"])
    for block in node["blocks"]:
        stack = [block]
        while stack:
            current = stack.pop()
            if current["kind"] == "paragraph":
                collect_links(current["children"])
            elif current["kind"] == "list":
                for item in current["items"]:
                    stack.extend(item["children"])
    check(dests == expected_destinations, f"{name}: resolved link destinations differ from recipe references")

    if "dependencies_path" in recipe:
        dependencies = load_canonical(case_dir / recipe["dependencies_path"], f"{name}/dependencies")
        sources = load_canonical(case_dir / recipe["sources_path"], f"{name}/sources")
        check(isinstance(sources, dict) and sources == {"format": "bloodmark-sources/1", "sources": []}, f"{name}: invalid empty source registry")
        check(isinstance(dependencies, dict) and set(dependencies) == {"format", "nodes", "edges"}, f"{name}: invalid dependency artifact")
        check(dependencies["format"] == "bloodmark-dependencies/1", f"{name}: dependency format")
        validate_graph(dependencies, sources)
        graph_ref_edges = [edge for edge in dependencies["edges"] if edge["relation"] == "recipe_ref"]
        check(graph_ref_edges == edges, f"{name}: expected recipe_ref edges differ from dependency artifact")
        expected_nodes = {("page", meta["id"])} | {("page", ref) for ref in refs}
        nodes = [(node_item["kind"], node_item["id"]) for node_item in dependencies["nodes"]]
        check(set(nodes) == expected_nodes, f"{name}: unexpected dependency nodes")
    else:
        check(not edges, f"{name}: recipe_ref edges need a dependency artifact")


def verify_tree(cases_dir: Path) -> int:
    check(cases_dir.is_dir(), "cases directory is missing")
    dirs = {p.name: p for p in cases_dir.iterdir() if p.is_dir()}
    check(set(dirs) == REQUIRED_CASES, f"case inventory mismatch: expected {sorted(REQUIRED_CASES)}, got {sorted(dirs)}")
    for name in sorted(dirs):
        validate_case(dirs[name], name)
    return len(dirs)


def main() -> int:
    try:
        count = verify_tree(HERE / "cases")
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"recipe fixture integrity failed: {exc}", file=sys.stderr)
        return 1
    print(f"{count} recipe fixture cases pass offline integrity, source-map, canonical-bytes, graph and HTML checks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
