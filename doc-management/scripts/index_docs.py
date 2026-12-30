#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""doc-management 索引模式：文档目录索引 —— 生成 / 维护 / 校验 INDEX.md。

子命令：
  prepare   给树内缺 Front Matter 的 .md 插入空骨架（只动文件头，不改正文与换行符）
  initialize prepare + 生成树内全部 INDEX.md（含嵌套分区索引）
  update    按现行 Front Matter 与 H1 重写树内全部 INDEX.md（不插入 Front Matter）
  validate  只检查，失败退出码非零
  suggest   输出可直接粘贴的 Front Matter 草案（现有条目 + H2 候选），只输出到 stdout
  sync      由正文 H2 派生各文档的 include（exclude 保持人工），写回文件头
  nav       重写文档内 `doc-management:nav:<层>` 哨兵块（规划状态 / 快照最新节）
  rename    改名：git mv + 全库相对链接改写 + update/nav + 追加变更史条目（不动 Front Matter）
  move      搬家：同 rename
  retire    删除：git rm + 可选改指替代篇 + 报告入链 + 追加变更史条目
  lint      检查规划文档的已完成项与状态行、相对链接与锚点、exclude 条目漂移、
            跨篇重复表格与正文（派生事实复制）、现状层派生计数与纠错词
  dup-baseline 按当前跨篇重复重写 .docdup-baseline（冻结存量，已消失的条目移除）

权威规格：vendor/skills-hub/doc-management/索引规格.md
仅使用标准库。UTF-8 无 BOM；生成文件换行 LF。
"""

import os
import re
import sys
import time
import hashlib
import subprocess
from collections import Counter
from datetime import datetime
from pathlib import Path

GENERATED_MARK = "<!-- generated-by: doc-management -->"
INDEX_NAME = "INDEX.md"
README_NAME = "README.md"
AGENTS_NAME = "AGENTS.md"
CODE_MAP_NAME = "CODE_MAP.md"
NO_INDEX = ".no-index"
NO_DESCEND = ".no-descend"
KEYS = ("include", "exclude")
MAX_ITEM_LEN = 20
# 索引条目按层顺序排列；文件名以「层名-」开头的文档归入该层，其余排在末尾
LAYER_ORDER = ("规则", "架构", "参考", "指南", "决策", "事故", "变更史", "快照", "规划", "术语")

LIST_ITEM_RE = re.compile(r"^(\s*)- ?(.*)$")
KEY_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*):(.*)$")
H1_RE = re.compile(r"^# (.*)$")

# 条目不允许包含的字符（冒号+空格、#、中文分号、引号）
FORBIDDEN_IN_ITEM = (": ", "#", "；", '"', "'")
# H1 中视为 Markdown 标记的字符
H1_MARKUP = ("[", "]", "`", "*", "<", ">")

SKELETON = "---\ninclude: []\nexclude: []\n---\n\n"

# 任何派生文件（INDEX.md 与数据篇）都在前若干行带此标记；派生文件由脚本整段重写
GENERATED_ANY_RE = re.compile(r"^<!--\s*generated-by:", re.M)
DUP_BASELINE = ".docdup-baseline"
# 跨篇重复表格行的判据：≥3 列、规范化后长度阈值
TABLE_ROW_RE = re.compile(r"^\s*\|(.+?)\|\s*$")
DUP_MIN_CELLS = 3
DUP_MIN_LEN = 12
# 跨篇重复正文的判据：句子归一化后长度、k-gram 大小与相似度阈值
DUP_PROSE_MIN_LEN = 24
DUP_PROSE_K = 8
DUP_PROSE_MIN_RATIO = 0.65
# 现状层出现派生计数即报错（数字属于派生数据篇）
COUNT_RE = re.compile(
    r"(?<![A-Za-z\d.])\d{2,4}\s*(?:[只个颗条项类]\s*)?(?:器件|引脚|网络|未接)"
)
COUNT_LAYERS = ("参考-", "架构-", "指南-")
IGNORED_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv",
    # 工程产物与依赖缓存：Unity 的 Library、构建目录、日志目录
    "Library", "PackageCache", "Temp", "Logs", "obj", "bin", "build", "dist",
}
NAV_OPEN_RE = re.compile(r"^<!--\s*doc-management:nav:([^\s>]+)\s*-->\s*$")
NAV_CLOSE_RE = re.compile(r"^<!--\s*/doc-management:nav\s*-->\s*$")

HELP = """\
doc-management 文档索引工具：派生并校验目录内的 INDEX.md。

用法：
  python index_docs.py <命令> <dir>
  python index_docs.py sync <dir> [--prune]
  python index_docs.py <rename|move> <old.md> <new.md>
  python index_docs.py retire <file.md> [--into <替代篇.md>]
  python index_docs.py dup-baseline <dir>
  python index_docs.py --help

共性：任何命令都不创建 INDEX.md。只有 prepare / sync 改文件头，rename / move /
retire 改链接或删文件，其余不碰文档正文。<dir> 是起点目录，树内每个已启用的
INDEX.md 各自作为独立根处理。树内完全没有 INDEX.md 时：prepare / initialize 报错
（不自动创建），update / validate / suggest 无事可做并退出 0。

命令：
  prepare <dir>       给缺 Front Matter 的 .md 插入空骨架。只动文件头，正文与换行符
                      不变；不填条目文案，不覆盖已有 Front Matter。
  initialize <dir>    prepare + 生成树内全部 INDEX.md（含嵌套分区）。不填条目文案。
  update <dir>        按现行 Front Matter 与 H1 重写全部 INDEX.md；坏文件跳过后报告，
                      退出码非零。不插入 Front Matter。
  validate <dir>      只检查，不写任何文件；成功时输出每棵树的覆盖摘要（文档 / 分区 /
                      排除区）。条目超 20 字、索引根自身带 .no-index 判为错误。
  suggest <dir>       输出 Front Matter 草案：现有条目 + 正文 H2 候选（去编号与标记、
                      截断到 20 字、去重、跳过代码块）。不写文件，不做取舍。
  sync <dir>          由正文 H2 补 include（近似重复跳过，最多 10 条，既有条目不删），
                      跳过派生文件。不生成 exclude、不改 INDEX.md；不加 --prune 不删条目。
  nav <dir>           重写导航哨兵块（语法见下）。不创建哨兵块、不改块外内容；
                      块未闭合时报错，不猜。
  lint <dir>          机械检查，见下方「lint 检查项」。不写文件。
  rename <old> <new>  git mv → 按解析路径改全库相对链接 → update → nav → 追加变更史条目。
  move <old> <new>    同 rename。不动任何文档的 Front Matter；不整体移动目录。
  retire <file>       git rm；带 --into 时把入链改指替代篇，否则列出待人工处理的入链
                      → update → nav → 变更史条目。不猜替代篇，不删入链句子。
  dup-baseline <dir>  按当前跨篇重复重写 .docdup-baseline，冻结存量；已消失的条目移除，
                      当前无重复时删除基线文件。

导航哨兵（块外是人写内容，块内每次全量重写）：
  <!-- doc-management:nav:规划 -->
  <!-- /doc-management:nav -->
  层为 规划（收该篇状态行首句）或 快照（收最近一个带日期的分节标题）。
  条目按相对路径排序；层名后加 @<路径> 可换范围，@repo 表示仓库根。

lint 检查项（错误使退出码非零，警告只打印不阻断）：
  已完成项残留    错误  规划- 篇或 规划/ plans/ planning/ 目录下的文档出现 - [x]
  状态行缺失      警告  同上，Front Matter 之后前 10 个非空行无「状态：」或「当前阶段：」
  状态行过长/流水账 警告 同上，状态行超过 200 字，或出现完成 / 历史叙述词
  状态行缺时刻    警告  同上，状态行没有 `YYYY-MM-DD HH:MM` 时刻
  链接与锚点      错误  相对路径不存在，或 #锚点 不在目标标题的 slug 中（重名按 GitHub
                        规则带 -1 / -2 后缀）
  链接未校验      警告  链接目标含空格或无法解析；写成 [文字](<路径 with space.md>) 可校验
  时态混排        警告  参考- / 架构- / 术语- 出现日期、进度词或纠错叙事词，
                        每篇最多 3 条；行内代码、链接目标、文件名里的日期不算线索
  exclude 漂移    警告  exclude 条目作为子串出现在某个标题中
  README 手写清单 警告  同目录有 INDEX.md 的 README.md 用 ≥4 个列表项或表格行逐条链树内文档
  标题层级        警告  单篇多于一个一级标题，或标题从 H1 直接跳到 H3 等跳级
  归档目录缺标记  警告  已启用树内名为 archived 的目录缺 .no-index
  索引行过宽      警告  INDEX.md 中任一行超过 120 字符
  跨篇重复表格    错误  同一表格行（≥3 列、规范化后 ≥12 字）出现在 ≥2 篇；
                        命中 .docdup-baseline 冻结哈希则不报
  跨篇重复正文    警告  句子归一化后 ≥24 字，在 ≥2 篇完全相同或 8-gram 包含度 ≥0.65；
                        路径 / 文件名与来源 / 适用工程等元数据行不计；
                        命中 .docdup-baseline 冻结哈希则不报
  派生计数        错误  参考- / 架构- / 指南- 出现 N 器件 / N 引脚 这类计数
  扫描跳过 .no-index 目录、隐藏目录、围栏代码块与行内代码；不检查绝对 URL 与页内锚点。
