#!/usr/bin/env python3
"""enet_view.py — 从嘉立创 EDA JSON 网表 .enet 生成 AI 检查视图并校验。

单一权威源 = 嘉立创 EDA 导出的 JSON 网表 .enet（components[].pinInfoMap 提供
每脚 name/net；props 提供型号/封装/值）。本脚本独立生成紧凑视图文件（不依赖
.tel），供 AI 检查原理图。视图为 .txt 纯文本，含头部注释 + 三段：

  # 注释     来源 .enet、器件/引脚/网络计数、缺号提示、勿手改提示（check 忽略）
  $DEVICES   按（型号|封装|值）分组合并：主行 位号列表 | 型号 | 封装 | 值，
             续行 脚号=引脚名（同型号共享，每行 5 个；网络见 $NETS）
  $NETS      网络 -> 节点（由 pinInfoMap 反推，按位号排序）
  $DESC      器件参数表：型号 | 描述（全量 Description，排序同 $DEVICES）

用法:
  python vendor/skills-hub/hw-netlist-view/scripts/enet_view.py build <enet> [--out FILE]
  python vendor/skills-hub/hw-netlist-view/scripts/enet_view.py check <view> [enet]

$DEVICES 续行默认含未接引脚（标 NC）。
check 若给 enet，则从 .enet 重生成视图并逐段比对（$DEVICES/$NETS/$DESC），
拦截视图过期（含型号/封装/值/描述变化），并输出变更概览。
"""

import argparse
import json
import re
import sys
from pathlib import Path


def utf8_stdio():
    """终端按 UTF-8 读。Windows 控制台默认代码页是 GBK，先改成 65001 再让标准输出用 UTF-8。"""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.kernel32.SetConsoleOutputCP(65001)
            ctypes.windll.kernel32.SetConsoleCP(65001)
        except Exception:
            pass
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def die(msg):
    raise SystemExit(f"错误: {msg}")


def load_enet(enet_path):
    """读 .enet，返回 (devices, allpins)。devices: des -> (型号,封装,值,描述)；allpins: ref.pin -> (引脚名,网络)。"""
    try:
        data = json.loads(Path(enet_path).read_text(encoding="utf-8"))
    except Exception as e:
        die(f"无法解析 .enet({enet_path}): {e}")
    devices, allpins = {}, {}

    def text(value):
        return "" if value is None else str(value).strip()

    for cid, comp in data.get("components", {}).items():
        pr = comp.get("props", {})
        des = text(pr.get("Designator"))
        if not des:
            continue
        mp = text(pr.get("Manufacturer Part")) or text(pr.get("DeviceName")) or text(pr.get("Name"))
        if mp == "{Value}":
            mp = ""
        fp = text(pr.get("FootprintName")) or text(pr.get("Supplier Footprint"))
        val = text(pr.get("Value"))
        if val == "{Value}":
            val = ""
        desc = text(pr.get("Description"))
        devices[des] = (mp, fp, val, desc)
        for num, pin in comp.get("pinInfoMap", {}).items():
            name = pin.get("name", "")
            net = pin.get("net", "")
            allpins[f"{des}.{num}"] = (name, net)
    return devices, allpins


def natkey(ref):
    """位号自然排序键：字母前缀 + 数字数值，如 C10 排在 C2 后。"""
    m = re.match(r"([A-Za-z]+)(\d+)", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)


def pin_key(num):
    """脚号排序：纯数字按数值，Type-C 的 A6、A1B12 等按原文。"""
    s = str(num)
    if s.isdigit():
        return (0, int(s), "")
    return (1, 0, s)


def pin_sort_key(ref):
    des, num = ref.rsplit(".", 1)  # 位号本身可含 '.'（如测试点 +3.3V），脚号不含 '.'
    return (natkey(des), pin_key(num))


def build_net_map(allpins):
    """从 pinInfoMap 反推 网络 -> 节点列表（已连接引脚，按位号排序）。"""
    nets = {}
    for ref, (name, net) in allpins.items():
        if net:
            nets.setdefault(net, []).append(ref)
    for net in nets:
        nets[net].sort(key=pin_sort_key)
    return nets


