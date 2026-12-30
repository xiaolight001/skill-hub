#!/usr/bin/env python3
"""Create or repair local tool-directory junctions to agent/skills."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

from shared import (
    TOOL_ROOTS,
    is_junction,
    normalize_target,
    require_python,
    require_windows,
)


def create_junction(link: Path, target: Path) -> None:
    command = subprocess.list2cmdline(
        ["mklink", "/J", str(link), str(target)]
    )
    result = subprocess.run(
        command,
        shell=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()
        raise RuntimeError(
            f"Failed to create junction '{link}' -> '{target}' "
            f"(exit {result.returncode})"
            + (f": {detail}" if detail else ".")
        )


def remove_junction(link: Path) -> None:
    try:
        os.rmdir(link)
    except OSError as error:
        raise RuntimeError(f"Failed to remove stale junction '{link}': {error}") from error


def bootstrap(project_root: Path) -> int:
    if not require_python():
        return 2
    if not require_windows("Junction bootstrap"):
        return 2

    project_root = project_root.resolve()
    if not project_root.is_dir():
        print(f"Project directory does not exist: {project_root}", file=sys.stderr)
        return 2

    target_path = project_root / "agent" / "skills"
    if not target_path.is_dir():
        print(
            "Skills directory does not exist; refusing to create junction: "
            f"{target_path}",
            file=sys.stderr,
        )
        return 2
    target = target_path.resolve()

    try:
        for relative_link in TOOL_ROOTS:
            link = project_root / relative_link
            link.parent.mkdir(parents=True, exist_ok=True)

            if os.path.lexists(link):
                if not is_junction(link):
                    raise RuntimeError(
                        "Existing path is not a junction; move it manually, "
                        f"then rerun: {link}"
                    )
                try:
                    existing_target = os.readlink(link)
                except OSError as error:
                    raise RuntimeError(
                        f"Existing junction target cannot be read for '{link}': {error}"
                    ) from error

                if normalize_target(existing_target) == normalize_target(str(target)):
                    print(f"already linked: {relative_link.as_posix()}")
                    continue
                remove_junction(link)

            create_junction(link, target)
            print(f"linked {relative_link.as_posix()} -> {target}")
    except (OSError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        return 1

    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project",
        default=".",
        help="host project root (default: current directory)",
    )
    args = parser.parse_args()
    return bootstrap(Path(args.project))


if __name__ == "__main__":
    raise SystemExit(main())
