#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""code-map：代码地图 —— 生成 / 校验 CODE_MAP.md。

子命令：
  update    重写树内全部 CODE_MAP.md（启用标记为空文件，由人创建）
  validate  只检查，失败退出码非零；成功时输出覆盖摘要

权威规格：vendor/skills-hub/code-map/地图规格.md
仅使用标准库。UTF-8；生成文件换行 LF。
"""

import ast
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

GENERATED_MARK = "<!-- generated-by: code-map -->"
MAP_NAME = "CODE_MAP.md"
PKG_NAME = "package.json"
NO_INDEX = ".no-index"
NO_DESCEND = ".no-descend"

# 生成物与依赖目录：不读 .gitignore（不做隐式推断），其它要排除的目录由 .no-index 显式声明。
SKIP_DIRS = frozenset({
    "node_modules", "__pycache__", "venv", "env", "dist", "build", "target",
    "coverage", "site-packages", "vendor",
})
MAX_FILE_BYTES = 1 << 20

# 扩展名 → (语言, 缩写)。新增语言只改这一张表，并在规格「语言覆盖」同步。
EXT_LANG = {
    ".py": ("Python", "Py"),
    ".ts": ("TypeScript", "Ts"), ".tsx": ("TypeScript", "Ts"),
    ".mts": ("TypeScript", "Ts"), ".cts": ("TypeScript", "Ts"),
    ".js": ("JavaScript", "Js"), ".jsx": ("JavaScript", "Js"),
    ".mjs": ("JavaScript", "Js"), ".cjs": ("JavaScript", "Js"),
    ".go": ("Go", "Go"), ".c": ("C", "C"), ".h": ("C", "C"),
    ".cc": ("C++", "Cpp"), ".cpp": ("C++", "Cpp"), ".hpp": ("C++", "Cpp"),
    ".rs": ("Rust", "Rs"), ".java": ("Java", "Java"), ".cs": ("C#", "Cs"),
    ".ps1": ("PowerShell", "Ps"), ".sh": ("Shell", "Sh"),
    ".vue": ("Vue", "Vue"),
}
CODE_EXTS = frozenset(EXT_LANG)
JS_LIKE = ("TypeScript", "JavaScript", "Vue")

VUE_SCRIPT_RE = re.compile(r"<script\b[^>]*>(.*?)</script\s*>", re.IGNORECASE | re.DOTALL)

JS_EXPORT_RE = re.compile(
    r"^\s*export\s+(?:default\s+)?(?:declare\s+)?(?:abstract\s+)?(?:async\s+)?"
    r"(?:function|class|const|let|var|interface|type|enum)\s+([A-Za-z_$][\w$]*)"
)
JS_EXPORT_LIST_RE = re.compile(r"^\s*export\s+(?:default\s+)?\{([^}]*)\}")
JS_SPEC_RE = re.compile(r"""(?:\bfrom|\brequire|\bimport)\s*\(?\s*['"]([^'"]+)['"]""")

JS_SUFFIXES = ("", ".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs",
               ".vue", "/index.ts", "/index.tsx", "/index.js", "/index.jsx")
JS_TRIMMABLE = ("js", "jsx", "mjs", "cjs", "ts", "tsx")

# 3.9 没有 sys.stdlib_module_names，用常见模块兜底；两者取并集。
STDLIB_FALLBACK = frozenset("""
__future__ abc argparse array ast asyncio base64 binascii bisect builtins bz2 calendar cmath
codecs collections concurrent configparser contextlib copy csv ctypes dataclasses datetime
decimal difflib dis email enum errno faulthandler filecmp fileinput fnmatch fractions ftplib
functools gc getopt getpass gettext glob gzip hashlib heapq hmac html http imaplib importlib
inspect io ipaddress itertools json keyword linecache locale logging lzma mailbox math mimetypes
mmap multiprocessing netrc numbers operator os pathlib pickle pkgutil platform plistlib poplib
pprint profile pty queue quopri random re readline reprlib rlcompleter runpy sched secrets select
selectors shelve shlex shutil signal site smtplib socket socketserver sqlite3 ssl stat statistics
string stringprep struct subprocess sys sysconfig tabnanny tarfile telnetlib tempfile textwrap
threading time timeit token tokenize trace traceback tracemalloc types typing unittest urllib
uuid venv warnings wave weakref webbrowser winreg wsgiref xml xmlrpc zipfile zipimport zlib
""".split())
PY_STDLIB = frozenset(getattr(sys, "stdlib_module_names", ())) | STDLIB_FALLBACK
NODE_BUILTINS = frozenset("""
assert async_hooks buffer child_process cluster console constants crypto dgram diagnostics_channel
dns domain events fs http http2 https inspector module net os path perf_hooks process punycode
querystring readline repl stream string_decoder sys timers tls trace_events tty url util v8 vm
wasi worker_threads zlib
""".split())

MAX_PUBLIC_CHARS = 1000
MAX_FILE_EDGES = 400

LEGEND = ("记录：`路径[语言 行数]: A:公开面`；`→` 文件依赖；"
          "`→ 模块 → （外部）第三方包` 模块级外部依赖；`E:` 抽取失败")


def lang_of(path: Path) -> str:
    return EXT_LANG[path.suffix.lower()][0]


def print_err(msg: str) -> None:
    print(msg, file=sys.stderr)


def dirname(rel: str) -> str:
    return rel.rsplit("/", 1)[0] if "/" in rel else ""


def join_posix(base: str, spec: str) -> str:
    parts = base.split("/") if base else []
    for seg in spec.split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            if parts:
                parts.pop()
            continue
        parts.append(seg)
    return "/".join(parts)


def count_lines(data: bytes) -> int:
    if not data:
        return 0
    return data.count(b"\n") + (0 if data.endswith(b"\n") else 1)


# ---------- 逐文件抽取 ----------

def const_str_list(node):
    if isinstance(node, (ast.List, ast.Tuple)):
        out = []
        for elt in node.elts:
            if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                out.append(elt.value)
            else:
                return None
        return out
    return None


def is_main_guard(test) -> bool:
    if not isinstance(test, ast.Compare) or len(test.ops) != 1:
        return False
    left, right = test.left, test.comparators[0]
    return (isinstance(left, ast.Name) and left.id == "__name__"
            and isinstance(right, ast.Constant) and right.value == "__main__")


def python_facts(text: str):
    """返回 (公开面, imports[(模块, 相对层级)], 入口标记, 错误)。只看模块顶层语句。"""
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        return [], [], None, f"Python 解析失败：{exc.msg}（第 {exc.lineno} 行）"
    public, imports, entry, names_all = [], [], None, None
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            public.append(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for tgt in targets:
                if isinstance(tgt, ast.Name) and tgt.id == "__all__":
                    found = const_str_list(node.value)
                    if found is not None:
                        names_all = found
        elif isinstance(node, ast.Import):
            imports.extend((alias.name, 0) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.append((node.module or "", node.level))
        elif isinstance(node, ast.If) and is_main_guard(node.test):
            entry = 'if __name__ == "__main__"'
    public = names_all if names_all is not None else [n for n in public if not n.startswith("_")]
    return sorted(set(public)), imports, entry, None


def js_facts(text: str):
    """行级抽取（不建语法树）：返回 (公开面, 模块说明符列表)。"""
    public, specs = [], []
    for raw in text.split("\n"):
        line = raw.strip()
        if not line or line.startswith("//") or line.startswith("/*") or line.startswith("*"):
            continue
        match = JS_EXPORT_RE.match(raw)
        if match:
            public.append(match.group(1))
        match = JS_EXPORT_LIST_RE.match(raw)
        if match:
            for part in match.group(1).split(","):
                bits = part.split()
                if not bits:
                    continue
                name = bits[-1] if len(bits) >= 3 and bits[-2] == "as" else bits[0]
                if name != "default":
                    public.append(name)
        specs.extend(m.group(1) for m in JS_SPEC_RE.finditer(raw))
    return sorted(set(public)), specs


def vue_facts(text: str):
    """只看 <script> / <script setup> 块；模板里的引用与 setup 顶层绑定不是 export。"""
    blocks = "\n".join(m.group(1) for m in VUE_SCRIPT_RE.finditer(text))
    return js_facts(blocks)


def format_public(names):
    """按字符预算截断，超出部分只留总数。"""
    shown, used = [], 0
    for name in names:
        cost = len(name) + (1 if shown else 0)
        if shown and used + cost > MAX_PUBLIC_CHARS:
            break
        shown.append(name)
        used += cost
    text = ",".join(shown)
    if len(shown) < len(names):
        text += f" 等 {len(names)} 个"
    return "A:" + text


def file_facts(path: Path):
    """返回 dict：lang / abbr / lines / public / entry / imports / specs / error。"""
    data = path.read_bytes()
    facts = {"lang": lang_of(path), "abbr": EXT_LANG[path.suffix.lower()][1],
             "lines": count_lines(data), "public": [], "entry": None,
             "imports": [], "specs": [], "error": None}
    if len(data) > MAX_FILE_BYTES:
        facts["error"] = f"跳过抽取：文件超过 {MAX_FILE_BYTES // 1024 // 1024} MiB"
        return facts
    text = data.decode("utf-8", "replace")
    if facts["lang"] == "Python":
        facts["public"], facts["imports"], facts["entry"], facts["error"] = python_facts(text)
    elif facts["lang"] == "Vue":
        facts["public"], facts["specs"] = vue_facts(text)
    elif facts["lang"] in JS_LIKE:
        facts["public"], facts["specs"] = js_facts(text)
    return facts


# ---------- 依赖边解析 ----------

def hit_python(joined: str, rels):
    for cand in (joined + ".py", joined + "/__init__.py"):
        if cand in rels:
            return cand
    prefix = joined + "/"
    for rel in sorted(rels):
        if rel.startswith(prefix):
            return rel
    return None


def python_targets(rel: str, imports, rels):
    """返回 (内部目标文件, 外部顶层包)。绝对 import 只在根与文件祖先目录下解析。"""
    targets, externals = [], set()
    file_dir = dirname(rel)
    bases = [""]
    cur = file_dir
    while cur:
        bases.append(cur)
        cur = dirname(cur)
    for dotted, level in imports:
        parts = [p for p in dotted.split(".") if p]
        if level:
            base = file_dir
            for _ in range(level - 1):
                base = dirname(base)
            joined = "/".join(p for p in (base, "/".join(parts)) if p)
            hit = hit_python(joined, rels)
            if hit:
                targets.append(hit)
            continue
        if not parts:
            continue
        if parts[0] in PY_STDLIB:
            continue
        hit = None
        for base in bases:
            hit = hit_python("/".join(p for p in (base, "/".join(parts)) if p), rels)
            if hit:
                break
        if hit:
            targets.append(hit)
        else:
            externals.add(parts[0])
    return targets, externals


def js_targets(rel: str, specs, rels):
    targets, externals = [], set()
    file_dir = dirname(rel)
    for spec in specs:
        if not spec.startswith("."):
            name = "/".join(spec.split("/")[:2]) if spec.startswith("@") else spec.split("/")[0]
            if not name.startswith("node:") and name not in NODE_BUILTINS:
                externals.add(name)
            continue
        joined = join_posix(file_dir, spec)
        tries = [joined]
        stem, dot, ext = joined.rpartition(".")
        if dot and "/" not in ext and ext.lower() in JS_TRIMMABLE:
            tries.append(stem)
        hit = next((t + suffix for t in tries for suffix in JS_SUFFIXES
                    if t + suffix in rels), None)
        if hit:
            targets.append(hit)
    return targets, externals


# ---------- 扫描 ----------

def scan(map_dir: Path):
    """返回 (代码文件, 分区, 排除区, package.json)，均为相对 map_dir 的 POSIX 路径。"""
    files, partitions, excluded, pkgs = [], [], [], []
    for dirpath, dirnames, filenames in os.walk(map_dir):
        dp = Path(dirpath)
        rel = dp.relative_to(map_dir).as_posix()
        rel = "" if rel == "." else rel
        flat = (dp / NO_DESCEND).exists()
        keep = []
        for name in sorted(dirnames):
            if name.startswith(".") or name in SKIP_DIRS:
                continue
            sub = dp / name
            sub_rel = (rel + "/" + name) if rel else name
            if (sub / NO_INDEX).exists():
                excluded.append(sub_rel)
                continue
            if (sub / MAP_NAME).is_file():
                partitions.append(sub_rel)
            elif not flat:
                keep.append(name)
        dirnames[:] = keep
        for name in sorted(filenames):
            if name.startswith(".") or name == MAP_NAME:
                continue
            file_rel = (rel + "/" + name) if rel else name
            if name == PKG_NAME:
                pkgs.append(file_rel)
            elif Path(name).suffix.lower() in CODE_EXTS:
                files.append(file_rel)
    return sorted(files), sorted(partitions), sorted(excluded), sorted(pkgs)


def bin_targets(map_dir: Path, pkg_rel: str):
    try:
        data = json.loads((map_dir / pkg_rel).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    field = data.get("bin") if isinstance(data, dict) else None
    if isinstance(field, str):
        values = [field]
    elif isinstance(field, dict):
        values = [v for v in field.values() if isinstance(v, str)]
    else:
        values = []
    return [join_posix(dirname(pkg_rel), v) for v in values]


# ---------- 生成 ----------

def dependency_rows(files, facts, rels):
    """内部边逐文件；第三方按模块聚合；文件边超上限时内部边退回模块聚合。"""
    internal, external = set(), set()
    for rel in files:
        fact = facts[rel]
        if fact["lang"] == "Python":
            targets, externals = python_targets(rel, fact["imports"], rels)
        elif fact["lang"] in JS_LIKE:
            targets, externals = js_targets(rel, fact["specs"], rels)
        else:
            continue
        internal.update((rel, target) for target in targets if target != rel)
        source = dirname(rel) or "."
        external.update((source, "（外部）" + name) for name in externals)

    rows = []
    if len(internal) > MAX_FILE_EDGES:
        internal = {(dirname(a) or ".", dirname(b) or ".")
                    for a, b in internal
                    if (dirname(a) or ".") != (dirname(b) or ".")}
        rows.append(f"（文件边超过 {MAX_FILE_EDGES} 条，内部依赖按模块聚合）")
    rows.extend(f"{a} → {b}" for a, b in sorted(internal))
    rows.extend(f"{a} → {b}" for a, b in sorted(external))
    return rows


def render(map_dir: Path):
    """返回 (内容, 错误列表)。错误不影响其余内容生成。"""
    files, partitions, _, pkgs = scan(map_dir)
    rels = set(files)
    facts, errors = {}, []
    for rel in files:
        facts[rel] = file_facts(map_dir / rel)
        if facts[rel]["error"]:
            errors.append(f"{map_dir / rel}: {facts[rel]['error']}")

    lang_counts = Counter(facts[rel]["lang"] for rel in files)
    langs = "、".join(f"{name} {num}" for name, num in
                     sorted(lang_counts.items(), key=lambda kv: (-kv[1], kv[0]))) or "无"

    entries = [(rel, facts[rel]["entry"]) for rel in files if facts[rel]["entry"]]
    for pkg_rel in pkgs:
        entries.extend((pkg_rel, f"bin → {target}")
                       for target in bin_targets(map_dir, pkg_rel))
    entries.sort()

    lines = [GENERATED_MARK, "", "# 代码地图", "",
             f"覆盖：{len(files)} 个文件 / {len({dirname(rel) for rel in files})} 个模块 / {langs}",
             LEGEND]

    def block(title, rows):
        if rows:
            lines.extend(["", f"## {title}", "", "```text", *rows, "```"])

    block("入口点", [f"{rel} — {marker}" for rel, marker in entries])
    block("分区", [f"{part}/{MAP_NAME}" for part in partitions])

    records = []
    for rel in files:
        fact = facts[rel]
        fields = []
        if fact["public"]:
            fields.append(format_public(fact["public"]))
        if fact["error"]:
            fields.append("E:" + fact["error"])
        record = f"{rel}[{fact['abbr']} {fact['lines']}]"
        records.append(record + (": " + " | ".join(fields) if fields else ""))
    block("文件", records)
    block("依赖", dependency_rows(files, facts, rels))

    return "\n".join(lines) + "\n", errors


# ---------- 子命令 ----------

def find_maps(root: Path):
    result = []
    for dirpath, dirnames, _ in os.walk(root):
        dirnames[:] = [d for d in dirnames
                       if not d.startswith(".") and d not in SKIP_DIRS
                       and not (Path(dirpath) / d / NO_INDEX).exists()]
        path = Path(dirpath) / MAP_NAME
        if path.is_file():
            result.append(path)
    return sorted(result)


# ---------- 差异摘要 ----------

RECORD_RE = re.compile(r"^(.+?)\[(\w+) (\d+)\](?:: (.*))?$")


def parse_map(text):
    """把已生成的地图解析成可比较的结构；缺生成标记时返回 None。"""
    if GENERATED_MARK not in text:
        return None
    sections, current = {}, None
    for line in text.split("\n"):
        if line.startswith("## "):
            current = line[3:].strip()
            sections.setdefault(current, [])
        elif current and line and not line.startswith(("```", "#", "<!--", "记录：")):
            sections[current].append(line)
    files = {}
    for row in sections.get("文件", []):
        match = RECORD_RE.match(row)
        if match:
            files[match.group(1)] = (match.group(2), match.group(3), match.group(4) or "")
    edges = {row for title in ("依赖", "模块边") for row in sections.get(title, [])
             if " → " in row}
    return {"files": files, "edges": edges,
            "entries": set(sections.get("入口点", [])),
            "partitions": set(sections.get("分区", []))}


def drift_lines(old, new):
    """只描述结构差异；行数只为噪音时明确说出来。"""
    lines = []
    old_files, new_files = old["files"], new["files"]
    added = sorted(set(new_files) - set(old_files))
    removed = sorted(set(old_files) - set(new_files))
    if added or removed:
        detail = "、".join(removed[:3] + added[:3])
        more = "" if len(removed) + len(added) <= 6 else " 等"
        lines.append(f"  文件：+{len(added)} −{len(removed)}（{detail}{more}）")
    line_only, changed = [], []
    for rel in sorted(set(old_files) & set(new_files)):
        old_record, new_record = old_files[rel], new_files[rel]
        if old_record[2] == new_record[2]:
            if old_record[:2] != new_record[:2]:
                line_only.append(rel)
        else:
            changed.append(rel)
    if line_only:
        lines.append(f"  仅行数变化：{len(line_only)} 个文件")
    if changed:
        more = "" if len(changed) <= 4 else " 等"
        lines.append(f"  公开面或抽取状态变化：{len(changed)} 个（"
                     f"{'、'.join(changed[:4])}{more}）")
    added_edges = new["edges"] - old["edges"]
    removed_edges = old["edges"] - new["edges"]
    if added_edges or removed_edges:
        lines.append(f"  依赖：+{len(added_edges)} −{len(removed_edges)}")
    for key, label in (("entries", "入口点"), ("partitions", "分区")):
        if old[key] != new[key]:
            lines.append(f"  {label}：+{len(new[key] - old[key])} −{len(old[key] - new[key])}")
    return lines


def cmd_update(root: Path) -> int:
    maps = find_maps(root)
    if not maps:
        print(f"update: 树内没有任何 {MAP_NAME}，无事可做（启用需先由人创建空文件）")
        return 0
    errors, written = [], 0
    for map_path in maps:
        content, errs = render(map_path.parent)
        errors.extend(errs)
        if map_path.read_text(encoding="utf-8") != content:
            with open(map_path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(content)
            written += 1
    print(f"update: 重写 {written} 个 {MAP_NAME}")
    for err in errors:
        print_err(err)
    return 1 if errors else 0


def cmd_validate(root: Path) -> int:
    maps = find_maps(root)
    if not maps:
        print(f"validate: 树内没有任何 {MAP_NAME}，无事可做")
        return 0
    problems = []
    for map_path in maps:
        base = map_path.parent
        if (base / NO_INDEX).exists():
            problems.append(
                f"{base}: 同目录同时存在 {NO_INDEX} 与 {MAP_NAME}；"
                f"{NO_INDEX} 只对上层扫描者生效，停用请删除 {MAP_NAME}")
        if map_path.stat().st_size == 0:
            problems.append(f"{map_path}: 空文件仅作启用标记，先运行 update")
            continue
        content, errs = render(base)
        problems.extend(errs)
        current = map_path.read_text(encoding="utf-8")
        if current != content:
            detail = f"{map_path}: 与重新生成结果不一致（或缺生成标记）"
            old, new = parse_map(current), parse_map(content)
            if old and new:
                summary = drift_lines(old, new)
                if summary:
                    detail += "\n" + "\n".join(summary)
            problems.append(detail)
    if problems:
        for problem in problems:
            print_err(problem)
        print_err(f"validate: 发现 {len(problems)} 个问题")
        return 1
    for map_path in maps:
        files, partitions, excluded, _ = scan(map_path.parent)
        lang_counts = Counter(lang_of(Path(rel)) for rel in files)
        langs = "、".join(f"{name} {num}" for name, num in
                         sorted(lang_counts.items(), key=lambda kv: (-kv[1], kv[0]))) or "无"
        print(f"validate: {map_path} 覆盖 {len(files)} 个文件 / "
              f"{len({dirname(rel) for rel in files})} 个模块 / {len(partitions)} 个分区 / "
              f"{len(excluded)} 个排除区（{langs}）")
    print("validate: 通过")
    return 0


def main(argv) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    if len(argv) != 3:
        print_err(f"用法：{argv[0]} <update|validate> <dir>")
        return 2
    cmd, dir_str = argv[1], argv[2]
    root = Path(dir_str)
    if not root.is_dir():
        print_err(f"目录不存在：{dir_str}")
        return 2
    handler = {"update": cmd_update, "validate": cmd_validate}.get(cmd)
    if handler is None:
        print_err(f"未知子命令：{cmd}")
        return 2
    return handler(root)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