def format_devices(devices, allpins):
    """按（型号|封装|值）分组合并：主行 位号|型号|封装|值，续行 脚号=引脚名（含未接脚标 NC，每行5个）。

    已连接脚的库名不一致则失败。同型号里哪些脚悬空可以不同（如电机座与 TOF 座），按悬空模式拆成多组。
    无引脚器件（尺寸参考件、无引脚的封装占位等）只有主行、没有续行，也不参与组内脚号一致性校验。
    """
    lib_names, labels = {}, {}
    for ref, (name, net) in allpins.items():
        des, num = ref.rsplit(".", 1)
        lib_names.setdefault(des, {})[num] = name
        labels.setdefault(des, {})[num] = name if net else "NC"
    groups = {}
    for des in devices:
        key = f"{devices[des][0]} | {devices[des][1]} | {devices[des][2]}".rstrip(" |")
        groups.setdefault(key, []).append(des)
    order = [(k, sorted(refs, key=natkey)) for k, refs in groups.items()]
    order.sort(key=lambda x: natkey(x[1][0]))
    lines = ["$DEVICES"]
    blocks = []
    for key, dess in order:
        pinned = [d for d in dess if lib_names.get(d)]
        if pinned:
            base_lib = lib_names[pinned[0]]
            for d in pinned[1:]:
                other = lib_names[d]
                if set(base_lib) != set(other):
                    die(f"$DEVICES 组内脚号不一致: {pinned[0]} vs {d}")
                for num, nm in other.items():
                    left_open = labels[pinned[0]].get(num) == "NC"
                    right_open = labels[d].get(num) == "NC"
                    if not left_open and not right_open and base_lib.get(num) != nm:
                        die(f"$DEVICES 组内引脚名不一致: {d}.{num}={nm} != {pinned[0]}.{num}={base_lib.get(num)}")
        buckets = {}
        for d in dess:
            sig = tuple(sorted(labels.get(d, {}).items()))
            buckets.setdefault(sig, []).append(d)
        for refs in buckets.values():
            refs = sorted(refs, key=natkey)
            blocks.append((natkey(refs[0]), key, refs, labels.get(refs[0], {})))
    blocks.sort(key=lambda b: b[0])
    for _, key, refs, table in blocks:
        lines.append(f"{' '.join(refs)} | {key}")
        items = [f"{num}={table[num]}" for num in sorted(table, key=pin_key)]
        for i in range(0, len(items), 5):
            lines.append("    " + "  ".join(items[i:i + 5]))
    return "\n".join(lines)


def format_nets(nets):
    lines = ["$NETS"]
    for net in sorted(nets, key=str.lower):
        lines.append(f"'{net}' ; " + " ".join(nets[net]))
    return "\n".join(lines)


def format_desc(devices):
    """$DESC 段：每行 型号 | 描述（全量 Description），排序同 $DEVICES 分组（组按最小位号）；无描述器件不列。"""
    groups = {}
    for des in devices:
        mp, fp, val, desc = devices[des]
        if not desc:
            continue
        key = f"{mp} | {fp} | {val}".rstrip(" |")
        groups.setdefault(key, []).append(des)
    order = [(k, sorted(refs, key=natkey)) for k, refs in groups.items()]
    order.sort(key=lambda x: natkey(x[1][0]))
    lines = ["$DESC"]
    for key, dess in order:
        mp, fp, val, desc = devices[dess[0]]
        lines.append(f"{mp} | {desc}")
    return "\n".join(lines)


def designator_gaps(devices):
    """按位号前缀统计 1..最大值 之间的缺号，如 D2、USBC1、hole2。"""
    groups = {}
    for des in devices:
        m = re.fullmatch(r"([A-Za-z]+)(\d+)", des)
        if m:
            groups.setdefault(m.group(1), set()).add(int(m.group(2)))
    gaps = []
    for prefix in sorted(groups, key=str.lower):
        missing = [n for n in range(1, max(groups[prefix]) + 1) if n not in groups[prefix]]
        if missing:
            gaps.append(f"{prefix} 缺 {','.join(str(n) for n in missing)}")
    return gaps


