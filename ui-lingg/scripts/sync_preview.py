#!/usr/bin/env python3
"""Validate tokens.json references and regenerate preview/tokens-data.js."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REFERENCE_RE = re.compile(r"^\{([^}]+)\}$")
SKILL_ROOT = Path(__file__).resolve().parent.parent
TOKENS_PATH = SKILL_ROOT / "tokens.json"
TARGET_PATH = SKILL_ROOT / "preview" / "tokens-data.js"
THEMES = ("light", "dark")


def lookup(data: dict, path: str, theme: str):
    parts = path.split(".")
    layer = parts.pop(0)
    if layer == "semantic":
        node = data["semantic"][theme]
    elif layer == "primitive":
        node = data["primitive"]
    elif layer == "component":
        node = data["component"]
    else:
        raise KeyError(f"未知令牌层: {path}")
    for key in parts:
        if not isinstance(node, dict) or key not in node:
            raise KeyError(f"未知令牌: {path}")
        node = node[key]
    return node


def resolve(data: dict, path: str, theme: str, seen: set[str] | None = None) -> str:
    seen = set() if seen is None else seen
    if path in seen:
        raise ValueError(f"令牌循环引用: {path}")
    seen.add(path)
    raw = lookup(data, path, theme)
    if not isinstance(raw, str):
        raise ValueError(f"令牌不是字符串: {path}")
    match = REFERENCE_RE.fullmatch(raw)
    return resolve(data, match.group(1), theme, seen) if match else raw


def iter_leaves(node: dict, prefix: str = ""):
    for key, value in node.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            yield from iter_leaves(value, path)
        else:
            yield path, value


def validate_tokens(data: dict) -> list[str]:
    errors: list[str] = []
    light_keys = set(data["semantic"]["light"]["color"])
    dark_keys = set(data["semantic"]["dark"]["color"])
    if light_keys != dark_keys:
        errors.append(
            "semantic.light 与 semantic.dark 的颜色键不一致: "
            + ", ".join(sorted(light_keys ^ dark_keys))
        )
    for theme in THEMES:
        for group, entries in data["semantic"][theme].items():
            for key in entries:
                path = f"semantic.{group}.{key}"
                try:
                    resolve(data, path, theme)
                except (KeyError, ValueError) as error:
                    errors.append(f"{path} ({theme}): {error}")
    for path, _ in iter_leaves(data["component"]):
        for theme in THEMES:
            try:
                resolve(data, f"component.{path}", theme)
            except (KeyError, ValueError) as error:
                errors.append(f"component.{path} ({theme}): {error}")
    return errors


def build_script(data: dict) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return "window.LINGG_TOKENS = " + payload + ";\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="只检查同步状态，不写文件")
    args = parser.parse_args()

    data = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))
    errors = validate_tokens(data)
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1

    content = build_script(data)
    if args.check:
        current = TARGET_PATH.read_text(encoding="utf-8") if TARGET_PATH.is_file() else ""
        if current != content:
            print("preview 令牌数据与 tokens.json 不同步，请运行 sync_preview.py。", file=sys.stderr)
            return 1
        print("preview 令牌数据与 tokens.json 同步。")
        return 0

    TARGET_PATH.parent.mkdir(parents=True, exist_ok=True)
    if TARGET_PATH.is_file() and TARGET_PATH.read_text(encoding="utf-8") == content:
        print("preview 令牌数据已是最新。")
        return 0
    TARGET_PATH.write_text(content, encoding="utf-8")
    print("已更新 preview/tokens-data.js。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
