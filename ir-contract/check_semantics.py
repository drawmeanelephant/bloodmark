#!/usr/bin/env python3
"""Check semantic constraints on canonical body/provenance artifact pairs."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


class SemanticError(ValueError):
    pass


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise SemanticError(f"duplicate JSON object key: {key!r}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise SemanticError(f"invalid JSON constant: {value}")


def load_json(data: bytes, label: str) -> Any:
    try:
        text = data.decode("utf-8")
        value = json.loads(text, object_pairs_hook=_unique_object,
                           parse_constant=_reject_constant)
    except (UnicodeDecodeError, json.JSONDecodeError, SemanticError) as exc:
        raise SemanticError(f"{label}: invalid JSON: {exc}") from exc
    _check_unicode(value, label)
    return value


def _check_unicode(value: Any, where: str) -> None:
    if isinstance(value, str):
        if "\0" in value or any(0xD800 <= ord(ch) <= 0xDFFF for ch in value):
            raise SemanticError(f"{where}: strings must contain Unicode scalars without NUL")
    elif isinstance(value, list):
        for item in value:
            _check_unicode(item, where)
    elif isinstance(value, dict):
        for key, item in value.items():
            _check_unicode(key, where)
            _check_unicode(item, where)


def canonical_bytes(value: Any) -> bytes:
    """Serialize the contract's JSON value representation, including final LF."""
    def string(text: str) -> str:
        out = ['"']
        for ch in text:
            cp = ord(ch)
            if ch == '"':
                out.append('\\"')
            elif ch == "\\":
                out.append("\\\\")
            elif cp <= 0x1F:
                out.append(f"\\u{cp:04x}")
            else:
                out.append(ch)
        out.append('"')
        return "".join(out)

    def encode(item: Any) -> str:
        if item is None:
            return "null"
        if item is True:
            return "true"
        if item is False:
            return "false"
        if isinstance(item, int):
            return str(item)
        if isinstance(item, float):
            raise SemanticError("floats are forbidden by the contract")
        if isinstance(item, str):
            return string(item)
        if isinstance(item, list):
            return "[" + ",".join(encode(v) for v in item) + "]"
        if isinstance(item, dict):
            keys = sorted(item, key=lambda key: key.encode("utf-8"))
            return "{" + ",".join(string(k) + ":" + encode(item[k]) for k in keys) + "}"
        raise SemanticError(f"unsupported JSON value: {type(item).__name__}")

    return (encode(value) + "\n").encode("utf-8")


def _escape_pointer_token(token: str) -> str:
    return token.replace("~", "~0").replace("/", "~1")


def _walk(value: Any, pointer: str = ""):
    """Yield each JSON value (objects and arrays included), at its RFC 6901 pointer."""
    yield pointer, value
    if isinstance(value, dict):
        for key, child in value.items():
            yield from _walk(child, pointer + "/" + _escape_pointer_token(key))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _walk(child, pointer + "/" + str(index))


def _resolve_pointer(root: Any, pointer: str) -> Any:
    if pointer == "":
        return root
    if not pointer.startswith("/"):
        raise SemanticError(f"invalid JSON Pointer {pointer!r}")
    current = root
    for raw in pointer[1:].split("/"):
        i = 0
        token = ""
        while i < len(raw):
            if raw[i] == "~":
                if i + 1 >= len(raw) or raw[i + 1] not in "01":
                    raise SemanticError(f"invalid escape in JSON Pointer {pointer!r}")
                token += "~" if raw[i + 1] == "0" else "/"
                i += 2
            else:
                token += raw[i]
                i += 1
        if isinstance(current, dict):
            if token not in current:
                raise SemanticError(f"unresolved provenance pointer {pointer!r}")
            current = current[token]
        elif isinstance(current, list):
            if not token.isascii() or not token.isdigit() or (len(token) > 1 and token[0] == "0"):
                raise SemanticError(f"invalid array index in JSON Pointer {pointer!r}")
            index = int(token)
            if index >= len(current):
                raise SemanticError(f"unresolved provenance pointer {pointer!r}")
            current = current[index]
        else:
            raise SemanticError(f"provenance pointer traverses a scalar: {pointer!r}")
    return current


