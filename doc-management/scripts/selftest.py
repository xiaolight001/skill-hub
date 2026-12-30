"""index_docs.py 自测：每个用例组在独立临时 git 仓库里跑，同时断言退出码与输出。

用法（任意目录）：python selftest.py
覆盖：sync 只增不删与幂等、nav 哨兵、rename / move 的链接改写与变更史、
retire、跨篇重复表格行 / 正文与派生计数 lint、dup-baseline、规划状态行与
时态纠错词检查、派生文件跳过、归档区与阈值提示、遍历边界、命令退出码契约。
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().with_name("index_docs.py")
RESULTS = []
TEMP_ROOTS = []
# 子进程必须有界：`git mv` 等输入或死锁时要报失败，而不是挂到 CI 的 job 预算耗尽
RUN_TIMEOUT = 120


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))


def run(*args):
    try:
        p = subprocess.run(
            [sys.executable, str(SCRIPT), *map(str, args)],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=RUN_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return -1, f"超时 {RUN_TIMEOUT}s：{tuple(map(str, args))}"
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def check_run(name, args, code=0, has=(), hasnt=()):
    """跑一条命令，把退出码与输出一并纳入断言；返回输出供进一步检查文件。"""
    if isinstance(has, str):
        has = (has,)
    if isinstance(hasnt, str):
        hasnt = (hasnt,)
    rc, out = run(*args)
    ok = rc == code and all(s in out for s in has)
    if ok and hasnt:
        ok = not any(s in out for s in hasnt)
    check(name, ok, f"rc={rc} 期望 {code} | {out.strip()[:240]}")
    return out


def git(root, *args):
    """git 失败即抛：环境没配好不该伪装成某条断言失败。"""
    try:
        p = subprocess.run(["git", *args], cwd=root, capture_output=True,
                           timeout=RUN_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"git {' '.join(args)} 超时 {RUN_TIMEOUT}s")
    if p.returncode != 0:
        err = (p.stderr or b"").decode("utf-8", "replace").strip()
        raise RuntimeError(f"git {' '.join(args)} 失败：{err}")


def fm(include):
    lines = ["---", "include:"]
    lines += [f"  - {i}" for i in include]
    lines += ["exclude:", "  - 其他", "---", ""]
    return "\n".join(lines)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def include_items(text):
    """只取 Front Matter 里 include 段的条目；数 `  - ` 会把 exclude 条目也数进来。"""
    items, in_include = [], False
    for line in text.split("\n"):
        if line.startswith("include:"):
            in_include = True
            continue
        if in_include:
            if line.startswith("  - "):
                items.append(line[4:])
            elif line.strip():
                in_include = False
    return items


def docs_tree():
    """一组一个临时仓库：组间不共享状态，单组失败也不会污染后续断言。"""
    root = Path(tempfile.mkdtemp(prefix="dm-selftest-"))
    TEMP_ROOTS.append(root)
    git(root, "init", "-q")
    git(root, "config", "user.email", "selftest@example.invalid")
    git(root, "config", "user.name", "selftest")
    docs = root / "docs"
    write(docs / "INDEX.md", "# 索引\n")
    return root, docs


# ---------- sync ----------

def case_sync():
    _, docs = docs_tree()
    a = docs / "架构-甲.md"
    write(a, fm(["控制数据流"])
          + "# 架构 甲\n\n## 控制数据流\n\n正文。\n\n## 版式数据流\n\n正文。\n")
    check_run("sync 成功退出", ["sync", docs], 0)
    text = a.read_text(encoding="utf-8")
    check("sync 近似判定不误删",
          "控制数据流" in text and "版式数据流" in text, text[:200])
    # 只数 `  - ` 会把 fm() 的 exclude 条目也算进来，必须按 include 段落数
    check("sync 补入新分节", include_items(text) == ["控制数据流", "版式数据流"],
          include_items(text))

    b = docs / "参考-乙.md"
    write(b, fm([f"条目{i}" for i in range(9)]) + "# 参考 乙\n\n"
          + "".join(f"## 条目{i}\n\n正文。\n" for i in range(9))
          + "".join(f"## 新分节{i}\n\n正文。\n" for i in range(5)))
    check_run("sync 报出未收录分节", ["sync", docs], 0, has="未收录")
    check("sync 超上限保留既有 9 条只补 1 条",
          include_items(b.read_text(encoding="utf-8")) == [f"条目{i}" for i in range(9)] + ["新分节0"],
          include_items(b.read_text(encoding="utf-8")))
    check_run("sync 幂等", ["sync", docs], 0, has="重写 0 个文件头")


# ---------- nav ----------

def case_nav():
    _, docs = docs_tree()
    write(docs / "规划-丙.md", fm(["做这个"])
          + "# 规划 丙\n\n状态：进行中，做到一半\n\n## 做这个\n\n正文。\n")
    todo = docs / "待办清单.md"
    write(todo, fm(["规划条目"])
          + "# 待办\n\n<!-- doc-management:nav:规划@. -->\n"
            "<!-- /doc-management:nav -->\n")
    check_run("nav 成功退出", ["nav", docs], 0)
    tnav = todo.read_text(encoding="utf-8")
    check("nav 填出规划条目与状态",
          "规划-丙" in tnav and "进行中" in tnav, tnav[-260:])


# ---------- rename / move / retire ----------

def case_relocate():
    root, docs = docs_tree()
    plan = docs / "规划-丙.md"
    write(plan, fm(["做这个"]) + "# 规划 丙\n\n状态：进行中\n\n## 做这个\n\n正文。\n")
    hist = docs / "变更史-文档结构.md"
    write(hist, fm(["篇目增删"]) + "# 文档结构变更\n")
    other_hist = root / "other" / "变更史-文档结构.md"
    write(other_hist, fm(["篇目增删"]) + "# 文档结构变更\n")
    write(docs / "指南-丁.md", fm(["引用"]) + "# 指南 丁\n\n见 [丙](./规划-丙.md)。\n")
    # 旁观篇：正文有 include 里没有的 H2，搬家用例不应动它的 Front Matter
    bystander = docs / "参考-戊.md"
    bystander_before = fm(["仅此一条"]) + "# 参考 戊\n\n## 未收入的分节\n\n正文。\n"
    write(bystander, bystander_before)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "init")

    check_run("rename 成功退出",
              ["rename", plan, docs / "规划-丙改名.md"], 0, has="已追加变更史")
    check("rename 改指向链接",
          "规划-丙改名.md" in (docs / "指南-丁.md").read_text(encoding="utf-8"),
          (docs / "指南-丁.md").read_text(encoding="utf-8")[-80:])
    check("rename 追加变更史", "文档改名" in hist.read_text(encoding="utf-8"))
    check("变更史不写进别的项目的同名篇",
          "文档改名" not in other_hist.read_text(encoding="utf-8"))

    check_run("move 成功退出",
              ["move", docs / "规划-丙改名.md", docs / "子" / "规划-丙改名.md"], 0)
    check("move 改指向链接",
          "子/规划-丙改名.md" in (docs / "指南-丁.md").read_text(encoding="utf-8"),
          (docs / "指南-丁.md").read_text(encoding="utf-8")[-80:])
    check("move 不改旁观篇的 Front Matter",
          bystander.read_text(encoding="utf-8") == bystander_before,
          bystander.read_text(encoding="utf-8")[:120])
    # 变更史标题用仓库相对路径：只写文件名的话，搬进同级子目录会变成「A.md → A.md」
    check("变更史标题写仓库相对路径",
          "文档搬家：docs/规划-丙改名.md → docs/子/规划-丙改名.md"
          in hist.read_text(encoding="utf-8"),
          hist.read_text(encoding="utf-8")[-160:])

    check_run("retire 成功退出",
              ["retire", docs / "子" / "规划-丙改名.md", "--into", docs / "指南-丁.md"], 0)
    check("retire 删除文件", not (docs / "子" / "规划-丙改名.md").exists())
    check("retire 追加变更史", "文档删除" in hist.read_text(encoding="utf-8"))


# ---------- lint：跨篇重复与派生计数 ----------

def case_dup():
    _, docs = docs_tree()
    row = ("| 部署 | 场景 | 说明 |\n|:--|:--|:--|\n"
           "| **实验室部署** | 多车课堂教学 | 12 辆 |\n")
    write(docs / "架构-戊.md", fm(["总览"]) + "# 架构 戊\n\n" + row)
    write(docs / "架构-己.md", fm(["总览"]) + "# 架构 己\n\n" + row)
    check_run("lint 抓到跨篇重复表格行",
              ["lint", docs], 1, has="表格行在多篇重复")

    write(docs / "参考-庚.md", fm(["计数"]) + "# 参考 庚\n\n共 94 器件、386 引脚。\n")
    check_run("lint 抓到现状篇派生计数", ["lint", docs], 1, has=("派生", "94"))

    write(docs / "参考-辛.md", fm(["计数"]) + "# 参考 辛\n\n这一轮让位 33 只器件。\n")
    check_run("lint 抓到带量词派生计数",
              ["lint", docs], 1, has=("33 只器件",))

    check_run("dup-baseline 成功退出", ["dup-baseline", docs], 0)
    check_run("dup-baseline 冻结后不再报重复行",
              ["lint", docs], 1, hasnt="表格行在多篇重复")


# ---------- lint：误报与阈值 ----------

def case_tense():
    _, docs = docs_tree()
    write(docs / "参考-辛.md", fm(["流水号"]) + "# 参考 辛\n\n"
          "- 网表见 [副板_2026-12-02.txt](./副板_2026-12-02.txt)，"
          "字段 `2026-11-09` 只是示例。\n")
    write(docs / "副板_2026-12-02.txt", "网表\n")
    check_run("时态线索跳过文件名与代码", ["lint", docs], 0, hasnt="参考-辛")

    write(docs / "参考-癸.md", fm(["正文"]) + "# 参考 癸\n\n"
          "该压降的定因为临时杜邦线电阻过大。\n")
    write(docs / "参考-子.md", fm(["正文"]) + "# 参考 子\n\n"
          "V1.2 的公针 U13 已删除，后续版本保持同样布局。\n")
    check_run("时态线索抓到纠错叙事词", ["lint", docs], 0,
              has=("参考-癸", "现状层出现日期或进度词"), hasnt="参考-子")


def case_planning_status():
    _, docs = docs_tree()
    write(docs / "规划-长.md", fm(["待办"]) + "# 规划 长\n\n"
          "状态：2026-12-15 12:00 +08，当前阶段为" + "甲" * 190 + "\n\n## 待办\n\n正文。\n")
    write(docs / "规划-史.md", fm(["待办"]) + "# 规划 史\n\n"
          "状态：2026-12-15 12:00 +08，当前阶段为 Bootloader 验收完成。\n")
    write(docs / "规划-时.md", fm(["待办"]) + "# 规划 时\n\n"
          "状态：当前阶段为接线，无时刻。\n")
    out = check_run("lint 抓到规划状态行过长", ["lint", docs], 0,
                    has=("规划状态行 2", "上限 200"))
    check("lint 抓到规划状态行历史叙述",
          "规划状态行含完成 / 历史叙述" in out and "验收完成" in out, out[:300])
    check("lint 抓到规划状态行缺时刻",
          "规划状态行缺时刻" in out and "规划-时.md" in out, out[:400])


def case_prose_dup():
    _, docs = docs_tree()
    write(docs / "参考-甲.md", fm(["正文"]) + "# 参考 甲\n\n"
          "临时测试用杜邦线电阻过大导致主控 3.3 V 压降，换用正式连接线束后该问题消失。\n")
    write(docs / "参考-乙.md", fm(["正文"]) + "# 参考 乙\n\n"
          "临时测试用杜邦线电阻过大导致主控 3.3 V 压降，换用正式线束后该问题消失。\n")
    check_run("lint 抓到高度相似跨篇正文", ["lint", docs], 0,
              has="正文在多篇重复")

    check_run("dup-baseline 冻结正文重复", ["dup-baseline", docs], 0,
              has="重复正文")
    baseline = docs / ".docdup-baseline"
    check("dup-baseline 写出当前重复哈希",
          len(baseline.read_text(encoding="utf-8").splitlines()) == 1,
          baseline.read_text(encoding="utf-8")[:200])
    check_run("dup-baseline 冻结后不再报正文重复并显示冻结数",
              ["lint", docs], 0, has="冻结 1 条", hasnt="正文在多篇重复")

    (docs / "参考-乙.md").unlink()
    check_run("dup-baseline 按当前重复重写并清除空基线",
              ["dup-baseline", docs], 0, has="清除基线")
    check("无重复后基线文件被移除", not baseline.exists())
    check_run("基线移除后 lint 冻结 0 条",
              ["lint", docs], 0, has="冻结 0 条")


def case_prose_noise():
    _, docs = docs_tree()
    meta = ("依据：`官方资料/STM32F407_datasheet.pdf`（ST DS5319）；"
            "厂商文档站 `docs.example.com` 当前返回 ICP 备案不可用页，"
            "本文取自厂商文档仓库 `github.com/example/docs`，提交 `abc1234`。\n")
    write(docs / "参考-甲.md", fm(["依据"]) + "# 参考 甲\n\n" + meta)
    write(docs / "参考-乙.md", fm(["依据"]) + "# 参考 乙\n\n" + meta)
    write(docs / "参考-丙.md", fm(["工程"]) + "# 参考 丙\n\n"
          "适用工程：`firmware/v2x-bot-main/components/display`。\n\n"
          "驱动在 `firmware/v2x-bot-main/components/display`。\n")
    write(docs / "参考-丁.md", fm(["工程"]) + "# 参考 丁\n\n"
          "适用工程：`firmware/v2x-bot-main/components/display`。\n\n"
          "驱动在 `firmware/v2x-bot-main/components/display`。\n")
    check_run("元数据整段、适用工程与路径行不报正文重复",
              ["lint", docs], 0, hasnt="正文在多篇重复")


def case_readme():
    _, docs = docs_tree()
    write(docs / "README.md", "# 目录入口\n\n"
          + "".join(f"- [甲{i}](./参考-甲{i}.md)：说明\n" for i in range(4)))
    for i in range(4):
        write(docs / f"参考-甲{i}.md", fm(["正文"]) + f"# 参考 甲{i}\n\n正文。\n")
    check_run("lint 抓到 README 手写清单",
              ["lint", docs], 0, has=("README", "列表项"))
    write(docs / "README.md", "# 目录入口\n\n"
          "先读 [参考 甲0](./参考-甲0.md)，再读 [参考 甲1](./参考-甲1.md)。\n")
    check_run("README 一段话阅读顺序不报", ["lint", docs], 0, hasnt="README")

    write(docs / "README.md", "# 目录入口\n\n"
          "| 目录 | 说明 |\n| --- | --- |\n"
          + "".join(f"| [参考 甲{i}](./参考-甲{i}.md) | 说明 |\n" for i in range(4)))
    check_run("lint 抓到 README 表格型手写清单",
              ["lint", docs], 0, has=("README", "表格行"))


def case_headings():
    _, docs = docs_tree()
    write(docs / "参考-平.md", fm(["正文"]) + "# 参考 平\n\n"
          "## 一\n\n正文。\n\n## 二\n\n正文。\n")
    check_run("正常标题层级不报", ["lint", docs], 0, hasnt="标题")
    write(docs / "参考-双.md", fm(["正文"]) + "# 参考 双\n\n"
          "# 又一个一级标题\n\n正文。\n")
    write(docs / "参考-跳.md", fm(["正文"]) + "# 参考 跳\n\n"
          "### 跳过二级\n\n正文。\n")
    out = check_run("lint 抓到多 H1 与标题跳级", ["lint", docs], 0,
                    has=("参考-双.md", "多个一级标题", "参考-跳.md", "标题层级"))
    check("跳级提示指出 H1 到 H3", "H1 跳到 H3" in out, out[:400])


def case_index_width():
    _, docs = docs_tree()
    wide = docs / "宽条目"
    write(wide / "参考-壬.md",
          fm([f"第{i}号条目名称与说明文字" for i in range(10)]) + "# 参考 壬\n\n正文。\n")
    write(wide / "INDEX.md", "<!-- generated-by: doc-management -->\n\n# 文档目录索引\n")
    check_run("update 成功退出", ["update", docs], 0)
    check_run("lint 抓到索引行过宽", ["lint", docs], 0, has="索引行")


def case_derived_skip():
    _, docs = docs_tree()
    gen = docs / "参考-导出表.md"
    write(gen, "---\ninclude:\n  - 计数\nexclude:\n  - 判断\n---\n"
               "<!-- generated-by: some-exporter -->\n\n# 参考 导出表\n\n## 计数\n")
    before = gen.read_text(encoding="utf-8")
    check_run("sync 在有派生文件的树里成功退出", ["sync", docs], 0)
    check("sync 跳过派生文件", gen.read_text(encoding="utf-8") == before)


# ---------- 遍历边界 ----------

def case_traversal():
    root, docs = docs_tree()
    third = docs / "third-party"
    # 小写 index.md 是普通文档（不是启用标记），因此照常要 Front Matter
    write(third / "index.md", fm(["示例"]) + "# 第三方索引\n\n## 示例\n")
    write(third / "guide.md", fm(["示例"]) + "# 指南\n\n## 示例\n")
    nested = root / "another-repo"
    (nested / ".git").mkdir(parents=True, exist_ok=True)
    write(nested / "note.md", "# 笔记\n\n正文。\n")
    out = check_run("update 从仓库根成功退出", ["update", root], 0)
    index_text = (docs / "INDEX.md").read_text(encoding="utf-8")
    check("小写 index.md 不被当成文档分区",
          "third-party/guide.md" in index_text
          and "third-party/INDEX.md" not in index_text, index_text[-300:])
    check("不穿越到别的仓库",
          "another-repo" not in out and "note.md" not in out, out.strip()[:240])


# ---------- 归档 ----------

def case_archive():
    _, docs = docs_tree()
    arch = docs / "archived"
    write(arch / "变更史-旧窗口.md",
          fm(["版本变更记录"]) + "# 旧窗口\n\n## 一节\n\n正文。\n")
    check_run("lint 抓到归档目录缺 .no-index",
              ["lint", docs], 0, has="归档目录缺少")

    write(arch / ".no-index", "")
    check_run("补标记后 update 成功退出", ["update", docs], 0)
    index_text = (docs / "INDEX.md").read_text(encoding="utf-8")
    check("归档区不进索引",
          "变更史-旧窗口.md" not in index_text, index_text[-300:])
    check_run("归档区不被 lint 扫描",
              ["lint", docs], 0, hasnt=("归档目录缺少", "变更史-旧窗口"))

    write(docs / "变更史-大篇.md", fm(["版本变更记录"]) + "# 变更记录\n\n"
          + "".join(f"## 第{i}条\n\n正文。\n" for i in range(26)))
    write(docs / "架构-宽.md", fm(["总览"]) + "# 架构 宽\n\n"
          + "".join(f"## 节{i}\n\n正文。\n" for i in range(26)))
    out = check_run("lint 提示只追加层归档",
                    ["lint", docs], 0, has=("变更史-大篇", "archived/"))
    check("现状层不按归档阈值提示", "架构-宽" not in out, out.strip()[:300])


# ---------- 退出码契约 ----------

def case_exit_codes():
    root, docs = docs_tree()
    check_run("未知子命令退出 2", ["bogus", docs], 2, has="未知子命令")
    check_run("目录不存在退出 2", ["update", root / "缺"], 2, has="目录不存在")
    check_run("rename 源不存在退出 2",
              ["rename", docs / "缺.md", docs / "新.md"], 2, has="源路径不存在")
    check_run("无参数退出 2", [], 2, has="用法")

    empty = root / "empty"
    empty.mkdir()
    check_run("无 INDEX.md 时 prepare 退出 1",
              ["prepare", empty], 1, has="没有任何 INDEX.md")
    check_run("无 INDEX.md 时 initialize 退出 1",
              ["initialize", empty], 1, has="没有任何 INDEX.md")
    check_run("无 INDEX.md 时 update 退出 0", ["update", empty], 0, has="无事可做")
    check_run("无 INDEX.md 时 validate 退出 0", ["validate", empty], 0, has="无事可做")
    check_run("无 INDEX.md 时 sync 退出 0", ["sync", empty], 0, has="无事可做")

    write(docs / "参考-缺头.md", "# 参考 缺头\n\n正文。\n")
    check_run("缺 Front Matter 时 validate 退出 1", ["validate", docs], 1)


# ---------- 写失败 ----------

def case_write_failure():
    _, docs = docs_tree()
    hit = docs / "参考-占用.md"
    write(hit, fm(["旧条目"]) + "# 参考 占用\n\n## 新分节\n\n正文。\n")
    original = hit.read_text(encoding="utf-8")
    # 目标路径被独占锁定时（Windows 上编辑器 / 杀毒软件的典型状态），
    # sync 必须报错退出 1 且原文件保持原样，不能静默跳过或写一半
    import os
    fd = os.open(hit, os.O_RDWR)
    try:
        rc, out = run("sync", docs)
    finally:
        os.close(fd)
    check("写失败时 sync 退出 1", rc == 1, f"rc={rc} | {out.strip()[:240]}")
    check("写失败时原文件不变", hit.read_text(encoding="utf-8") == original,
          hit.read_text(encoding="utf-8")[:200])


def _rmtree(path):
    """Windows 上 git 对象是只读的，直接 rmtree 会报 WinError 5；先清只读位再重试。"""
    import os
    import stat

    def on_error(func, target, _exc):
        try:
            os.chmod(target, stat.S_IWRITE)
            func(target)
        except OSError:
            pass

    shutil.rmtree(path, onerror=on_error)


def cleanup():
    failed = []
    for root in TEMP_ROOTS:
        _rmtree(root)
        if root.exists():
            failed.append(str(root))
    check("临时目录清理干净", not failed, "；".join(failed))


def main():
    groups = [
        ("sync", case_sync),
        ("nav", case_nav),
        ("rename / move / retire", case_relocate),
        ("跨篇重复与派生计数", case_dup),
        ("跨篇重复正文", case_prose_dup),
        ("跨篇重复降噪", case_prose_noise),
        ("规划状态行", case_planning_status),
        ("时态误报", case_tense),
        ("标题层级", case_headings),
        ("README 手写清单", case_readme),
        ("索引行过宽", case_index_width),
        ("派生文件跳过", case_derived_skip),
        ("遍历边界", case_traversal),
        ("归档", case_archive),
        ("退出码契约", case_exit_codes),
        ("写失败", case_write_failure),
    ]
    for label, fn in groups:
        try:
            fn()
        except Exception as e:  # 一组炸掉不拖垮其余组，但要报出是哪一组
            check(f"用例组「{label}」未跑完", False, f"{type(e).__name__}: {e}")
    cleanup()

    failed = [r for r in RESULTS if not r[1]]
    for name, ok, detail in RESULTS:
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  <- {detail}"))
    print(f"selftest: {len(RESULTS) - len(failed)}/{len(RESULTS)} 通过")
    return 1 if failed else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    sys.exit(main())