"""


class DocError(Exception):
    """单个文档 / 索引的校验问题。"""


# ---------- 基础 IO ----------

def _eol(data: bytes) -> str:
    return "\r\n" if b"\r\n" in data else "\n"


def read_doc_bytes(path: Path) -> bytes:
    data = path.read_bytes()
    if data.startswith(b"\xef\xbb\xbf"):
        raise DocError("文件带 UTF-8 BOM（需另存为 UTF-8 无 BOM）")
    return data


def read_text(path: Path) -> str:
    """读生成物用于比对：按通用换行归一。改既有文档用 `_read_utf8`，它保留原换行。"""
    return path.read_text(encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    """写生成物：统一 LF。改既有文档用 `_write_utf8`，它保留换行并原子替换。"""
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def rel_posix(path: Path, base: Path) -> str:
    if path == base:
        return ""
    return path.relative_to(base).as_posix()


def print_err(msg: str) -> None:
    print(msg, file=sys.stderr)


# ---------- Front Matter ----------

def parse_front_matter(text: str):
    """返回 (fields, end_index)；(None, 0) 表示无 Front Matter。非法抛 DocError。"""
    lines = text.split("\n")
    if not lines or lines[0].rstrip("\r") != "---":
        return None, 0
    end = None
    for i in range(1, len(lines)):
        if lines[i].rstrip("\r") == "---":
            end = i
            break
    if end is None:
        raise DocError("Front Matter 未闭合（结束 --- 需独立成行；正文里的 --- 横线不算）")
    yaml_lines = [ln.rstrip("\r") for ln in lines[1:end]]
    fields = {}
    i = 0
    n = len(yaml_lines)
    while i < n:
        raw = yaml_lines[i]
        stripped = raw.strip()
        if stripped == "" or stripped.startswith("#"):
            i += 1
            continue
        if raw[0] in " \t":
            raise DocError("Front Matter 含未归属的缩进行（疑似嵌套映射）")
        m = KEY_RE.match(raw)
        if not m:
            raise DocError(f"Front Matter 无法解析的行：{stripped!r}")
        key, rest = m.group(1), m.group(2).strip()
        if key not in KEYS:
            raise DocError(f"Front Matter 含不允许的键：{key}（只允许 include / exclude，多余键需移除）")
        if key in fields:
            raise DocError(f"Front Matter 重复键：{key}")
        if rest == "[]":
            value = []
        elif rest.startswith("[") and rest.endswith("]"):
            inner = rest[1:-1]
            value = [p.strip() for p in inner.split(",")] if inner.strip() else []
        elif rest == "":
            i += 1
            value = []
            while i < n:
                l2 = yaml_lines[i]
                s2 = l2.strip()
                if s2 == "" or s2.startswith("#"):
                    i += 1
                    continue
                if l2[0] not in " \t":
                    break
                mm = LIST_ITEM_RE.match(l2)
                if not mm:
                    raise DocError(f"Front Matter 列表项无法解析：{s2!r}（应为 `  - 条目`，单行纯文本）")
                item = mm.group(2).strip()
                if item == "":
                    raise DocError("Front Matter 存在空条目")
                value.append(item)
                i += 1
            fields[key] = value
            continue
        else:
            raise DocError(f"字段 {key} 必须为空、[] 或列表，不允许标量值（应写 `{key}: []` 或换行 `  - 条目`）")
        fields[key] = value
        i += 1
    for k in KEYS:
        if k not in fields:
            raise DocError(f"Front Matter 缺字段：{k}（include / exclude 皆必需）")
        if not isinstance(fields[k], list):
            raise DocError(f"字段 {k} 不是列表")
    return fields, end


def find_h1(text: str, fm_end: int) -> str:
    """从 Front Matter 结束后的正文找第一个 ATX H1，返回纯文本标题。"""
    lines = text.split("\n")
    for ln in lines[fm_end + 1:]:
        line = ln.rstrip("\r")
        if not line.strip():
            continue
        m = H1_RE.match(line)
        if m:
            title = m.group(1).strip()
            if not title:
                raise DocError("H1 为空")
            for ch in H1_MARKUP:
                if ch in title:
                    raise DocError(f"H1 含 Markdown 标记：{title!r}（标题需纯文本，去掉反引号 / 链接 / 加粗）")
            return title
    raise DocError("缺少第一个 ATX H1（需以纯文本 `# 标题` 开头）")


def parse_doc(path: Path):
    """返回 (title, fields)；非法抛 DocError。"""
    text = read_doc_bytes(path).decode("utf-8")
    fields, fm_end = parse_front_matter(text)
    if fields is None:
        raise DocError("缺少 Front Matter（需以 `---` 开头，含 include / exclude）")
    title = find_h1(text, fm_end)
    for k in KEYS:
        for it in fields[k]:
            if it.startswith("- "):
                raise DocError(f"条目 {it!r} 不能以 '- ' 开头（列表标记由脚本统一加）")
            for bad in FORBIDDEN_IN_ITEM:
                if bad in it:
                    raise DocError(f"条目 {it!r} 含不允许字符 {bad!r}（禁 `: `、`#`、`；`、引号）")
            if len(it) > MAX_ITEM_LEN:
                raise DocError(
                    f"条目 {it!r} 共 {len(it)} 字，超过上限 {MAX_ITEM_LEN} 字"
                    "（超出部分属于正文，不写进索引）"
                )
    return title, fields


# ---------- 扫描 ----------

def _listdir(path: Path):
    try:
        return set(os.listdir(path))
    except OSError:
        return set()


def _is_foreign_repo(path: Path) -> bool:
    """.git 表示另一个仓库的边界（子模块 / 嵌套克隆），遍历时不穿越。"""
    return (path / ".git").exists()


def scan_dir(index_dir: Path):
    """从 index_dir 向下扫描。

    返回 (docs, partitions, excluded)：
      docs        普通受索引 .md 的相对路径（POSIX，排除 INDEX.md / README.md / AGENTS.md / CODE_MAP.md）
      partitions  含 INDEX.md 的子目录相对路径（POSIX）
      excluded    含 .no-index 的子目录相对路径（POSIX）
    含 .no-index 的目录视为排除区，不深入、不收录、不列为分区。
    含 .no-descend 的目录只收本层，未启用索引的子目录不深入（已有 INDEX.md 的仍列为分区）。
    子目录若含 INDEX.md 视为文档分区，不深入。
    """
    docs = []
    partitions = []
    excluded = []
    for dirpath, dirnames, filenames in os.walk(index_dir):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        dp = Path(dirpath)
        rel = rel_posix(dp, index_dir)
        flat = NO_DESCEND in _listdir(dp)
        keep = []
        for d in sorted(dirnames):
            sub = dp / d
            if _is_foreign_repo(sub):
                continue  # 另一个仓库的边界
            names = _listdir(sub)
            if NO_INDEX in names:
                excluded.append((rel + "/" + d) if rel else d)
                continue  # 排除区：不深入、不收录、不列为分区
            if INDEX_NAME in names:
                partitions.append((rel + "/" + d) if rel else d)
            elif not flat:
                keep.append(d)
        dirnames[:] = keep
        for fn in sorted(filenames):
            if fn.endswith(".md") and fn not in (
                    INDEX_NAME, README_NAME, AGENTS_NAME, CODE_MAP_NAME):
                docs.append((rel + "/" + fn) if rel else fn)
    return sorted(docs), sorted(partitions), sorted(excluded)


def find_indexes(root: Path):
    """树内全部 INDEX.md 路径（跳过隐藏目录、依赖目录与其它仓库），排序。

    文件名按实际大小写比对：Windows 上 `is_file()` 会把 `index.md` 当成
    `INDEX.md`，从而把第三方文档树（Unity 包缓存、组件说明）误当索引树。
    """
    result = []
    for dirpath, dirnames, filenames in os.walk(root):
        dp = Path(dirpath)
        dirnames[:] = [d for d in dirnames
                       if not d.startswith(".")
                       and d not in IGNORED_DIRS
                       and not _is_foreign_repo(dp / d)
                       and NO_INDEX not in _listdir(dp / d)]
        if INDEX_NAME in filenames:
            result.append(dp / INDEX_NAME)
    return sorted(result)


def indexed_docs(root: Path):
    """树内全部受索引 .md → {Path: 所属根 INDEX 路径}。"""
    result = {}
    for idx in find_indexes(root):
        docs, _, _ = scan_dir(idx.parent)
        for rel in docs:
            result.setdefault(idx.parent / rel, idx)
    return result


# ---------- 生成 ----------

def render_entry(title: str, rel: str, fields: dict) -> str:
    inc = fields["include"]
    exc = fields["exclude"]
    inc_txt = "；".join(inc) if inc else "（无）"
    exc_txt = "；".join(exc) if exc else "（无）"
    return f"- [{title}]({rel})\n  - 包含：{inc_txt}\n  - 不包含：{exc_txt}"


def _layer_rank(rel: str) -> tuple:
    """排序键：层顺序优先，其次相对路径。层前缀取文件名，或所在目录名。"""
    parts = Path(rel).parts
    name = parts[-1]
    for i, layer in enumerate(LAYER_ORDER):
        if name.startswith(layer + "-") or layer in parts[:-1]:
            return (i, rel)
    return (len(LAYER_ORDER), rel)


def generate_index(index_path: Path):
    """生成单个 INDEX.md 的内容。返回 (content, errors)。坏文档跳过并报告。"""
    index_dir = index_path.parent
    docs, partitions, _ = scan_dir(index_dir)
    parsed = []
    errors = []
    for rel in docs:
        p = index_dir / rel
        try:
            title, fields = parse_doc(p)
        except DocError as e:
            errors.append(f"{p}: {e}")
            continue
        except UnicodeDecodeError:
            errors.append(f"{p}: 不是 UTF-8 编码（先转成 UTF-8 无 BOM）")
            continue
        parsed.append((rel, title, fields))
    counts = Counter(title for _, title, _ in parsed)
    labels = {}
    for rel, title, _ in parsed:
        if counts[title] == 1:
            labels[rel] = title
            continue
        suffix = Path(rel).parent.as_posix()
        labels[rel] = f"{title}（{suffix if suffix != '.' else Path(rel).stem}）"
    duplicated = Counter(labels.values())
    for rel, title, _ in parsed:
        if duplicated[labels[rel]] > 1:
            labels[rel] = f"{title}（{Path(rel).with_suffix('').as_posix()}）"
    entries = []
    for rel, title, fields in parsed:
        entries.append((_layer_rank(rel), render_entry(labels[rel], rel, fields)))
    for rel in partitions:
        entries.append(((len(LAYER_ORDER), rel + "/" + INDEX_NAME),
                        f"- [{Path(rel).name}]({rel}/{INDEX_NAME})（文档分区）"))
    entries.sort(key=lambda x: x[0])
    lines = [GENERATED_MARK, "", "# 文档目录索引", ""]
    for _, entry_text in entries:
        lines.append(entry_text)
    return "\n".join(lines) + "\n", errors


# ---------- 子命令 ----------

def insert_skeleton(path: Path) -> bool:
    """缺 Front Matter 则插入空骨架；已有则不覆盖。返回是否插入。"""
    data = read_doc_bytes(path)
    if data.startswith(b"---"):
        return False
    text = data.decode("utf-8")
    eol = _eol(data)
    skeleton = SKELETON.replace("\n", eol)
    path.write_bytes((skeleton + text).encode("utf-8"))
    return True


def cmd_prepare(root: Path) -> int:
    indexes = find_indexes(root)
    if not indexes:
        print_err("树内没有任何 INDEX.md（不自动创建）：prepare 失败")
        return 1
    changed, errors = 0, []
    for p in sorted(indexed_docs(root)):
        try:
            if insert_skeleton(p):
                changed += 1
                print(f"prepare: 插入骨架 {p}")
        except DocError as e:
            errors.append(f"{p}: {e}")
    print(f"prepare: 完成，插入 {changed} 个骨架")
    for e in errors:
        print_err(e)
    return 1 if errors else 0


def _regenerate(root: Path, mode: str) -> int:
    """initialize / update 共用：重写树内全部 INDEX.md；坏文件跳过并报告。"""
    errors = []
    written = 0
    for idx in find_indexes(root):
        content, errs = generate_index(idx)
        errors.extend(errs)
        if read_text(idx) != content:
            write_text(idx, content)
            written += 1
    print(f"{mode}: 重写 {written} 个 INDEX.md")
    for e in errors:
        print_err(e)
    return 1 if errors else 0


def cmd_initialize(root: Path) -> int:
    if not find_indexes(root):
        print_err("树内没有任何 INDEX.md（不自动创建）：initialize 失败")
        return 1
    rc = cmd_prepare(root)
    if rc != 0:
        return rc
    return _regenerate(root, mode="initialize")


def cmd_update(root: Path) -> int:
    if not find_indexes(root):
        print("update: 树内没有任何 INDEX.md，无事可做")
        return 0
    return _regenerate(root, mode="update")


def cmd_validate(root: Path) -> int:
    indexes = find_indexes(root)
    if not indexes:
        print("validate: 树内没有任何 INDEX.md，无事可做")
        return 0
    problems = []
    for idx in indexes:
        if (idx.parent / NO_INDEX).exists():
            problems.append(
                f"{idx.parent}: 同目录同时存在 {NO_INDEX} 与 {INDEX_NAME}；"
                f"{NO_INDEX} 只对上层扫描者生效，停用请删除 {INDEX_NAME}"
            )
        content, errs = generate_index(idx)
        problems.extend(errs)
        if read_text(idx) != content:
            problems.append(f"{idx}: 与重新生成结果不一致（或缺生成标记）")
    if problems:
        for p in problems:
            print_err(p)
        print_err(f"validate: 发现 {len(problems)} 个问题")
        return 1
    for idx in indexes:
        docs, partitions, excluded = scan_dir(idx.parent)
        print(
            f"validate: {idx} 覆盖 {len(docs)} 篇文档 / "
            f"{len(partitions)} 个分区 / {len(excluded)} 个排除区"
        )
    print("validate: 通过")
    return 0


# ---------- suggest ----------

H2_RE = re.compile(r"^#{2}\s+(.*)$")
NUM_PREFIX_RE = re.compile(r"^\s*\d+(?:\.\d+)*[\.、)]?\s*")
DATE_TIME_PREFIX_RE = re.compile(r"^\s*\d{4}-\d{2}-\d{2}(\s+\d{2}:\d{2})?\s*")
CN_NUM_PREFIX_RE = re.compile(r"^\s*[一二三四五六七八九十]+[、\.]\s*")
LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")


def _clean_candidate(raw: str) -> str:
    """从 H2 标题提炼 include 候选：去日期时间、去编号、去标记、截断 <=20 字。"""
    t = raw.strip()
    t = DATE_TIME_PREFIX_RE.sub("", t)
    t = NUM_PREFIX_RE.sub("", t)
    t = CN_NUM_PREFIX_RE.sub("", t)
    t = LINK_RE.sub(r"\1", t)
    for ch in ("`", "*"):
        t = t.replace(ch, "")
    t = t.replace("：", " ").replace(":", " ").strip()
    if len(t) > MAX_ITEM_LEN:
        t = t[:MAX_ITEM_LEN].rstrip()
    return t


def extract_h2_candidates(path: Path):
    """返回候选 include 列表（按出现顺序去重）；跳过代码块。非法文档也尝试提取。"""
    text = read_text(path)
    cands = []
    seen = set()
    in_fence = False
    for ln in text.split("\n"):
        line = ln.rstrip("\r")
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = H2_RE.match(line)
        if not m:
            continue
        c = _clean_candidate(m.group(1))
        if not c or c in seen:
            continue
        seen.add(c)
        cands.append(c)
    return cands


def render_frontmatter(include, exclude) -> str:
    def block(key, items):
        if not items:
            return f"{key}: []"
        return key + ":\n" + "\n".join(f"  - {item}" for item in items)

    return "\n".join(["---", block("include", include), block("exclude", exclude), "---"])


def cmd_suggest(root: Path) -> int:
    """逐文档输出可直接粘贴的 Front Matter 草案。只输出，不写任何文件。"""
    for idx in find_indexes(root):
        docs, _, _ = scan_dir(idx.parent)
        print(f"=== {idx.parent.as_posix()} ===")
        for rel in docs:
            path = idx.parent / rel
            try:
                fields, _ = parse_front_matter(read_doc_bytes(path).decode("utf-8"))
            except DocError as e:
                print_err(f"{path}: {e}（草案按无 Front Matter 生成）")
                fields = None
            existing = fields or {"include": [], "exclude": []}
            merged = list(existing["include"])
            for cand in extract_h2_candidates(path):
                if cand not in merged:
                    merged.append(cand)
            print(f"## {rel}")
            print(render_frontmatter(merged, existing["exclude"]))
    return 0


# ---------- lint ----------

LINK_TARGET_RE = re.compile(r"\[[^\]]*\]\(([^)]*)\)")
LINK_TITLE_RE = re.compile(r"^(\S+)\s+[\"'(].*$")
CHECKBOX_DONE_RE = re.compile(r"^\s*[-*]\s*\[[xX]\]")
STATUS_LINE_RE = re.compile(r"^(状态|当前阶段)\s*[:：]")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
HEADING_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
INLINE_MARK_RE = re.compile(r"[`*_~]")
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")
SLUG_DROP_RE = re.compile(r"[^\w\- ]")
ABSOLUTE_URL_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
PLANNING_PREFIX = "规划-"
PLANNING_DIRS = ("规划", "plans", "planning")
# 归档区目录名：其内文档不再维护，靠 .no-index 移出索引与扫描
ARCHIVE_DIR = "archived"
# 单篇归档阈值：节数 / 字节数（唯一出处，文档见 索引规格.md「归档」）
ARCHIVE_MAX_H2 = 25
ARCHIVE_MAX_BYTES = 30 * 1024
# 阈值只作用于随时间沉积的层：这些篇只追加、不重构，越界就该拆旧窗口
ARCHIVE_LAYERS = ("变更史-", "快照-", "事故-", "决策-")
# 时态混排线索：这些层只陈述现状，出现日期或进度词通常是快照 / 规划内容混入
STATIC_LAYERS = ("参考-", "架构-", "术语-")
TENSE_WORD_RE = re.compile(
    r"(已完成|已实现|已验收|待实施|待验证|尚未实现|"
    r"定因|已关闭|待办删除|已修复|已解决|已排除|曾测|问题消失|"
    r"本次|本轮|这一轮|旧结论|草稿|同日|被否掉|待实测)"
)
DATE_RE = re.compile(r"(?<!\d)20\d{2}-\d{2}-\d{2}(?!\d)")
# 规划状态行：短句只写当前阶段与暂缓，不写完成历史
STATUS_LINE_LIMIT = 200
STATUS_HISTORY_RE = re.compile(
    r"(?:已完成|已实现|已验收|已关闭|已删除|已修复|已解决|已排除|已落地|已就位|"
    r"已通过|已跑通|已补焊|已重烧|(?:验收|测试|联调|构建|修复|调试|烧写|实现)完成)"
)
# 时态线索里应当忽略的片段：链接目标、文件名里的日期
LINK_PAREN_RE = re.compile(r"\]\([^)]*\)")
FILENAME_DATE_RE = re.compile(r"\S*20\d{2}-\d{2}-\d{2}\S*\.[A-Za-z0-9]{1,8}")
BULLET_RE = re.compile(r"^\s*[-*+]\s")
FIXED_NAMES = {INDEX_NAME, README_NAME, AGENTS_NAME, CODE_MAP_NAME}
# 有 INDEX 的目录里，README 逐篇列同目录文档即为手写清单（与 INDEX 双写，必漂移）
README_LIST_LIMIT = 4
# 索引一条 `- 包含：` 行的宽度上限：读者是靠这一行判断是否打开该篇
INDEX_LINE_LIMIT = 120


def strip_fences(text: str) -> str:
    """去掉围栏代码块内的行，避免把示例当成链接 / 标题。"""
    out = []
    in_fence = False
    for line in text.split("\n"):
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            out.append(line)
    return "\n".join(out)


def _clean_heading(raw: str) -> str:
    text = HEADING_LINK_RE.sub(r"\1", raw.strip())
    return INLINE_MARK_RE.sub("", text).strip()


def heading_info(text: str):
    """返回 (标题列表, 锚点集合)。跳过代码块；重名标题按 GitHub 规则加 -1、-2 后缀。"""
    titles, slugs = [], set()
    seen = {}
    for line in strip_fences(text).split("\n"):
        m = HEADING_RE.match(line.rstrip("\r"))
        if not m:
            continue
        title = _clean_heading(m.group(2))
        if not title:
            continue
        titles.append(title)
        base = re.sub(r"\s+", "-", SLUG_DROP_RE.sub("", title.lower()))
        n = seen.get(base, 0)
        seen[base] = n + 1
        slugs.add(base if n == 0 else f"{base}-{n}")
    return titles, slugs


def iter_markdown_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d for d in dirnames
            if not d.startswith(".")
            and d not in IGNORED_DIRS
            and not _is_foreign_repo(Path(dirpath) / d)
            and NO_INDEX not in _listdir(Path(dirpath) / d)
        ]
        for fn in sorted(filenames):
            if fn.endswith(".md"):
                yield Path(dirpath) / fn


def _lint_planning(path: Path, text: str, errors: list, warnings: list) -> None:
    lines = text.split("\n")
    for i, line in enumerate(lines, 1):
        if CHECKBOX_DONE_RE.match(line):
            errors.append(
                f"{path}:{i}: 规划文档含已完成项（`- [x]`）；完成后应从规划删除"
                "（结论进参考 / 决策，进度进快照）"
            )
            break
    start = 0
    if lines and lines[0].rstrip("\r") == "---":
        for i in range(1, len(lines)):
            if lines[i].rstrip("\r") == "---":
                start = i + 1
                break
    head = [(i, ln.strip()) for i, ln in enumerate(lines[start:], start + 1) if ln.strip()][:10]
    status = next(((i, ln) for i, ln in head if STATUS_LINE_RE.match(ln)), None)
    if status is None:
        warnings.append(
            f"{path}: 规划文档缺少状态行；首段写 `状态：` 或 `当前阶段：`"
        )
        return
    line_no, line = status
    if len(line) > STATUS_LINE_LIMIT:
        warnings.append(
            f"{path}:{line_no}: 规划状态行 {len(line)} 字（上限 {STATUS_LINE_LIMIT}）；"
            "只写当前阶段与暂缓，完成细节放快照并留链接"
        )
    hits = sorted({m.group(0) for m in STATUS_HISTORY_RE.finditer(line)})
    if hits:
        warnings.append(
            f"{path}:{line_no}: 规划状态行含完成 / 历史叙述（{'、'.join(hits)}）；"
            "只写当前阶段与暂缓，完成项从规划删除"
        )
    if not re.search(r"20\d{2}-\d{2}-\d{2}\s+\d{2}:\d{2}", line):
        warnings.append(
            f"{path}:{line_no}: 规划状态行缺时刻（写到分钟，格式 YYYY-MM-DD HH:MM +08）"
        )


def _split_link_target(raw: str):
    """把 `(...)` 内的原文拆成链接目标。

    返回 (target, unparsed)：
      target   可用于校验的相对目标（None 表示不需要校验）
      unparsed 无法解析出目标时的原文（供告警），否则 None
    """
    text = raw.strip()
    if not text:
        return None, None
    if text.startswith("<"):
        end = text.find(">")
        if end == -1:
            return None, text
        return text[1:end].strip(), None
    m = LINK_TITLE_RE.match(text)
    if m:  # 带标题写法：`./a.md "标题"`
        return m.group(1), None
    if re.search(r"\s", text):  # 路径含空格，无法与标题区分，跳过并告警
        return None, text
    return text, None


def _lint_links(path: Path, text: str, errors: list, warnings: list) -> None:
    scannable = INLINE_CODE_RE.sub("", strip_fences(text))
    for m in LINK_TARGET_RE.finditer(scannable):
        target, unparsed = _split_link_target(m.group(1))
        if unparsed is not None:
            warnings.append(
                f"{path}: 链接目标含空格或格式不明，未校验：{unparsed!r}"
                "（路径含空格时写成 `<路径 with space.md>`）"
            )
            continue
        if not target or target.startswith("#") or ABSOLUTE_URL_RE.match(target):
            continue
        target = target.strip("<>")
        raw_path, _, anchor = target.partition("#")
        resolved = (path.parent / raw_path).resolve() if raw_path else path
        if not resolved.exists():
            errors.append(f"{path}: 链接目标不存在：{target}")
            continue
        if not anchor or resolved.suffix != ".md":
            continue
        try:
            _, slugs = heading_info(read_doc_bytes(resolved).decode("utf-8"))
        except (DocError, UnicodeDecodeError) as e:
            errors.append(f"{resolved}: 无法读取以核对锚点：{e}")
            continue
        if anchor not in slugs:
            errors.append(f"{path}: 锚点不存在：{target}")


def _lint_exclude(path: Path, text: str, warnings: list) -> None:
    try:
        fields, _ = parse_front_matter(text)
    except DocError:
        return
    if fields is None:
        return
    titles, _ = heading_info(text)
    for item in fields["exclude"]:
        if any(item in title for title in titles):
            warnings.append(
                f"{path}: exclude 条目 {item!r} 出现在标题中；"
                "边界声明与正文可能不符"
            )


def is_planning_doc(path: Path, root: Path) -> bool:
    """规划文档：文件名以 `规划-` 开头，或位于名为 `规划` / `plans` / `planning` 的目录下。"""
    if path.name.startswith(PLANNING_PREFIX):
        return True
    try:
        parents = path.relative_to(root).parts[:-1]
    except ValueError:
        parents = path.parts[:-1]
    return any(p in PLANNING_DIRS for p in parents)


def _tense_probe(line: str) -> str:
    """剥掉行内代码、链接目标与文件名里的日期：示例、链接路径与文件名不是时态线索。"""
    text = INLINE_CODE_RE.sub("", line)
    text = LINK_PAREN_RE.sub("]", text)
    return FILENAME_DATE_RE.sub("", text)


def _lint_tense(path: Path, text: str, warnings: list) -> None:
    """现状层（参考 / 架构 / 术语）出现日期或进度词时提示时态混排。"""
    if not path.name.startswith(STATIC_LAYERS):
        return
    hits = 0
    for i, line in enumerate(strip_fences(text).split("\n"), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        probe = _tense_probe(stripped)
        if DATE_RE.search(probe) or TENSE_WORD_RE.search(probe):
            warnings.append(
                f"{path}:{i}: 现状层出现日期或进度词（可能是快照 / 规划内容混入）："
                f"{stripped[:50]}"
            )
            hits += 1
            if hits >= 3:
                return


def _lint_readme_list(path: Path, text: str, warnings: list) -> None:
    """有 INDEX 的目录里，README 用列表 / 表格逐条列树内文档，就是与 INDEX 双写的手写清单。"""
    if path.name != README_NAME or is_generated(text):
        return
    base = path.parent.resolve()
    if not (base / INDEX_NAME).is_file():
        return
    linked = set()
    for line in strip_fences(text).split("\n"):
        if not (BULLET_RE.match(line) or line.strip().startswith("|")):
            continue
        for m in LINK_TARGET_RE.finditer(INLINE_CODE_RE.sub("", line)):
            target = _split_link_target(m.group(1))[0]
            if not target or target.startswith(("#", "http://", "https://", "mailto:")):
                continue
            target_path = (base / target.partition("#")[0]).resolve()
            try:
                rel = target_path.relative_to(base)
            except ValueError:
                continue
            if target_path.is_file() and target_path.name not in FIXED_NAMES:
                linked.add(rel.as_posix())
    if len(linked) >= README_LIST_LIMIT:
        warnings.append(
            f"{path}: README 用 {len(linked)} 个列表项 / 表格行逐条列文档；"
            f"清单属于 {INDEX_NAME}，README 只写定位与一句话阅读顺序"
            f"（列表项 / 表格行 ≥{README_LIST_LIMIT} 条即视为清单）"
        )


def _iter_headings(text: str):
    """返回 (行号, 级别, 标题) 列表；跳过围栏代码块。"""
    out = []
    in_fence = False
    for i, raw in enumerate(text.split("\n"), 1):
        s = raw.rstrip("\r")
        if s.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = HEADING_RE.match(s)
        if m:
            out.append((i, len(m.group(1)), m.group(2).strip()))
    return out


def _lint_heading_structure(path: Path, text: str, warnings: list) -> None:
    """单篇只留一个 H1；标题层级不跳级（H1 直接到 H3 会让锚点与目录失真）。"""
    if is_generated(text):
        return
    headings = _iter_headings(text)
    h1s = [h for h in headings if h[1] == 1]
    if len(h1s) > 1:
        warnings.append(
            f"{path}:{h1s[1][0]}: 文档有多个一级标题（{len(h1s)} 个）；"
            "只保留一个 H1，其余标题降为二级"
        )
    prev = None
    for line_no, level, _ in headings:
        if prev is not None and level > prev + 1:
            warnings.append(
                f"{path}:{line_no}: 标题层级从 H{prev} 跳到 H{level}；标题不要跳级"
            )
        prev = level


def _lint_index_width(path: Path, text: str, warnings: list) -> None:
    """索引行是检索单位：一行塞十几个条目，读者就得逐词读完才知道该不该打开。"""
    for i, line in enumerate(text.split("\n"), 1):
        if len(line) > INDEX_LINE_LIMIT:
            warnings.append(
                f"{path}:{i}: 索引行 {len(line)} 字符（建议 ≤{INDEX_LINE_LIMIT}）："
                "条目偏多，考虑拆篇或合并条目"
            )
            return


def _lint_archive_size(path: Path, text: str, warnings: list) -> None:
    """只追加的层越阈值即提示归档：阈值不靠人记（判据见 索引规格.md「归档」）。"""
    if not path.name.startswith(ARCHIVE_LAYERS):
        return
    h2 = sum(1 for line in strip_fences(text).split("\n")
             if line.startswith("## ") and not line.startswith("### "))
    size = len(text.encode("utf-8"))
    if h2 <= ARCHIVE_MAX_H2 and size <= ARCHIVE_MAX_BYTES:
        return
    warnings.append(
        f"{path}: {h2} 节 / {size // 1024} KB，超过 {ARCHIVE_MAX_H2} 节或 "
        f"{ARCHIVE_MAX_BYTES // 1024} KB：拆出旧窗口篇后 move 进 {ARCHIVE_DIR}/"
    )


def _lint_archive_dirs(root: Path, warnings: list) -> None:
    """归档区缺 .no-index 就仍被当普通文档区收进索引，等于归档没生效。"""
    seen = set()
    for idx in find_indexes(root):
        for dirpath, dirnames, _ in os.walk(idx.parent):
            dp = Path(dirpath)
            keep = []
            for d in sorted(dirnames):
                if d.startswith(".") or d in IGNORED_DIRS or _is_foreign_repo(dp / d):
                    continue
                names = _listdir(dp / d)
                if d == ARCHIVE_DIR and NO_INDEX not in names and dp / d not in seen:
                    seen.add(dp / d)
                    warnings.append(
                        f"{dp / d}: 归档目录缺少 {NO_INDEX}，其中的文档仍会被索引与校验"
                    )
                if NO_INDEX in names or INDEX_NAME in names:
                    continue  # 排除区与已启用分区各自处理，不重复报
                keep.append(d)
            dirnames[:] = keep


def cmd_lint(root: Path) -> int:
    """检查规划状态、链接、时态、exclude 漂移、README 清单、索引行宽、归档与跨篇重复；不写文件。"""
    errors, warnings = [], []
    count = 0
    indexed = {p.resolve() for p in indexed_docs(root)}
    for path in iter_markdown_files(root):
        count += 1
        try:
            text = read_doc_bytes(path).decode("utf-8")
        except (DocError, UnicodeDecodeError) as e:
            errors.append(f"{path}: {e}")
            continue
        if is_planning_doc(path, root):
            _lint_planning(path, text, errors, warnings)
        _lint_heading_structure(path, text, warnings)
        _lint_links(path, text, errors, warnings)
        if path.name == INDEX_NAME:
            _lint_index_width(path, text, warnings)
        if path.name == README_NAME:
            _lint_readme_list(path, text, warnings)
        if path.resolve() in indexed:
            _lint_exclude(path, text, warnings)
        if path.name.startswith(STATIC_LAYERS):
            _lint_tense(path, text, warnings)
        if path.resolve() in indexed and not is_generated(text):
            _lint_archive_size(path, text, warnings)
        _lint_derived_number(path, text, errors)
    baseline = _load_dup_baseline(root)
    _lint_dup(root, errors, baseline)
    _lint_dup_prose(root, warnings, baseline)
    _lint_archive_dirs(root, warnings)
    for w in warnings:
        print(f"lint: 警告 {w}")
    for e in errors:
        print_err(f"lint: 错误 {e}")
    print(f"lint: 跨篇重复基线冻结 {len(baseline)} 条")
    print(f"lint: 扫描 {count} 篇，错误 {len(errors)}，警告 {len(warnings)}")
    return 1 if errors else 0


# ---------- 派生文件判定 / 通用扫描 ----------

def is_generated(text: str) -> bool:
    """前 40 行内（跳过代码块）出现 `<!-- generated-by:` 视为派生文件。"""
    in_fence = False
    for line in text.split("\n")[:40]:
        s = line.lstrip()
        if s.startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence and s.startswith("<!--") and GENERATED_ANY_RE.match(s):
            return True
    return False


def iter_repo_md(root: Path):
    """遍历 root 下全部 .md（跳过隐藏目录、依赖目录与其它仓库边界）。"""
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d for d in dirnames
            if d not in IGNORED_DIRS
            and not d.startswith(".")
            and not _is_foreign_repo(Path(dirpath) / d)
        ]
        for fn in sorted(filenames):
            if fn.endswith(".md"):
                yield Path(dirpath) / fn


def _read_utf8(path: Path) -> str:
    """读既有文档：保留原换行符，供改稿后原样写回。"""
    with open(path, "r", encoding="utf-8", newline="") as f:
        return f.read()


def _write_utf8(path: Path, text: str) -> None:
    """写 UTF-8：先写同目录临时文件再原子替换，避开被编辑器映射占用的句柄。

    替换失败时原文件保持原样（临时文件已清理），抛 `DocError` 带上路径与系统原因，
    由调用方决定停下来报告还是继续处理其余文件。
    """
    import tempfile
    path = Path(path)
    try:
        fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-doc-", suffix=".md")
    except OSError as e:
        raise DocError(f"{path}: 无法在目录内建临时文件：{e}") from e
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        for attempt in range(5):
            try:
                os.replace(tmp, path)
                return
            except OSError as e:
                if attempt == 4:
                    raise DocError(
                        f"{path}: 替换失败（文件可能被编辑器或杀毒软件占用，原文件未改动）：{e}"
                    ) from e
                time.sleep(0.2)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


# ---------- sync：include 由 H2 派生 ----------

def rewrite_frontmatter(text: str, fields_end: int, include, exclude) -> str:
    """替换文件头的 include / exclude 两个字段，正文与换行符保持原样。"""
    lines = text.split("\n")
    eol = "\r" if lines and lines[0].endswith("\r") else ""
    body = lines[fields_end + 1:]
    fm = render_frontmatter(include, exclude).split("\n")
    head = [ln + eol if eol and not ln.endswith("\r") else ln for ln in fm]
    return "\n".join(head + body)


MAX_INCLUDE = 10


def _bigrams(s: str) -> set:
    s = s.replace(" ", "")
    if len(s) < 2:
        return {s}
    return {s[i:i + 2] for i in range(len(s) - 1)}


def _similar_entry(a: str, b: str) -> bool:
    """两条 include 是否指同一分节：包含关系，或汉字二元组 Dice 系数 ≥ 0.75。

    不能用单字集合重合率：`版式数据流` 与 `控制数据流` 共享三个字却完全是两节。
    """
    a, b = a.strip(), b.strip()
    if a == b or a in b or b in a:
        return True
    ba, bb = _bigrams(a), _bigrams(b)
    if not ba or not bb:
        return False
    return 2 * len(ba & bb) / (len(ba) + len(bb)) >= 0.75


def cmd_sync(root: Path, prune: bool = False) -> int:
    """按正文 H2 候选补齐 include（exclude 保持人工）。派生文件跳过。

    只增不删：既有条目一律保留并维持原顺序，`MAX_INCLUDE` 只约束本次新增；
    正文里已无对应标题的既有条目照原样留下并列出，交人判断（`--prune` 时丢弃）。
    """
    indexes = find_indexes(root)
    if not indexes:
        print("sync: 树内没有任何 INDEX.md，无事可做")
        return 0
    changed, errors = 0, []
    for idx in indexes:
        for rel in scan_dir(idx.parent)[0]:
            p = idx.parent / rel
            try:
                text = read_doc_bytes(p).decode("utf-8")
                fields, fm_end = parse_front_matter(text)
            except DocError as e:
                errors.append(f"{p}: {e}")
                continue
            if fields is None or is_generated(text):
                continue
            cands = extract_h2_candidates(p)
            existing = list(fields["include"])
            stale = [it for it in existing if it not in cands]
            # 必须拷贝：直接别名会让下面的 append 同时改 existing，
            # 使 `new_include == existing` 恒真，sync 永远不补条目
            new_include = ([it for it in existing if it in cands] if prune
                           else list(existing))
            added, skipped = [], []
            for c in cands:
                if any(_similar_entry(c, it) for it in new_include):
                    continue
                if len(new_include) >= MAX_INCLUDE:
                    skipped.append(c)
                    continue
                new_include.append(c)
                added.append(c)
            if new_include == existing:
                if skipped:
                    print(f"sync:   {p} 已有 {len(new_include)} 条，"
                          f"余下 {len(skipped)} 个分节未收录（按规格该考虑拆篇）")
                continue
            new_text = rewrite_frontmatter(text, fm_end, new_include, fields["exclude"])
            try:
                _write_utf8(p, new_text)
            except DocError as e:
                errors.append(str(e))
                continue
            changed += 1
            print(f"sync: {p} include → {len(new_include)} 条")
            if added:
                print(f"sync:   新增：{'；'.join(added)}")
            if stale and not prune:
                print(f"sync:   保留无对应标题的条目：{'；'.join(stale)}")
            if skipped:
                print(f"sync:   超出 {MAX_INCLUDE} 条未收录：{'；'.join(skipped)}"
                      f"（按规格该考虑拆篇）")
    print(f"sync: 完成，重写 {changed} 个文件头")
    for e in errors:
        print_err(e)
    return 1 if errors else 0


# ---------- nav：哨兵块派生 ----------

def _first_h1(text: str):
    for line in text.split("\n"):
        m = H1_RE.match(line.rstrip("\r"))
        if m:
            return m.group(1).strip()
    return None


def _planning_status(text: str) -> str:
    in_fence = False
    for line in text.split("\n")[1:]:
        s = line.strip()
        if s.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not s:
            continue
        m = STATUS_LINE_RE.match(s)
        if m:
            return s
    return ""


def _latest_snapshot_section(text: str) -> str:
    latest = ""
    in_fence = False
    for line in text.split("\n"):
        s = line.rstrip("\r")
        if s.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = H2_RE.match(s)
        if m and DATE_RE.search(m.group(1)):
            latest = _clean_heading(m.group(1))
    return latest


def _short_status(text: str) -> str:
    """把状态行收成一句短摘要：去字段名、链接去壳、截到首个句号、限长。"""
    raw = _planning_status(text)
    if not raw:
        return ""
    s = re.sub(r"^\s*(状态|当前阶段)\s*[:：]\s*", "", raw)
    s = LINK_RE.sub(r"\1", s)
    s = s.split("。")[0].split("；")[0].strip()
    if len(s) > 40:
        s = s[:40] + "…"
    return s


def _nav_entries(nav_file: Path, kind: str):
    """按哨兵收集文档（规划 / 快照），返回条目行。

    层名后可加 `@<范围>`：`repo` 取仓库根，其它值按哨兵所在目录解析成相对路径
    （跨目录清单如全仓库待办索引用）；不带范围时取哨兵所在目录及其子目录。
    """
    scope = None
    if "@" in kind:
        kind, scope = kind.split("@", 1)
    if scope == "repo":
        base = _repo_root(nav_file)
    elif scope:
        base = (nav_file.parent / scope).resolve()
    else:
        base = nav_file.parent
    if not base.is_dir():
        return []
    rows = []
    for p in iter_repo_md(base):
        if kind == "规划" and not p.name.startswith(PLANNING_PREFIX):
            continue
        if kind == "快照" and not p.name.startswith("快照-"):
            continue
        rel_parts = p.relative_to(base).parts[:-1]
        if any((base.joinpath(*rel_parts[:i + 1]) / NO_INDEX).exists()
               for i in range(len(rel_parts))):
            continue
        try:
            text = _read_utf8(p)
        except UnicodeDecodeError:
            continue
        title = _first_h1(text)
        if not title:
            continue
        rel = Path(os.path.relpath(p, base)).as_posix()
        href = Path(os.path.relpath(p, nav_file.parent)).as_posix()
        if kind == "规划":
            status = _short_status(text)
            suffix = f" — 状态：{status}" if status else ""
        else:
            section = _latest_snapshot_section(text)
            suffix = f" — 最新：{section}" if section else ""
        rows.append((rel, f"- [{title}]({href}){suffix}"))
    rows.sort()
    return [row for _, row in rows]


def rewrite_nav_text(nav_file: Path, text: str):
    """重写文件内全部 nav 哨兵块，返回 (new_text, changed, problems)。"""
    lines = text.split("\n")
    out, problems = [], []
    changed = False
    i = 0
    while i < len(lines):
        raw = lines[i].rstrip("\r")
        m = NAV_OPEN_RE.match(raw)
        if not m:
            out.append(lines[i])
            i += 1
            continue
        kind = m.group(1)
        out.append(lines[i])
        i += 1
        body = []
        while i < len(lines) and not NAV_CLOSE_RE.match(lines[i].rstrip("\r")):
            body.append(lines[i].rstrip("\r"))
            i += 1
        if i >= len(lines):
            problems.append(f"{nav_file}: nav 块未闭合（缺 `<!-- /doc-management:nav -->`）")
            out.extend(body)
            break
        new_body = _nav_entries(nav_file, kind) or ["（暂无）"]
        if new_body != body:
            changed = True
        out.extend(new_body)
        out.append(lines[i])
        i += 1
    return "\n".join(out), changed, problems


def cmd_nav(root: Path) -> int:
    changed, problems = 0, []
    for md in iter_repo_md(root):
        try:
            text = _read_utf8(md)
        except UnicodeDecodeError as e:
            problems.append(f"{md}: {e}")
            continue
        if "doc-management:nav:" not in text:
            continue
        new_text, ch, probs = rewrite_nav_text(md, text)
        problems.extend(probs)
        if ch and new_text != text:
            try:
                _write_utf8(md, new_text)
            except DocError as e:
                problems.append(str(e))
                continue
            changed += 1
            print(f"nav: 重写 {md}")
    print(f"nav: 完成，重写 {changed} 个文件")
    for p in problems:
        print_err(p)
    return 1 if problems else 0


# ---------- rename / move / retire ----------

def _repo_root(path: Path) -> Path:
    cur = path.resolve()
    if cur.is_file() or not cur.exists():
        cur = cur.parent
    for cand in [cur, *cur.parents]:
        if (cand / ".git").exists():
            return cand
    return Path.cwd().resolve()


MD_LINK_TARGET_RE = re.compile(r"\]\(([^)]*)\)")


def _rewrite_link_targets(old: Path, new, repo: Path) -> int:
    """把全库解析后指向 old 的相对链接改指 new（按解析路径比对，容忍写法差异）。"""
    changed = 0
    old_abs = old.resolve()
    new_abs = new.resolve() if new is not None else None
    if new_abs is None:
        return 0
    for md in iter_repo_md(repo):
        try:
            text = _read_utf8(md)
        except UnicodeDecodeError:
            continue
        if "](" not in text:
            continue
        hits = []

        def _sub(m):
            raw = m.group(1)
            target, unparsed = _split_link_target(raw)
            if unparsed is not None or not target:
                return m.group(0)
            if ABSOLUTE_URL_RE.match(target) or target.startswith("#"):
                return m.group(0)
            path_part, sep, anchor = target.partition("#")
            if not path_part:
                return m.group(0)
            resolved = (md.parent / path_part.strip("<>")).resolve()
            if resolved != old_abs:
                return m.group(0)
            new_rel = Path(os.path.relpath(new_abs, md.parent)).as_posix()
            if " " in new_rel:
                new_rel = f"<{new_rel}>"
            hits.append(new_rel)
            return "](" + new_rel + sep + anchor + ")"

        new_text = MD_LINK_TARGET_RE.sub(_sub, text)
        if hits:
            try:
                _write_utf8(md, new_text)
            except DocError as e:
                print_err(str(e))
                continue
            changed += 1
    return changed


def _inbound_links(old: Path, repo: Path):
    hits = []
    old_abs = old.resolve()
    for md in iter_repo_md(repo):
        try:
            text = _read_utf8(md)
        except UnicodeDecodeError:
            continue
        for m in MD_LINK_TARGET_RE.finditer(text):
            target, unparsed = _split_link_target(m.group(1))
            if unparsed is not None or not target:
                continue
            if ABSOLUTE_URL_RE.match(target) or target.startswith("#"):
                continue
            path_part = target.partition("#")[0]
            if not path_part:
                continue
            if (md.parent / path_part.strip("<>")).resolve() == old_abs:
                hits.append(md)
                break
    return hits


def _rel(path: Path, repo: Path) -> str:
    """仓库相对路径（正斜杠）。变更史里用相对路径，否则同目录搬家会写成「A.md → A.md」。"""
    return Path(os.path.relpath(Path(path).resolve(), repo)).as_posix()


def _append_change_history(repo: Path, title: str, items, near=None) -> bool:
    """往「变更史-*」追加一节。

    仓库里可能有多个（如另一个子项目也有同篇），按与 `near` 的公共路径深度取最近的，
    避免把本项目的变更写进别人的变更史。
    """
    cands = [md for md in iter_repo_md(repo)
             if md.name.startswith("变更史-")]
    if not cands:
        return False
    if near is not None:
        near_parts = near.resolve().parts
        cands.sort(key=lambda md: -sum(
            1 for x, y in zip(md.resolve().parts, near_parts) if x == y))
    md = cands[0]
    text = _read_utf8(md).rstrip("\n")
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    block = [f"", f"## {stamp} {title}", ""]
    block.extend(f"- {it}" for it in items)
    try:
        _write_utf8(md, text + "\n" + "\n".join(block) + "\n")
    except DocError as e:
        print_err(str(e))
        return False
    return True


# git 失败时返回 (False, stderr)；调用方据此决定是中止还是降级继续
def _git(repo: Path, *args):
    # git 的路径输出是 UTF-8；按系统代码页解码会在中文路径上把读取线程打崩。
    proc = subprocess.run(
        ["git", *args], cwd=str(repo), capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )
    if proc.returncode != 0:
        return False, (proc.stderr or "").strip()
    return True, ""


def cmd_relocate(old_s: str, new_s: str, action: str) -> int:
    old, new = Path(old_s), Path(new_s)
    if not old.exists():
        print_err(f"{action}: 源路径不存在：{old_s}")
        return 2
    if new.exists():
        print_err(f"{action}: 目标已存在：{new_s}")
        return 2
    repo = _repo_root(old)
    try:
        new.parent.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        print_err(f"{action}: 无法创建目标目录 {new.parent}：{e}；未做任何改动")
        return 1
    moved, git_err = _git(repo, "mv", os.path.relpath(old, repo), os.path.relpath(new, repo))
    if not moved:
        if not old.exists():
            print_err(f"{action}: git mv 失败且源已不在 {old}：{git_err}；请人工核对")
            return 1
        try:
            old.replace(new)
        except OSError as e:
            # 移动本身失败：源仍在原处，没有半完成状态
            print_err(f"{action}: git mv 与直接移动都失败，源文件未移动：{e}")
            return 1
        print_err(f"{action}: git mv 不可用（{git_err}），已直接移动文件（历史不跟随）")
    if not new.exists():
        print_err(f"{action}: 移动后目标不存在 {new}：状态未知，请人工核对后再改链接")
        return 1
    rewritten = _rewrite_link_targets(old, new, repo)
    # 搬家不改内容：不跑 sync，它会按正文 H2 给全库补 include，越出「改名只改链接」
    if find_indexes(repo):
        _regenerate(repo, mode="update")
    cmd_nav(repo)
    logged = _append_change_history(repo, f"文档{action}：{_rel(old, repo)} → {_rel(new, repo)}",
                                    [f"`{_rel(old, repo)}` → `{_rel(new, repo)}`；"
                                     f"链接 {rewritten} 篇、索引与导航由脚本同步"],
                                    near=new)
    print(f"{action}: 完成，改写链接 {rewritten} 篇，"
          f"{'已追加变更史' if logged else '未找到变更史-*.md，跳过记录'}")
    return 0


def cmd_retire(path_s: str, into_s=None) -> int:
    target = Path(path_s)
    if not target.exists():
        print_err(f"retire: 路径不存在：{path_s}")
        return 2
    repo = _repo_root(target)
    into = Path(into_s) if into_s else None
    if into is not None and not into.exists():
        print_err(f"retire: 替代篇不存在：{into_s}")
        return 2
    inbound = _inbound_links(target, repo)
    rewritten = 0
    if into is not None:
        rewritten = _rewrite_link_targets(target, into, repo)
    removed, git_err = _git(repo, "rm", "-q", os.path.relpath(target, repo))
    if not removed:
        if not target.exists():
            pass  # 已经不在（可能刚被删），无事可做
        else:
            try:
                target.unlink()
            except OSError as e:
                print_err(f"retire: git rm 与直接删除都失败，文件仍在 {target}：{e}")
                return 1
            print_err(f"retire: git rm 不可用（{git_err}），已直接删除文件")
    if find_indexes(repo):
        _regenerate(repo, mode="update")
    cmd_nav(repo)
    items = [f"删除 `{target.as_posix()}`"]
    if into is not None:
        items.append(f"指向它的 {rewritten} 处链接改指 `{into.as_posix()}`")
    elif inbound:
        items.append(f"入链未自动改指（{len(inbound)} 篇），需人工确认替代篇："
                     + "、".join(p.name for p in inbound))
    logged = _append_change_history(repo, f"文档删除：{target.name}", items, near=target)
    if into is None and inbound:
        for p in inbound:
            print_err(f"retire: 入链待处理 {p}")
    print(f"retire: 完成，{'已追加变更史' if logged else '未找到变更史-*.md，跳过记录'}")
    return 0


# ---------- 跨篇重复 / 派生计数 ----------

def table_rows(text: str):
    """抽出正文中的表格行（≥3 列，规范化后达到长度阈值）。跳过代码块。"""
    rows = []
    for line in strip_fences(text).split("\n"):
        m = TABLE_ROW_RE.match(line.rstrip("\r"))
        if not m:
            continue
        cells = [c.strip() for c in m.group(1).split("|")]
        if len(cells) < DUP_MIN_CELLS:
            continue
        if all(set(c) <= set("-: ") for c in cells):
            continue
        norm = "|".join(cells)
        if len(norm) < DUP_MIN_LEN:
            continue
        if not (re.search(r"\d", norm) or "`" in norm):
            continue
        rows.append(norm)
    return rows


def collect_dup_rows(root: Path):
    """跨篇重复的表格行 → {规范化行: [文件]}（派生文件不计）。"""
    seen = {}
    for md in iter_markdown_files(root):
        try:
            text = read_doc_bytes(md).decode("utf-8")
        except (DocError, UnicodeDecodeError):
            continue
        if is_generated(text):
            continue
        for norm in set(table_rows(text)):
            seen.setdefault(norm, []).append(md)
    return {k: sorted(v) for k, v in seen.items() if len(set(v)) > 1}


INLINE_LINK_RE = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
INLINE_HTML_RE = re.compile(r"<[^>]+>")
PROSE_PUNCT_RE = re.compile(
    r"[\s\u3000，。；;：:！!？?、（）()\[\]【】\"'“”‘’…\-–—|*_~`#>]+"
)
PROSE_LIST_RE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")
PROSE_WORD_RE = re.compile(
    r"[^\s\u3000，。；：:！？、（）()\[\]【】\"'“”‘’…]+"
)
PROSE_FILE_EXT_RE = re.compile(
    r"\.(?:pdf|md|markdown|txt|py|ya?ml|json|csv|xlsx?|png|jpe?g|webp|bmp|"
    r"gif|svg|html?|rar|zip|tar|gz|ps1|bat|cmd|sh|toml|ini|cfg|log|bin|elf|hex|"
    r"map|o|a|so|dll|asset)(?![A-Za-z0-9])",
    re.IGNORECASE,
)
PROSE_META_RE = re.compile(
    r"^\s*(?:\*\*|__)?(?:依据|整理|资料链接|适用工程|适用项目|来源|原件|资料|路径)"
    r"(?:\*\*|__)?\s*[：:]"
)


def _looks_like_path_token(token: str) -> bool:
    if "/" in token or "\\" in token:
        return bool(re.search(r"[A-Za-z\u4e00-\u9fff]", token))
    return bool(PROSE_FILE_EXT_RE.search(token))


def _normalize_prose(text: str) -> str:
    text = INLINE_LINK_RE.sub(r"\1", text)
    text = INLINE_HTML_RE.sub("", text)

    def unpack_code(m):
        content = m.group(1)
        return " " if _looks_like_path_token(content) else content

    text = re.sub(r"`([^`]*)`", unpack_code, text)
    text = PROSE_WORD_RE.sub(
        lambda m: " " if _looks_like_path_token(m.group(0)) else m.group(0), text
    )
    return PROSE_PUNCT_RE.sub("", text).lower()


def prose_sentences(text: str):
    """抽出正文句子（跳过标题、表格、代码块、Front Matter 与 nav 哨兵块）。"""
    lines = text.split("\n")
    start = 0
    if lines and lines[0].rstrip("\r") == "---":
        for i in range(1, len(lines)):
            if lines[i].rstrip("\r") == "---":
                start = i + 1
                break
    out = []
    buf = []
    in_fence = False
    in_nav = False

    def flush():
        if not buf:
            return
        para = "".join(buf).strip()
        buf.clear()
        if not para or PROSE_META_RE.match(para):
            return
        for sent in re.split(r"(?<=[。；！？;!?])\s*", para):
            sent = sent.strip()
            if not sent or PROSE_META_RE.match(sent):
                continue
            norm = _normalize_prose(sent)
            if len(norm) >= DUP_PROSE_MIN_LEN:
                out.append((sent, norm))

    for raw in lines[start:]:
        s = raw.rstrip("\r").strip()
        if s.startswith("```"):
            flush()
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if NAV_OPEN_RE.match(s):
            flush()
            in_nav = True
            continue
        if NAV_CLOSE_RE.match(s):
            in_nav = False
            continue
        if in_nav:
            continue
        if not s:
            flush()
            continue
        if s.startswith(("#", "|", "<!--", "---")):
            flush()
            continue
        m = PROSE_LIST_RE.match(s)
        if m:
            flush()
            buf.append(s[m.end():])
            flush()
            continue
        buf.append(s)
    flush()
    return out


def collect_dup_prose(root: Path):
    """跨篇重复正文 → {基线键: (示例句, [文件])}（派生文件不计）。"""
    by_norm = {}
    displays = {}
    for md in iter_markdown_files(root):
        if md.name == INDEX_NAME:
            continue
        try:
            text = read_doc_bytes(md).decode("utf-8")
        except (DocError, UnicodeDecodeError):
            continue
        if is_generated(text):
            continue
        for sent, norm in prose_sentences(text):
            displays.setdefault(norm, sent)
            by_norm.setdefault(norm, set()).add(md)

    result = {}
    for norm, paths in by_norm.items():
        if len(paths) > 1:
            result[f"prose:{norm}"] = (displays[norm], sorted(paths))

    norms = list(by_norm)
    shingles = {
        norm: {norm[i:i + DUP_PROSE_K] for i in range(len(norm) - DUP_PROSE_K + 1)}
        for norm in norms
    }
    index = {}
    for i, norm in enumerate(norms):
        for sh in shingles[norm]:
            index.setdefault(sh, set()).add(i)
    pairs = set()
    for ids in index.values():
        if len(ids) < 2:
            continue
        ordered = sorted(ids)
        for a in range(len(ordered)):
            for b in range(a + 1, len(ordered)):
                pairs.add((ordered[a], ordered[b]))
    for i, j in sorted(pairs):
        na, nb = norms[i], norms[j]
        pa, pb = by_norm[na], by_norm[nb]
        if not any(p != q for p in pa for q in pb):
            continue
        denom = min(len(shingles[na]), len(shingles[nb]))
        if not denom or len(shingles[na] & shingles[nb]) / denom < DUP_PROSE_MIN_RATIO:
            continue
        key = "prose~" + "\x00".join(sorted((na, nb)))
        display = displays[na] if len(na) <= len(nb) else displays[nb]
        result[key] = (display, sorted(pa | pb))
    return result


def _dup_hash(norm: str) -> str:
    return hashlib.sha1(norm.encode("utf-8")).hexdigest()[:16]


def _load_dup_baseline(root: Path):
    bp = root / DUP_BASELINE
    if not bp.exists():
        return set()
    return {ln.strip() for ln in _read_utf8(bp).split("\n") if ln.strip()}


def cmd_dup_baseline(root: Path) -> int:
    rows = collect_dup_rows(root)
    prose = collect_dup_prose(root)
    bp = root / DUP_BASELINE
    hashes = sorted(
        {_dup_hash(k) for k in rows} | {_dup_hash(k) for k in prose}
    )
    if hashes:
        _write_utf8(bp, "\n".join(hashes) + "\n")
        print(
            f"dup-baseline: 冻结 {len(rows)} 条重复表格行、{len(prose)} 条重复正文 → {bp}"
        )
    else:
        if bp.exists():
            bp.unlink()
        print(f"dup-baseline: 当前无跨篇重复，清除基线 → {bp}")
    return 0


def _lint_dup(root: Path, errors: list, baseline: set) -> None:
    for norm, paths in sorted(collect_dup_rows(root).items()):
        if _dup_hash(norm) in baseline:
            continue
        where = "、".join(str(p) for p in paths)
        errors.append(
            f"表格行在多篇重复（派生事实复制，应只在派生数据篇陈述、其余只链）："
            f"{norm[:50]}… ← {where}"
        )


def _lint_dup_prose(root: Path, warnings: list, baseline: set) -> None:
    for key, (display, paths) in sorted(collect_dup_prose(root).items()):
        if _dup_hash(key) in baseline:
            continue
        where = "、".join(str(p) for p in paths)
        warnings.append(
            "正文在多篇重复（一个事实只有一个家，保留完整陈述的一篇，其余改链接）："
            f"{display[:50]}… ← {where}"
        )


def _lint_derived_number(path: Path, text: str, errors: list) -> None:
    if not path.name.startswith(COUNT_LAYERS) or is_generated(text):
        return
    in_fence = False
    for i, line in enumerate(text.split("\n"), 1):
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = COUNT_RE.search(line)
        if not m:
            continue
        errors.append(
            f"{path}:{i}: 现状层写了派生计数 {m.group(0)!r}"
            "（计数属于派生数据篇，本篇改链接）"
        )
        return


# ---------- 入口 ----------

def main(argv) -> int:
    if sys.version_info < (3, 9):
        print_err(f"需要 Python 3.9+；当前 {sys.version.split()[0]}")
        return 2
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    usage = (
        f"用法：{argv[0]} <prepare|initialize|update|validate|suggest|sync|lint|"
        f"dup-baseline|nav> <dir>\n"
        f"      {argv[0]} sync <dir> [--prune]\n"
        f"      {argv[0]} <rename|move> <old.md> <new.md>\n"
        f"      {argv[0]} retire <file.md> [--into <替代篇.md>]"
    )
    if len(argv) < 2:
        print_err(usage)
        return 2
    cmd = argv[1]
    if cmd in ("-h", "--help", "help"):
        print(HELP, end="")
        return 0
    args = argv[2:]

    if cmd in ("rename", "move"):
        if len(args) != 2:
            print_err(usage)
            return 2
        return cmd_relocate(args[0], args[1], action="改名" if cmd == "rename" else "搬家")

    if cmd == "retire":
        if not args:
            print_err(usage)
            return 2
        into = None
        if len(args) >= 3 and args[1] == "--into":
            into = args[2]
        elif len(args) != 1:
            print_err(usage)
            return 2
        return cmd_retire(args[0], into)

    if cmd == "sync":
        prune = "--prune" in args
        rest = [a for a in args if a != "--prune"]
        if len(rest) != 1:
            print_err(usage)
            return 2
        root = Path(rest[0])
        if not root.is_dir():
            print_err(f"目录不存在：{rest[0]}")
            return 2
        return cmd_sync(root, prune=prune)

    if len(args) != 1:
        print_err(usage)
        return 2
    dir_str = args[0]
    root = Path(dir_str)
    if not root.is_dir():
        print_err(f"目录不存在：{dir_str}")
        return 2
    handlers = {
        "prepare": cmd_prepare,
        "initialize": cmd_initialize,
        "update": cmd_update,
        "validate": cmd_validate,
        "suggest": cmd_suggest,
        "sync": cmd_sync,
        "nav": cmd_nav,
        "lint": cmd_lint,
        "dup-baseline": cmd_dup_baseline,
    }
    handler = handlers.get(cmd)
    if handler is None:
        print_err(f"未知子命令：{cmd}；跑 --help 看用法")
        return 2
    return handler(root)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