def build_view(devices, allpins, source_name):
    nets = build_net_map(allpins)
    nc = sum(1 for _, net in allpins.values() if not net)
    gaps = designator_gaps(devices)
    header_lines = [
        f"# hw-netlist-view 视图 — 由 enet_view.py 生成，勿手改；来源 {source_name}",
        f"# 器件 {len(devices)} | 已连接引脚 {sum(1 for _, net in allpins.values() if net)} | 网络 {len(nets)} | 未接(NC) {nc}",
    ]
    if gaps:
        header_lines.append("# 位号缺号: " + "；".join(gaps))
    sections = ["\n".join(header_lines), format_devices(devices, allpins), format_nets(nets)]
    desc = format_desc(devices)
    if desc:
        sections.append(desc)
    return "\n\n".join(sections) + "\n", nets, nc, gaps


def cmd_build(args):
    devices, allpins = load_enet(args.enet)
    view, nets, nc, gaps = build_view(devices, allpins, Path(args.enet).name)
    out = Path(args.out) if args.out else Path(args.enet).with_suffix(".txt")
    out.write_text(view, encoding="utf-8")
    print(f"器件数       : {len(devices)}")
    print(f"已连接引脚   : {sum(1 for n, net in allpins.values() if net)}")
    print(f"网络数       : {len(nets)}")
    print(f"未接引脚(NC) : {nc}（已含入视图）")
    if gaps:
        print(f"位号缺号     : {'；'.join(gaps)}（已写入视图头部）")
    print(f"已写入: {out}")


def parse_view_nets(seg_nets):
    """从 $NETS 段文本解析 {网络名: set(引脚)}，处理 ',' 续行。"""
    nets, cur = {}, None
    for line in seg_nets.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        q = re.match(r"^'([^']*)'\s*;(.*)$", s)
        if q:
            cur, body = q.group(1), q.group(2)
        else:
            if cur is None:
                continue
            body = s
        for tok in body.replace(",", " ").split():
            if "." not in tok:
                continue
            des, num = tok.rsplit(".", 1)
            if not des or not num:
                continue
            nets.setdefault(cur, set()).add(f"{des}.{num}")
    return nets


def split_view_sections(text):
    """按 $DEVICES/$NETS/$DESC 段拆分，跳过头部注释；返回 {段名: [行...]}。"""
    sections, cur = {}, None
    for line in text.splitlines():
        s = line.strip()
        if s in ("$DEVICES", "$NETS", "$DESC"):
            cur = s[1:]
            sections[cur] = []
            continue
        if cur is not None and s:
            sections[cur].append(line)
    return sections


def clip_line(line, limit=200):
    return line if len(line) <= limit else line[:limit] + "…"


def diff_view_sections(old_text, new_text):
    """逐段比对两份视图，返回 [(段名, 删除行数, 新增行数, [差异行...]), ...]。"""
    old, new = split_view_sections(old_text), split_view_sections(new_text)
    result = []
    for sec in ("DEVICES", "NETS", "DESC"):
        old_lines, new_lines = old.get(sec, []), new.get(sec, [])
        if old_lines == new_lines:
            continue
        old_set, new_set = set(old_lines), set(new_lines)
        removed = [l for l in old_lines if l not in new_set]
        added = [l for l in new_lines if l not in old_set]
        if not removed and not added:
            result.append((sec, 0, 0, ["顺序变化"]))
        else:
            items = [f"- {l}" for l in removed] + [f"+ {l}" for l in added]
            result.append((sec, len(removed), len(added), items))
    return result


