#!/usr/bin/env python3
"""Transport wrapper for the native Blood Mark structured page inspector."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import stat
import subprocess
import sys


ARTIFACTS = ("body.json", "provenance.json", "dependencies.json", "sources.json")


class LegacySource(ValueError):
    pass


def discover(content: Path) -> list[str]:
    """Return the single page followed by byte-sorted include paths."""
    paths: list[str] = []
    includes: list[str] = []

    def visit(directory: Path) -> None:
        try:
            entries = sorted(directory.iterdir(), key=lambda p: os.fsencode(p.name))
        except OSError as exc:
            raise ValueError(f"cannot inspect content tree: {exc}") from exc
        for entry in entries:
            try:
                mode = entry.lstat().st_mode
            except OSError as exc:
                raise ValueError(f"cannot inspect content entry {entry}: {exc}") from exc
            if stat.S_ISLNK(mode):
                raise ValueError(f"symlink in content tree: {entry}")
            if stat.S_ISDIR(mode):
                visit(entry)
            elif stat.S_ISREG(mode) and entry.suffix == ".bmark":
                relative = entry.relative_to(content).as_posix()
                if relative.startswith("includes/"):
                    includes.append(relative)
                else:
                    paths.append(relative)
            elif entry.name.endswith((".md", ".mdx", ".textile", ".cook")):
                raise LegacySource(entry.relative_to(content).as_posix())
            elif not stat.S_ISREG(mode):
                raise ValueError(f"non-regular entry in content tree: {entry}")

    if not content.is_dir():
        raise ValueError(f"content root is not a directory: {content}")
    visit(content)
    if len(paths) != 1:
        raise ValueError(f"expected exactly one page, found {len(paths)}")
    includes.sort(key=os.fsencode)
    return [paths[0], *includes]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--content-root", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--publication-dir", required=True, type=Path)
    args = parser.parse_args()

    try:
        if args.content_root.is_symlink() or args.output_dir.is_symlink():
            raise ValueError("content and output directories cannot be symlinks")
        content = args.content_root.resolve(strict=True)
        output = args.output_dir.resolve()
        for tree in (content, args.publication_dir.resolve()):
            if output.is_relative_to(tree) or tree.is_relative_to(output):
                raise ValueError("artifact directory overlaps content or publication")
        if output.exists() and any(output.iterdir()):
            raise ValueError("artifact directory must be empty")
        binary = args.binary.resolve(strict=True)
        inputs = discover(content)
    except LegacySource as exc:
        print(json.dumps([dict(code="EPATH", path=str(exc), start=0, end=0,
                               message="legacy source in Blood Mark content")],
                         ensure_ascii=False, separators=(",", ":")), file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        sys.stderr.write(f"structured adapter: {exc}\n")
        return 2

    try:
        proc = subprocess.run(
            [str(binary), *inputs], cwd=content,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
        )
    except OSError as exc:
        sys.stderr.write(f"structured adapter: could not run binary: {exc}\n")
        return 2

    if (proc.returncode and proc.stdout) or (not proc.returncode and proc.stderr):
        sys.stderr.write("structured adapter: unexpected data on native output stream\n")
        return 2
    if proc.returncode == 1:
        sys.stderr.buffer.write(proc.stderr)
        return 1
    if proc.returncode != 0:
        sys.stderr.buffer.write(proc.stderr)
        return proc.returncode if 0 < proc.returncode < 126 else 2

    records = proc.stdout.splitlines(keepends=True)
    if len(records) != 5 or any(not line.endswith(b"\n") for line in records):
        sys.stderr.write("structured adapter: binary must return exactly five LF-terminated lines\n")
        return 2
    try:
        html = json.loads(records[4].decode("utf-8"))
        if not isinstance(html, str):
            raise ValueError("HTML record is not a JSON string")
        html_bytes = html.encode("utf-8")
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        sys.stderr.write(f"structured adapter: invalid HTML record: {exc}\n")
        return 2

    try:
        output.mkdir(parents=True, exist_ok=True)
        for name, record in zip((*ARTIFACTS, "html.html"), [*records[:4], html_bytes]):
            with (output / name).open("xb") as artifact:
                artifact.write(record)
    except OSError as exc:
        sys.stderr.write(f"structured adapter: could not write artifacts: {exc}\n")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
