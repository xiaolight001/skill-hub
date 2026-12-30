#!/usr/bin/env python3
"""Validate hub skills: frontmatter, Chinese name prefix, resources, layout."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path


FRONTMATTER_RE = re.compile(r"\A---\r?\n(?P<yaml>[\s\S]*?)\r?\n---(?:\r?\n|\Z)")
MACHINE_PATH_RE = re.compile(r"(?i)(?:\b[a-z]:[\\/]|http://localhost)")
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
NAME_PREFIXES = (
    "agent-",
    "ui-",
    "doc-",
    "code-",
    "hw-",
    "debug-",
    "test-",
    "git-",
    "core-",
    "media-",
    "req-",
)
CHINESE_PREFIX_RE = re.compile(r"^【(?=[^】]*[\u4e00-\u9fff])[^】\s]+】 ")
YAML_HAZARD_RE = re.compile(r"(:(\s|$)|(^|\s)#|\t)")
FORBIDDEN_DIRECTORIES = {"node_modules", ".venv", "__pycache__"}
ALLOWED_NON_SKILL_DIRECTORIES = {"doc", "_meta"}
FORBIDDEN_EXTENSIONS = {
    ".pyc",
    ".zip",
    ".ttf",
    ".exe",
    ".dll",
    ".bin",
    ".obj",
    ".o",
    ".a",
    ".so",
    ".class",
}
TEXT_EXTENSIONS = {
    ".md",
    ".txt",
    ".ps1",
    ".psm1",
    ".py",
    ".js",
    ".ts",
    ".json",
    ".yaml",
    ".yml",
    ".csv",
    ".sh",
    ".bat",
    ".cmd",
    ".xml",
    ".html",
    ".css",
    ".toml",
    ".ini",
    ".cfg",
}


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def validate_hub_layout(root: Path, issues: list[str]) -> None:
    try:
        entries = sorted(root.iterdir(), key=lambda item: item.name.casefold())
    except OSError as error:
        issues.append(f"{root} : unable to scan the hub root: {error}")
        return
    allowed = ", ".join(sorted(ALLOWED_NON_SKILL_DIRECTORIES))
    for entry in entries:
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        if (entry / "SKILL.md").is_file():
            continue
        if entry.name in ALLOWED_NON_SKILL_DIRECTORIES:
            continue
        issues.append(
            f"{entry} : top-level directory has no SKILL.md and is not an allowed "
            f"non-skill directory ({allowed})."
        )


def parse_metadata(
    path: Path,
    directory_name: str,
    issues: list[str],
) -> dict[str, str] | None:
    try:
        content = read_text(path)
    except (OSError, UnicodeError) as error:
        issues.append(f"{path} : unable to read UTF-8 text: {error}")
        return None

    frontmatter = FRONTMATTER_RE.match(content)
    if not frontmatter:
        issues.append(f"{path} : missing or malformed YAML frontmatter.")
        return None

    yaml_text = frontmatter.group("yaml")
    name_match = re.search(r"(?m)^name:\s*(.*?)\s*$", yaml_text)
    description_match = re.search(r"(?m)^description:\s*(.*?)\s*$", yaml_text)
    if not name_match:
        issues.append(f"{path} : frontmatter must define name.")
    if not description_match:
        issues.append(f"{path} : frontmatter must define description.")
    if not name_match or not description_match:
        return None

    name = name_match.group(1).strip()
    description = description_match.group(1).strip()
    if len(name) >= 2 and name[0] == name[-1] and name[0] in "\"'":
        name = name[1:-1]
    if (
        len(description) >= 2
        and description[0] == description[-1]
        and description[0] in "\"'"
    ):
        description = description[1:-1]

    if name != directory_name:
        issues.append(f"{path} : name '{name}' must match directory '{directory_name}'.")
    if not NAME_RE.fullmatch(name):
        issues.append(
            f"{path} : name must use lowercase ASCII letters, digits, and hyphens."
        )
    elif not name.startswith(NAME_PREFIXES):
        issues.append(
            f"{path} : name must start with one of "
            f"{', '.join(NAME_PREFIXES)} (got '{name}')."
        )
    if not description:
        issues.append(f"{path} : description must not be empty.")
    elif not CHINESE_PREFIX_RE.match(description):
        issues.append(
            f"{path} : description must start with a Chinese name prefix like "
            "【运行时排查】 ."
        )
    elif YAML_HAZARD_RE.search(description):
        issues.append(
            f"{path} : description must be a YAML-safe plain scalar "
            "(no ': ', ' #', trailing ':', or tab)."
        )

    return {"name": name, "description": description, "content": content}


def validate_hub_skill(directory: Path, issues: list[str]) -> None:
    def report_walk_error(error: OSError) -> None:
        issues.append(f"{error.filename} : unable to scan skill resources: {error}")

    for current, directory_names, filenames in os.walk(
        directory, followlinks=False, onerror=report_walk_error
    ):
        current_path = Path(current)
        retained_directories: list[str] = []
        for name in directory_names:
            child = current_path / name
            if name in FORBIDDEN_DIRECTORIES:
                issues.append(
                    f"{child} : generated/dependency directory is not allowed in a hub skill."
                )
            else:
                retained_directories.append(name)
        directory_names[:] = retained_directories

        for filename in filenames:
            path = current_path / filename
            extension = path.suffix.lower()
            if extension in FORBIDDEN_EXTENSIONS:
                issues.append(
                    f"{path} : generated or binary file is not allowed in a hub skill."
                )
                continue
            if extension in TEXT_EXTENSIONS or filename == "SKILL.md":
                try:
                    text = read_text(path)
                except (OSError, UnicodeError) as error:
                    issues.append(f"{path} : unable to read UTF-8 text: {error}")
                    continue
                if MACHINE_PATH_RE.search(text):
                    issues.append(
                        f"{path} : contains a machine-specific path or localhost URL."
                    )


def validate(root: Path, script_path: Path) -> int:
    issues: list[str] = []
    hub_root = script_path.resolve().parent.parent
    if os.path.normcase(str(root.resolve())) != os.path.normcase(str(hub_root)):
        print(
            "validate.py must run with the hub root as the current directory. "
            f"Current: {root}",
            file=sys.stderr,
        )
        return 2

    validate_hub_layout(root, issues)

    try:
        skill_directories = sorted(
            (
                item
                for item in root.iterdir()
                if item.is_dir() and (item / "SKILL.md").is_file()
            ),
            key=lambda item: item.name.casefold(),
        )
    except OSError as error:
        print(f"Unable to scan skills directory '{root}': {error}", file=sys.stderr)
        return 2

    for directory in skill_directories:
        skill_file = directory / "SKILL.md"
        metadata = parse_metadata(skill_file, directory.name, issues)
        if metadata is None:
            continue
        validate_hub_skill(directory, issues)

    if issues:
        for issue in issues:
            print(issue, file=sys.stderr)
        return 1

    print(
        f"Validation passed ({len(skill_directories)} skill(s)); "
        "structural checks only, content correctness is not verified."
    )
    return 0


def main() -> int:
    return validate(Path.cwd(), Path(__file__))


if __name__ == "__main__":
    raise SystemExit(main())
