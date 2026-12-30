#!/usr/bin/env python3
"""Helpers shared by the hub management scripts."""

from __future__ import annotations

import ntpath
import os
import stat
import sys
from pathlib import Path


TOOL_ROOTS = (Path(".cursor") / "skills", Path(".github") / "skills")
MIN_PYTHON = (3, 9)


def require_python() -> bool:
    if sys.version_info >= MIN_PYTHON:
        return True
    print(
        f"This script requires Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer; "
        f"current: {sys.version.split()[0]}",
        file=sys.stderr,
    )
    return False


def require_windows(feature: str) -> bool:
    if os.name == "nt":
        return True
    print(f"{feature} is supported only on Windows.", file=sys.stderr)
    return False


def is_junction(path: Path) -> bool:
    try:
        return os.lstat(path).st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT
    except OSError:
        return False


def normalize_target(path: str) -> str:
    normalized = path.replace("/", "\\")
    for prefix in ("Global\\", "\\??\\", "\\\\?\\"):
        if normalized.startswith(prefix):
            normalized = normalized[len(prefix) :]
            break
    return ntpath.normcase(ntpath.normpath(normalized)).rstrip("\\")
