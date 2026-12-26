#!/usr/bin/env python3
"""Run parser-contract fixtures against a parser subprocess."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent


def load_json(data: bytes, label: str) -> Any:
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f"{label}: duplicate JSON key {key!r}")
            result[key] = value
        return result

    def bad_constant(value):
        raise ValueError(f"{label}: invalid JSON constant {value}")

    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=pairs,
                          parse_constant=bad_constant)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{label}: malformed JSON: {exc}") from exc


def source_bytes(fixture: dict) -> bytes:
    forms = [key for key in ("source", "source_hex", "source_parts") if key in fixture]
    if len(forms) != 1:
        raise ValueError("fixture must have exactly one source form")
    if forms[0] == "source":
        if type(fixture["source"]) is not str:
            raise ValueError("source must be a string")
        return fixture["source"].encode("utf-8")
    if forms[0] == "source_hex":
        try:
            return bytes.fromhex(fixture["source_hex"])
        except (TypeError, ValueError) as exc:
            raise ValueError("source_hex is invalid") from exc
    result = bytearray()
    for part in fixture["source_parts"]:
        if type(part) is str:
            result.extend(part.encode("utf-8"))
        elif (type(part) is dict and set(part) == {"text", "count"} and
              type(part["text"]) is str and type(part["count"]) is int and part["count"] >= 0):
            result.extend(part["text"].encode("utf-8") * part["count"])
        else:
            raise ValueError("invalid source_parts entry")
    return bytes(result)


def expand_expectation(value: Any) -> Any:
    if type(value) is list:
        return [expand_expectation(item) for item in value]
    if type(value) is not dict:
        return value
    if set(value) == {"repeat"}:
        spec = value["repeat"]
        return spec["text"] * spec["count"]
    if set(value) == {"linear_map"}:
        spec = value["linear_map"]
        return [[spec["start"] + i * spec["stride"],
                 spec["start"] + i * spec["stride"] + spec["width"]]
                for i in range(spec["count"])]
    return {key: expand_expectation(item) for key, item in value.items()}


def exact_equal(left: Any, right: Any) -> bool:
    """JSON equality that distinguishes booleans, integers and floats."""
    if type(left) is not type(right):
        return False
    if type(left) is dict:
        return left.keys() == right.keys() and all(exact_equal(left[k], right[k]) for k in left)
    if type(left) is list:
        return len(left) == len(right) and all(exact_equal(a, b) for a, b in zip(left, right))
    return left == right


def mutation_self_test(cases: list[tuple[str, Any]]) -> None:
    """Exercise exact comparison on every fixture's expanded expectation."""
    for name, expected in cases:
        if not exact_equal(expected, expected):
            raise AssertionError(f"{name}: comparator rejected an identical value")
        mutated = json.loads(json.dumps(expected, ensure_ascii=False))
        if type(mutated) is dict:
            mutated["__unexpected_contract_key__"] = None
        elif type(mutated) is list:
            mutated.append(None)
        elif type(mutated) is bool:
            mutated = not mutated
        elif type(mutated) is int:
            mutated += 1
        elif type(mutated) is str:
            mutated += "!"
        else:
            mutated = None
        if exact_equal(expected, mutated):
            raise AssertionError(f"{name}: comparator accepted a mutated projection")

    # Python's ordinary equality treats True == 1; the protocol comparator must not.
    if exact_equal(True, 1) or exact_equal(1, 1.0):
        raise AssertionError("comparator does not preserve JSON scalar types")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true",
                        help="run comparator mutation checks across all fixtures")
    parser.add_argument("command", nargs=argparse.REMAINDER,
                        help="parser command; source bytes are sent on stdin")
    args = parser.parse_args()
    if args.command[:1] == ["--"]:
        args.command = args.command[1:]
    if args.self_test and args.command:
        parser.error("choose either --self-test or a parser command")

    try:
        manifest = load_json((ROOT / "manifest.json").read_bytes(), "manifest")
        paths = sorted((ROOT / "cases").glob("*.json"), key=lambda p: p.name.encode())
        if [path.name for path in paths] != list(manifest["files"]):
            raise ValueError("fixture inventory differs from manifest")
        cases = []
        for path in paths:
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != manifest["files"][path.name]:
                raise ValueError(f"{path.name}: hash mismatch")
            fixture = load_json(raw, path.name)
            source = source_bytes(fixture)
            cases.append((path.name, source, expand_expectation(fixture["expect"])))

        mutation_self_test([(name, expected) for name, _, expected in cases])
        if args.self_test:
            print(f"comparator mutation self-tests passed for {len(cases)} fixtures")
            return 0
        if not args.command:
            parser.error("provide parser command, or use --self-test")

        failures = 0
        for name, source, expected in cases:
            try:
                result = subprocess.run(args.command, input=source, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, check=False, timeout=60)
            except subprocess.TimeoutExpired:
                failures += 1
                print(f"FAIL {name}: parser timed out", file=sys.stderr)
                continue
            except OSError as exc:
                raise ValueError(f"{name}: could not start parser: {exc}") from exc
            if result.returncode != 0:
                failures += 1
                detail = result.stderr.decode("utf-8", "replace").strip()
                print(f"FAIL {name}: parser exited {result.returncode}" +
                      (f": {detail}" if detail else ""), file=sys.stderr)
                continue
            try:
                actual = load_json(result.stdout, f"{name} stdout")
            except ValueError as exc:
                failures += 1
                print(f"FAIL {name}: {exc}", file=sys.stderr)
                continue
            if not exact_equal(actual, expected):
                failures += 1
                print(f"FAIL {name}: projection differs ({len(result.stdout)} output bytes)", file=sys.stderr)
            else:
                print(f"PASS {name}")
        if failures:
            print(f"{failures}/{len(cases)} fixtures failed", file=sys.stderr)
            return 1
        print(f"all {len(cases)} fixtures passed")
        return 0
    except (ValueError, TypeError, KeyError, OSError) as exc:
        print(f"conformance runner failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
