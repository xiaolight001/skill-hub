#!/usr/bin/env python3
"""Validate hub skills or a consuming project's enabled skill stubs."""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path


FRONTMATTER_RE = re.compile(r"\A---\r?\n(?P<yaml>[\s\S]*?)\r?\n---(?:\r?\n|\Z)")
POINTER_RE = re.compile(
    r"(?i)vendor[\\/]+skills-hub[\\/]+(?P<name>[a-z0-9-]+)[\\/]+SKILL\.md"
)
MACHINE_PATH_RE = re.compile(r"(?i)(?:\b[a-z]:[\\/]|http://localhost)")
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FORBIDDEN_DIRECTORIES = {"node_modules", ".venv", "__pycache__"}
ALLOWED_NON_SKILL_DIRECTORIES = {"doc", "_meta"}
STUB_MAX_LINES = 6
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
    if not description:
        issues.append(f"{path} : description must not be empty.")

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


def validate_project_skill(
    root: Path,
    directory: Path,
    metadata: dict[str, str],
    issues: list[str],
) -> None:
    pointers = list(POINTER_RE.finditer(metadata["content"]))
    skill_file = directory / "SKILL.md"
    if len(pointers) > 1:
        issues.append(f"{skill_file} : a hub stub must point to exactly one hub SKILL.md.")
        return
    if not pointers:
        if re.search(r"(?i)vendor[\\/]+skills-hub", metadata["content"]):
            issues.append(
                f"{skill_file} : contains a hub-style pointer that does not match "
                "the supported path format."
            )
        return

    line_count = len(metadata["content"].rstrip("\n").splitlines())
    if line_count > STUB_MAX_LINES:
        issues.append(
            f"{skill_file} : stub has {line_count} lines; keep it to at most "
            f"{STUB_MAX_LINES} (frontmatter plus one pointer sentence)."
        )

    target_name = pointers[0].group("name")
    if target_name != directory.name:
        issues.append(
            f"{skill_file} : pointer target '{target_name}' must match "
            f"directory '{directory.name}'."
        )
        return

    target_path = root / "vendor" / "skills-hub" / target_name / "SKILL.md"
    if not target_path.is_file():
        issues.append(f"{skill_file} : hub target does not exist: {target_path}")
        return

    target_metadata = parse_metadata(target_path, target_name, issues)
    if target_metadata is not None:
        if metadata["name"] != target_metadata["name"]:
            issues.append(f"{skill_file} : stub name differs from hub skill name.")
        if metadata["description"] != target_metadata["description"]:
            issues.append(
                f"{skill_file} : stub description differs from hub skill description."
            )


def validate(scope: str, root: Path, script_path: Path) -> int:
    issues: list[str] = []
    hub_root = script_path.resolve().parent.parent
    normalized_root = os.path.normcase(str(root.resolve()))
    normalized_hub_root = os.path.normcase(str(hub_root))

    if scope == "Hub":
        if normalized_root != normalized_hub_root:
            print(
                "Scope Hub must run with the hub root as the current directory. "
                f"Current: {root}",
                file=sys.stderr,
            )
            return 2
        skills_root = root
    else:
        if normalized_root == normalized_hub_root:
            print(
                "Scope Project must run with the host project root as the current directory.",
                file=sys.stderr,
            )
            return 2
        expected_script = root / "vendor" / "skills-hub" / "_meta" / "validate.py"
        if os.path.normcase(str(expected_script.resolve())) != os.path.normcase(
            str(script_path.resolve())
        ):
            print(
                "Scope Project must run from a host root whose "
                "vendor\\skills-hub contains this script. "
                f"Current: {root}",
                file=sys.stderr,
            )
            return 2
        skills_root = root / "agent" / "skills"
        if not skills_root.is_dir():
            print(f"Project skills directory does not exist: {skills_root}", file=sys.stderr)
            return 2

    try:
        skill_directories = sorted(
            (
                item
                for item in skills_root.iterdir()
                if item.is_dir() and (item / "SKILL.md").is_file()
            ),
            key=lambda item: item.name.casefold(),
        )
    except OSError as error:
        print(f"Unable to scan skills directory '{skills_root}': {error}", file=sys.stderr)
        return 2

    if scope == "Hub":
        validate_hub_layout(root, issues)

    for directory in skill_directories:
        skill_file = directory / "SKILL.md"
        metadata = parse_metadata(skill_file, directory.name, issues)
        if metadata is None:
            continue
        if scope == "Hub":
            validate_hub_skill(directory, issues)
        else:
            validate_project_skill(root, directory, metadata, issues)

    if issues:
        for issue in issues:
            print(issue, file=sys.stderr)
        return 1

    print(
        f"Validation passed ({scope}; {len(skill_directories)} skill(s)); "
        "structural checks only, content correctness is not verified."
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", choices=("Hub", "Project"), required=True)
    args = parser.parse_args()
    return validate(args.scope, Path.cwd(), Path(__file__))


if __name__ == "__main__":
    raise SystemExit(main())
