#!/usr/bin/env python3
"""Materialize and capture the typed trees used by recovery scenarios."""
from __future__ import annotations

import os
from pathlib import Path
import socket
import stat


def empty_directory() -> dict:
    return {"type": "directory", "entries": []}


def _other_node(mode: int, status: os.stat_result) -> dict:
    if stat.S_ISFIFO(mode):
        kind = "fifo"
    elif stat.S_ISSOCK(mode):
        kind = "socket"
    elif stat.S_ISBLK(mode) or stat.S_ISCHR(mode):
        kind = "device"
    else:
        kind = "unknown"
    node = {"type": "other", "kind": kind}
    if kind == "device":
        node["device_major"] = os.major(status.st_rdev)
        node["device_minor"] = os.minor(status.st_rdev)
    return node


def _capture_node(path: Path, top: bool) -> dict:
    status = path.lstat()
    mode = status.st_mode
    if stat.S_ISLNK(mode):
        return {"type": "symlink", "target_hex": os.readlink(os.fsencode(path)).hex()}
    if stat.S_ISREG(mode):
        return {"type": "file", "bytes_hex": path.read_bytes().hex()}
    if stat.S_ISDIR(mode):
        node = {"type": "directory"}
        if top:
            node["entries"] = _capture_entries(path)
        return node
    return _other_node(mode, status)


def _capture_entries(root: Path) -> list[dict]:
    entries = []

    def visit(directory: Path, prefix: str = "") -> None:
        for entry in directory.iterdir():
            relative = prefix + entry.name
            node = _capture_node(entry, top=False)
            node["path"] = relative
            entries.append(node)
            if stat.S_ISDIR(entry.lstat().st_mode):
                visit(entry, relative + "/")

    visit(root)
    entries.sort(key=lambda node: node["path"].encode("utf-8"))
    return entries


def capture(path: Path) -> dict | None:
    """Capture one path without following symlinks or opening non-regular entries."""
    try:
        path.lstat()
    except FileNotFoundError:
        return None
    return _capture_node(path, top=True)


def _target(root: Path, relative: str) -> Path:
    if not relative or relative.startswith("/") or "\\" in relative or "\x00" in relative:
        raise ValueError(f"unsafe recovery fixture path: {relative!r}")
    parts = relative.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ValueError(f"unsafe recovery fixture path: {relative!r}")
    return root.joinpath(*parts)


def _materialize(node: dict, path: Path, top: bool) -> None:
    kind = node["type"]
    if kind == "directory":
        path.mkdir(parents=True, exist_ok=False)
        if not top:
            if "entries" in node:
                raise ValueError("nested directory entries must be flat")
            return
        for entry in node["entries"]:
            _materialize(entry, _target(path, entry["path"]), top=False)
        return
    if kind == "file":
        with path.open("xb") as stream:
            stream.write(bytes.fromhex(node["bytes_hex"]))
        return
    if kind == "symlink":
        os.symlink(bytes.fromhex(node["target_hex"]), os.fsencode(path))
        return
    if kind == "other":
        other = node["kind"]
        if other == "fifo":
            os.mkfifo(path)
            return
        if other == "socket" and hasattr(socket, "AF_UNIX"):
            sock = socket.socket(socket.AF_UNIX)
            try:
                sock.bind(str(path))
            finally:
                sock.close()
            return
        raise ValueError(f"cannot materialize recovery entry kind: {other}")
    raise ValueError(f"unknown recovery node type: {kind}")


def materialize(node: dict | None, path: Path) -> None:
    """Create a fixture node at a fresh path, without deleting existing content."""
    if node is None:
        if path.exists() or path.is_symlink():
            raise ValueError(f"refusing to replace existing path: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    _materialize(node, path, top=True)
