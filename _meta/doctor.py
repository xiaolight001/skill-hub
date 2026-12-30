#!/usr/bin/env python3
"""Check submodule, junction, ignore, and hub-pointer state in a host project."""

from __future__ import annotations

import os
import re
import shutil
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


POINTER_RE = re.compile(
    r"(?i)vendor[\\/]+skills-hub[\\/]+(?P<name>[a-z0-9-]+)[\\/]+SKILL\.md"
)


def run_git(arguments: list[str], root: Path) -> subprocess.CompletedProcess[str] | None:
    git = shutil.which("git")
    if not git:
        return None
    return subprocess.run(
        [git, "-C", str(root), *arguments],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def doctor(root: Path) -> int:
    root = root.resolve()
    issues: list[str] = []
    skills = root / "agent" / "skills"
    hub = root / "vendor" / "skills-hub"

    if not skills.is_dir():
        issues.append(f"Project skills directory is missing: {skills}")
    if not hub.is_dir():
        issues.append(f"Hub submodule is missing or uninitialized: {hub}")

    if skills.is_dir():
        expected_target = str(skills.resolve())
        for relative in TOOL_ROOTS:
            relative_link = relative.as_posix()
            link = root / relative
            if not os.path.lexists(link):
                issues.append(f"{relative_link} is missing or cannot be inspected.")
            elif not is_junction(link):
                issues.append(f"{relative_link} is not a junction.")
            else:
                try:
                    actual_target = os.readlink(link)
                except OSError as error:
                    issues.append(
                        f"{relative_link} has no readable junction target: {error}"
                    )
                else:
                    if normalize_target(actual_target) != normalize_target(expected_target):
                        issues.append(
                            f"{relative_link} points to '{actual_target}', "
                            f"expected '{expected_target}'."
                        )

            ignored = run_git(["check-ignore", "-q", "--", relative_link], root)
            if ignored is None:
                issues.append("Git executable was not found; cannot check ignore rules.")
            elif ignored.returncode != 0:
                detail = ignored.stderr.strip()
                issues.append(
                    f"{relative_link} is not ignored by the host repository's .gitignore."
                    + (f" Git: {detail}" if detail else "")
                )

    if hub.is_dir():
        result = run_git(["rev-parse", "--is-inside-work-tree"], hub)
        if result is None:
            issues.append("Git executable was not found; cannot verify the hub worktree.")
        elif result.returncode != 0:
            detail = result.stderr.strip()
            issues.append(
                f"Hub directory is not an initialized Git worktree: {hub}"
                + (f" Git: {detail}" if detail else "")
            )

    if skills.is_dir():
        try:
            skill_directories = sorted(
                (item for item in skills.iterdir() if item.is_dir()),
                key=lambda item: item.name.casefold(),
            )
        except OSError as error:
            issues.append(f"Unable to scan project skills directory '{skills}': {error}")
            skill_directories = []

        for skill_directory in skill_directories:
            skill_file = skill_directory / "SKILL.md"
            if not skill_file.is_file():
                continue
            try:
                content = skill_file.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeError) as error:
                issues.append(f"{skill_file} : unable to read UTF-8 text: {error}")
                continue
            pointer = POINTER_RE.search(content)
            if pointer:
                target = hub / pointer.group("name") / "SKILL.md"
                if not target.is_file():
                    issues.append(f"{skill_file} points to a missing hub skill: {target}")

    if issues:
        for issue in issues:
            print(issue, file=sys.stderr)
        return 1

    print("Doctor passed: submodule, junctions, ignore rules, and hub pointers are valid.")
    return 0


def main() -> int:
    if not require_python():
        return 2
    if not require_windows("Junction doctor checks"):
        return 2
    return doctor(Path.cwd())


if __name__ == "__main__":
    raise SystemExit(main())
