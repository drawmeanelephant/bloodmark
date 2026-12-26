#!/usr/bin/env python3
"""Run pinned Markdown examples against a command that reads stdin and writes HTML to stdout."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Sequence

ROOT = Path(__file__).resolve().parents[2]
CM_CORPUS = ROOT / "upstream/commonmark/0.31.2/spec.json"
GFM_FILES = (
    ROOT / "upstream/gfm/0.29-gfm/4.10-tables.json",
    ROOT / "upstream/gfm/0.29-gfm/5.3-task-list-items.json",
    ROOT / "upstream/gfm/0.29-gfm/6.5-strikethrough.json",
    ROOT / "upstream/gfm/0.29-gfm/6.9-autolinks.json",
)


def load_examples(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as source:
        examples = json.load(source)
    if not isinstance(examples, list):
        raise ValueError(f"{path}: expected a JSON array")
    return examples


def command_for(template: Sequence[str], example: dict) -> list[str]:
    """Expand {extensions} as zero or more argv items in a command template."""
    result: list[str] = []
    for arg in template:
        if arg == "{extensions}":
            # "disabled" is a corpus annotation, not an extension name. The
            # example still runs, with whatever behavior the command provides.
            names = [name for name in example.get("extensions", []) if name != "disabled"]
            if result and result[-1] == "--extension":
                result.pop()
                for name in names:
                    result.extend(("--extension", name))
            else:
                result.extend(names)
        else:
            result.append(arg)
    return result


def run_examples(examples: Sequence[dict], command: Sequence[str], label: str) -> tuple[int, int]:
    passed = 0
    failed = 0
    for item in examples:
        argv = command_for(command, item)
        try:
            result = subprocess.run(
                argv,
                input=item["markdown"].encode("utf-8"),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False, timeout=30,
            )
        except subprocess.TimeoutExpired:
            print(f"{label} example {item['example']}: timed out", file=sys.stderr)
            failed += 1
            continue
        except OSError as exc:
            print(f"{label} example {item['example']}: could not start command: {exc}", file=sys.stderr)
            failed += 1
            continue
        expected = item["html"].encode("utf-8")
        if result.returncode != 0:
            detail = result.stderr.decode("utf-8", errors="replace").strip()
            print(f"{label} example {item['example']}: exit status {result.returncode}" + (f": {detail}" if detail else ""), file=sys.stderr)
            failed += 1
        elif result.stdout != expected:
            print(f"{label} example {item['example']}: stdout differs from expected HTML ({len(result.stdout)} bytes; expected {len(expected)})", file=sys.stderr)
            failed += 1
        else:
            passed += 1
    return passed, failed


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commonmark-command", nargs=argparse.REMAINDER,
                        required=True, help="COMMAND [ARGS...] [--gfm-command COMMAND [ARGS...]]")
    commands = parser.parse_args(argv).commonmark_command
    split = commands.index("--gfm-command") if "--gfm-command" in commands else len(commands)
    commonmark_command = commands[:split]
    gfm_command = commands[split + 1:] if split < len(commands) else commonmark_command
    if not commonmark_command or not gfm_command:
        parser.error("each profile requires a nonempty command")

    # Corpus verification must complete before any implementation command is run.
    from verify import main as verify_corpus

    if verify_corpus() != 0:
        return 1
    try:
        commonmark = load_examples(CM_CORPUS)
        gfm = [item for path in GFM_FILES for item in load_examples(path)]
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        print(f"could not load verified corpus: {exc}", file=sys.stderr)
        return 1

    if (len(commonmark), len(gfm)) != (652, 23):
        print("Incomplete Markdown corpus", file=sys.stderr)
        return 1
    commonmark_result = run_examples(commonmark, commonmark_command, "CommonMark")
    gfm_result = run_examples(gfm, gfm_command, "GFM")
    cm_passed, cm_failed = commonmark_result
    gfm_passed, gfm_failed = gfm_result
    print(f"CommonMark: {cm_passed}/652 passed, {cm_failed} failed")
    print(f"GFM: {gfm_passed}/23 passed, {gfm_failed} failed (disabled examples included)")
    return 1 if cm_failed or gfm_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
