#!/usr/bin/env python3
"""Run the canonical hand-authored fixture checkers."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIXTURES = ("repeated-includes", "escapes", "edges", "citations")


def load_checker(name: str):
    path = ROOT / name / "check.py"
    spec = importlib.util.spec_from_file_location(f"ir_fixture_{name.replace('-', '_')}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    for name in FIXTURES:
        checker = load_checker(name)
        checker.check_case()
        print(f"PASS {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