def cmd_check(args):
    text = Path(args.view).read_text(encoding="utf-8")
    seg = {}
    for name in ("$DEVICES", "$NETS"):
        m = re.search(re.escape(name) + r"(.*?)(?=\$[A-Z]+|\Z)", text, re.S)
        seg[name] = m.group(1) if m else ""

    devs, pin_entries = set(), set()
    cur_refs = []
    for line in seg["$DEVICES"].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0].isspace():  # 续行：脚号=引脚名
            if cur_refs:
                for item in line.split():
                    m = re.match(r"^([A-Za-z]*\d+[A-Za-z0-9]*)=(.*)$", item)
                    if m and m.group(2) != "NC":
                        for des in cur_refs:
                            pin_entries.add(f"{des}.{m.group(1)}")
            continue
        cur_refs = line.split(" | ")[0].split()  # 主行位号列表
        devs.update(cur_refs)
    nets = parse_view_nets(seg["$NETS"])
    net_pins = set().union(*nets.values()) if nets else set()

    missing = net_pins - pin_entries
    extra = pin_entries - net_pins
    print(f"$NETS 引脚        : {len(net_pins)} / {len(nets)} 个网络")
    print(f"$DEVICES 引脚表   : {len(pin_entries)} 条 / {len(devs)} 个器件")
    print(f"缺失($NETS有,引脚表无): {sorted(missing) or '无'}")
    print(f"多余(引脚表有,$NETS无): {sorted(extra) or '无'}")
    ok = not (missing or extra)

    if args.enet:
        devices, allpins = load_enet(args.enet)
        fresh_view, fresh_nets, _, _ = build_view(devices, allpins, Path(args.enet).name)
        fresh_pins = set().union(*fresh_nets.values()) if fresh_nets else set()
        added_dev = sorted(set(devices) - devs, key=natkey)
        removed_dev = sorted(devs - set(devices), key=natkey)
        added_net = sorted(set(fresh_nets) - set(nets), key=str.lower)
        removed_net = sorted(set(nets) - set(fresh_nets), key=str.lower)
        changed_pins = []
        for r in sorted(fresh_pins | net_pins, key=pin_sort_key):
            fn = next((n for n, ps in fresh_nets.items() if r in ps), None)
            vn = next((n for n, ps in nets.items() if r in ps), None)
            if fn != vn:
                changed_pins.append(f"{r}: {vn or '无'} -> {fn or '无'}")
        section_changes = diff_view_sections(text, fresh_view)
        print("--- 与 .enet 同步校验 ---")
        print(f"新增器件 : {added_dev or '无'}")
        print(f"删除器件 : {removed_dev or '无'}")
        print(f"新增网络 : {added_net or '无'}")
        print(f"删除网络 : {removed_net or '无'}")
        print(f"改动引脚 : {len(changed_pins)} 个")
        for c in changed_pins[:10]:
            print(f"    {c}")
        if len(changed_pins) > 10:
            print(f"    ... 其余 {len(changed_pins) - 10} 个省略")
        if section_changes:
            summary = "，".join(
                f"${sec} -{r}/+{a}" if (r or a) else f"${sec} 顺序变化"
                for sec, r, a, _ in section_changes
            )
            print(f"段内容变化: {summary}")
            items = [(sec, item) for sec, _, _, rows in section_changes for item in rows]
            for sec, item in items[:10]:
                print(f"    ${sec} {clip_line(item)}")
            if len(items) > 10:
                print(f"    ... 其余 {len(items) - 10} 行省略")
        if added_dev or removed_dev or added_net or removed_net or changed_pins or section_changes:
            ok = False
            print("同步失败: 视图与 .enet 不一致（视图过期，请重跑 build）")
        else:
            print("同步一致: 视图与 .enet 相同")

    if not ok:
        die("校验失败")
    print("校验通过")


def main():
    utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pb = sub.add_parser("build", help="从 .enet 生成视图文件")
    pb.add_argument("enet", help="嘉立创 EDA 导出的 JSON 网表 .enet")
    pb.add_argument("--out", help="输出路径（默认与 .enet 同名，扩展名 .txt）")
    pb.set_defaults(func=cmd_build)
    pc = sub.add_parser("check", help="校验视图内部一致性（可选与 .enet 对比做同步校验）")
    pc.add_argument("view", help="视图文件")
    pc.add_argument("enet", nargs="?", help="可选：嘉立创 EDA JSON 网表，对比检测视图是否过期")
    pc.set_defaults(func=cmd_check)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