def _uint(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 0xFFFFFFFF


def _check_span(span: Any, where: str) -> None:
    if not isinstance(span, dict) or set(span) != {"path", "start", "end"}:
        raise SemanticError(f"{where}: span must have exactly path, start, end")
    if not isinstance(span["path"], str) or not span["path"] or "\0" in span["path"]:
        raise SemanticError(f"{where}: span path must be a nonempty string without NUL")
    if not _uint(span["start"]) or not _uint(span["end"]) or span["start"] > span["end"]:
        raise SemanticError(f"{where}: span offsets must be ordered uint32 values")


def validate_pair(body: Any, provenance: Any) -> None:
    if not isinstance(body, dict) or body.get("format") != "bloodmark-body/1":
        raise SemanticError("body must be a bloodmark-body/1 object")
    if not isinstance(provenance, dict) or provenance.get("format") != "bloodmark-provenance/1":
        raise SemanticError("provenance must be a bloodmark-provenance/1 object")
    if body.get("page") != provenance.get("page"):
        raise SemanticError("body and provenance page IDs differ")
    entries = provenance.get("entries")
    if not isinstance(entries, list):
        raise SemanticError("provenance entries must be an array")

    expected = {pointer for pointer, value in _walk(body) if not isinstance(value, list)}
    seen: set[str] = set()
    previous: bytes | None = None
    for index, entry in enumerate(entries):
        where = f"provenance.entries[{index}]"
        if not isinstance(entry, dict) or set(entry) != {"pointer", "origins"}:
            raise SemanticError(f"{where}: entry must have exactly pointer and origins")
        pointer = entry["pointer"]
        if not isinstance(pointer, str):
            raise SemanticError(f"{where}: pointer must be a string")
        encoded = pointer.encode("utf-8")
        if previous is not None and encoded <= previous:
            raise SemanticError("provenance entries are not strictly sorted by pointer UTF-8 bytes")
        previous = encoded
        if pointer in seen:
            raise SemanticError(f"duplicate provenance pointer {pointer!r}")
        seen.add(pointer)
        if isinstance(_resolve_pointer(body, pointer), list):
            raise SemanticError(f"unexpected array pointer {pointer!r}")
        origins = entry["origins"]
        if not isinstance(origins, list) or not origins:
            raise SemanticError(f"{where}: origins must be nonempty")
        for origin_index, origin in enumerate(origins):
            origin_where = f"{where}.origins[{origin_index}]"
            if not isinstance(origin, dict) or set(origin) != {"span", "include_chain"}:
                raise SemanticError(f"{origin_where}: origin must have exactly span and include_chain")
            _check_span(origin["span"], origin_where + ".span")
            chain = origin["include_chain"]
            if not isinstance(chain, list):
                raise SemanticError(f"{origin_where}: include_chain must be an array")
            for chain_index, span in enumerate(chain):
                _check_span(span, f"{origin_where}.include_chain[{chain_index}]")
    missing = expected - seen
    if missing:
        first = min(missing, key=lambda pointer: pointer.encode("utf-8"))
        raise SemanticError(f"missing provenance coverage for {first!r} ({len(missing)} pointer(s) missing)")


def verify_bytes(body_data: bytes, provenance_data: bytes) -> None:
    body = load_json(body_data, "body")
    provenance = load_json(provenance_data, "provenance")
    if canonical_bytes(body) != body_data:
        raise SemanticError("body is not in canonical serialization")
    if canonical_bytes(provenance) != provenance_data:
        raise SemanticError("provenance is not in canonical serialization")
    validate_pair(body, provenance)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("body", type=Path)
    parser.add_argument("provenance", type=Path)
    args = parser.parse_args(argv)
    try:
        verify_bytes(args.body.read_bytes(), args.provenance.read_bytes())
    except (OSError, SemanticError) as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1
    print("PASS body/provenance semantic pair")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
