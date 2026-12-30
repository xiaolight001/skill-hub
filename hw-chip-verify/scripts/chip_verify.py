#!/usr/bin/env python3
"""核对 STM32 芯片身份与存储容量，输出对照表与判定。

用法见同目录上级的「规格.md」。退出码：0 一致 / 1 不符 / 2 工具或连接失败。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

MARK_OK = '✓'
MARK_BAD = '✗'
MARK_NA = '—'

# 候选存储区：末端用该区最后一个字地址（4 字节对齐，-w32 不接受未对齐地址）。
REGIONS = (
    ('SRAM1', 0x20000000, 0x2001BFFC, 112),
    ('SRAM2', 0x2001C000, 0x2001FFFC, 16),
    ('SRAM3', 0x20020000, 0x2002FFFC, 64),
    ('CCM', 0x10000000, 0x1000FFFC, 64),
)

# 容量档位 → 该档最后一个字地址。判定 Flash 实际容量只读不写。
FLASH_STEPS = (
    (512, 0x0807FFFC),
    (1024, 0x080FFFFC),
    (2048, 0x081FFFFC),
)
FLASH_OOB = 0x08200000
VECTOR_ADDR = 0x08000000

# 丝印型号 → 应有规格
PARTS = {
    'STM32F407VET6': {'dev_id': 0x413, 'sram_kb': 128, 'ccm_kb': 64, 'flash_kb': 512},
    'STM32F407VGT6': {'dev_id': 0x413, 'sram_kb': 128, 'ccm_kb': 64, 'flash_kb': 1024},
    'STM32F429VIT6': {'dev_id': 0x419, 'sram_kb': 192, 'ccm_kb': 64, 'flash_kb': 2048},
}

# DEV_ID → 家族与应有容量。未收录的 DEV_ID 只报原始值。
FAMILIES = {
    0x413: ('STM32F405/407/415/417', 128, 64),
    0x419: ('STM32F42x/F43x', 192, 64),
}

READ_RE = re.compile(r'^0x([0-9A-Fa-f]{8})\s*:\s*((?:[0-9A-Fa-f]{8}\s*)+)$', re.MULTILINE)


def setup_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except (AttributeError, ValueError):
            pass


def disp_width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in ('W', 'F') else 1 for ch in text)


def pad(text: str, width: int) -> str:
    return text + ' ' * max(0, width - disp_width(text))


def bundle_root():
    env = os.environ.get('STM32_BUNDLE_ROOT')
    if env and Path(env).is_dir():
        return Path(env)
    local = os.environ.get('LOCALAPPDATA')
    if local:
        candidate = Path(local) / 'STM32Cube' / 'bundles'
        if candidate.is_dir():
            return candidate
    return None


def find_tool(bundle: str, exe: str, path_name: str):
    found = shutil.which(path_name)
    if found:
        return found
    root = bundle_root()
    if not root:
        return None
    hits = sorted((root / bundle).rglob(exe))
    return str(hits[-1]) if hits else None


def cli(tool: str, args, timeout: int = 60):
    try:
        proc = subprocess.run(
            [tool, *args],
            capture_output=True, text=True, encoding='utf-8', errors='replace',
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, f'Error: 无法执行 {tool}: {exc}'
    return proc.returncode, (proc.stdout or '') + (proc.stderr or '')


def parse_reads(text: str):
    """解析 `0xADDR : v0 v1 ...` 行，返回 {addr: [words]}。"""
    result = {}
    for match in READ_RE.finditer(text):
        result[int(match.group(1), 16)] = [int(w, 16) for w in match.group(2).split()]
    return result


def read_words(tool: str, mode: str, addresses):
    args = ['-c', 'port=SWD', f'mode={mode}']
    for addr in addresses:
        args += ['-r32', hex(addr), '1']
    code, out = cli(tool, args)
    return code, out, parse_reads(out)


def identify(tool: str):
    code, out = cli(tool, ['-c', 'port=SWD', 'mode=hotplug'])
    info = {}
    for key, pattern, cast in (
        ('sn', r'ST-LINK SN\s*:\s*(\S+)', str),
        ('fw', r'ST-LINK FW\s*:\s*(\S+)', str),
        ('voltage', r'Voltage\s*:\s*([\d.]+)\s*V', str),
        ('device_name', r'Device name\s*:\s*(.+)', str),
        ('nvm_kb', r'NVM size\s*:\s*(\d+)\s*KBytes', int),
        ('device_id', r'Device ID\s*:\s*0x([0-9A-Fa-f]+)', lambda x: int(x, 16)),
    ):
        match = re.search(pattern, out)
        if match:
            info[key] = cast(match.group(1).strip())
    return (info if 'device_id' in info else None), out


def try_word(tool: str, addr: int, value: int) -> bool:
    code, out = cli(tool, [
        '-c', 'port=SWD', 'mode=ur', 'reset=HWrst',
        '-w32', hex(addr), hex(value),
        '-r32', hex(addr), '1',
    ])
    words = parse_reads(out).get(addr)
    return code == 0 and bool(words) and words[0] == value


def probe_regions(tool: str):
    """返回 ({区域: {start,end 可写}}, 是否走了逐字回退)。"""
    pairs, expects = [], {}
    for index, (_, start, end, _) in enumerate(REGIONS):
        v_start, v_end = 0x51000000 + index, 0x52000000 + index
        pairs += [(start, v_start), (end, v_end)]
        expects[start] = v_start
        expects[end] = v_end

    args = ['-c', 'port=SWD', 'mode=ur', 'reset=HWrst']
    for addr, value in pairs:
        args += ['-w32', hex(addr), hex(value)]
    for addr in expects:
        args += ['-r32', hex(addr), '1']
    code, out = cli(tool, args, timeout=90)
    got = parse_reads(out)
    if code == 0 and all(got.get(a) and got[a][0] == v for a, v in expects.items()):
        return {name: {'start': True, 'end': True} for name, _, _, _ in REGIONS}, False

    result = {}
    for index, (name, start, end, _) in enumerate(REGIONS):
        result[name] = {
            'start': try_word(tool, start, 0x51000000 + index),
            'end': try_word(tool, end, 0x52000000 + index),
        }
    return result, True


def probe_flash_read(tool: str):
    """按容量档位读末字，返回 (可读到的 KB 或 None, 越界地址是否确认不可读)。"""
    code, out, words = read_words(tool, 'hotplug', [addr for _, addr in FLASH_STEPS])
    if code == 0 and all(addr in words for _, addr in FLASH_STEPS):
        steps = [(kb, True) for kb, _ in FLASH_STEPS]
    else:
        steps = []
        for kb, addr in FLASH_STEPS:
            code_i, _, words_i = read_words(tool, 'hotplug', [addr])
            steps.append((kb, code_i == 0 and addr in words_i))
            if not steps[-1][1]:
                break

    reach = 0
    for kb, ok in steps:
        if ok:
            reach = kb
        else:
            break

    code_oob, _, words_oob = read_words(tool, 'hotplug', [FLASH_OOB])
    oob_blocked = code_oob != 0 or FLASH_OOB not in words_oob
    return (reach or None), oob_blocked


def probe_flash_write(tool: str):
    """可选：验证边界可编程。不幂等，已编程过的地址会写入失败。"""
    attempts = []
    for kb, addr in FLASH_STEPS:
        value = 0x5A5A0000 | (addr & 0xFFFF)
        code, _ = cli(tool, ['-c', 'port=SWD', 'mode=hotplug', '-w32', hex(addr), hex(value)])
        if code != 0:
            attempts.append((kb, addr, 'blocked'))
            continue
        code_r, _, words = read_words(tool, 'hotplug', [addr])
        ok = code_r == 0 and words.get(addr) and words[addr][0] == value
        attempts.append((kb, addr, 'ok' if ok else 'mismatch'))

    _, _, words = read_words(tool, 'hotplug', [VECTOR_ADDR])
    vector = (words.get(VECTOR_ADDR) or [None])[0]
    return attempts, vector


def read_symbols(nm: str, elf: Path):
    try:
        proc = subprocess.run(
            [nm, '--defined-only', '-S', str(elf)],
            capture_output=True, text=True, encoding='utf-8', errors='replace',
        )
    except (OSError, subprocess.SubprocessError):
        return {}
    symbols = {}
    for line in proc.stdout.splitlines():
        # -S 输出 `addr size type name`；取末列作符号名，第二列为大小
        parts = line.split()
        if len(parts) < 3 or not parts[-1].startswith('g_bkpsram'):
            continue
        try:
            symbols[parts[-1]] = {
                'addr': int(parts[0], 16),
                'size': int(parts[1], 16) if len(parts) >= 4 else 0,
            }
        except ValueError:
            continue
    return symbols


def reset_target(tool: str, settle: float = 0.0) -> None:
    """发软复位让固件重新运行；probe_regions 会把内核停在复位态。"""
    cli(tool, ['-c', 'port=SWD', 'mode=hotplug', '-rst'])
    if settle:
        time.sleep(settle)


def probe_bkpsram(tool: str, nm: str, elf: Path):
    symbols = read_symbols(nm, elf)
    status_sym = symbols.get('g_bkpsram_status')
    if not status_sym:
        return {'state': 'absent', 'note': 'ELF 中无 g_bkpsram_status'}
    _, _, words = read_words(tool, 'hotplug', [status_sym['addr']])
    status = (words.get(status_sym['addr']) or [0xFFFFFFFF])[0]
    if status == 0xFFFFFFFF:
        return {'state': 'absent', 'note': '固件未驻留'}
    result = {'state': 'ok' if status & 1 else 'fail', 'status': status, 'brr': bool(status & 2)}
    rbk = symbols.get('g_bkpsram_readback')
    if rbk and rbk['size'] >= 16:
        _, _, words = read_words(tool, 'hotplug', [rbk['addr'] + 12])
        result['readback_tail'] = (words.get(rbk['addr'] + 12) or [None])[0]
    return result


def judge(part, measured):
    rows = []

    def add(item, expected, actual, mark):
        rows.append({'item': item, 'expected': expected, 'actual': actual, 'mark': mark})

    add('DEV_ID', f"0x{part['dev_id']:03X}", f"0x{measured['dev_id']:03X}",
        MARK_OK if measured['dev_id'] == part['dev_id'] else MARK_BAD)
    if measured['rev_id'] is not None:
        add('REV_ID', MARK_NA, f"0x{measured['rev_id']:04X}", MARK_NA)

    add('SRAM 合计', f"{part['sram_kb']} KB", f"{measured['sram_kb']} KB",
        MARK_OK if measured['sram_kb'] == part['sram_kb'] else MARK_BAD)
    add('CCM', f"{part['ccm_kb']} KB", f"{measured['ccm_kb']} KB",
        MARK_OK if measured['ccm_kb'] == part['ccm_kb'] else MARK_BAD)

    declared = measured['flash_declared_kb']
    add('Flash（寄存器）', f"{part['flash_kb']} KB",
        '读取失败' if declared is None else f"{declared} KB",
        MARK_NA if declared is None else (MARK_OK if declared == part['flash_kb'] else MARK_BAD))

    reach = measured['flash_reach_kb']
    add('Flash（实测）', f"{part['flash_kb']} KB",
        '不可读' if reach is None else f"{reach} KB",
        MARK_NA if reach is None else (MARK_OK if reach == part['flash_kb'] else MARK_BAD))
    return rows


def render(info, rows, verdict, notes):
    head = (f"芯片核对  SN {info.get('sn', '?')} / FW {info.get('fw', '?')} "
            f"/ {info.get('voltage', '?')} V")
    rule = '─' * max(60, disp_width(head))
    out = [head, rule]

    widths = [
        max([disp_width('项目')] + [disp_width(r['item']) for r in rows]) + 2,
        max([disp_width('丝印声明')] + [disp_width(r['expected']) for r in rows]) + 2,
        max([disp_width('实测')] + [disp_width(r['actual']) for r in rows]) + 2,
    ]
    out.append(pad('项目', widths[0]) + pad('丝印声明', widths[1])
               + pad('实测', widths[2]) + '判定')
    for row in rows:
        out.append(pad(row['item'], widths[0]) + pad(row['expected'], widths[1])
                   + pad(row['actual'], widths[2]) + row['mark'])

    out.append(rule)
    out.append(f'判定  {verdict}')
    out.extend(notes)
    return '\n'.join(out)


def main() -> int:
    setup_stdout()

    parser = argparse.ArgumentParser(description='核对 STM32 芯片身份与存储容量')
    parser.add_argument('--part', default='STM32F407VET6',
                        help='丝印型号，提供声明值；默认 STM32F407VET6')
    parser.add_argument('--deep', action='store_true',
                        help='读固件中的备份 SRAM 自检结果（需已烧写当前固件）')
    parser.add_argument('--elf', help='取符号用的 ELF，默认 Debug 产物')
    parser.add_argument('--flash-write', dest='flash_write', action='store_true',
                        help='额外验证 Flash 边界可编程（会写 Flash，非幂等）')
    parser.add_argument('--json', action='store_true', help='输出 JSON')
    parser.add_argument('--keep-halted', dest='keep_halted', action='store_true',
                        help='结束时不让目标复位（存储区探测会把内核停在复位态）')
    args = parser.parse_args()

    part = PARTS.get(args.part.upper())
    if not part:
        print(f'未知型号 {args.part}。已知：{", ".join(sorted(PARTS))}')
        return 2

    tool = find_tool('programmer', 'STM32_Programmer_CLI.exe', 'STM32_Programmer_CLI')
    if not tool:
        print('找不到 STM32_Programmer_CLI。安装 STM32CubeProgrammer 并把它加入 PATH。')
        return 2

    info, raw = identify(tool)
    if not info:
        print('无法连接目标。原始输出末段：')
        print('\n'.join(raw.strip().splitlines()[-6:]))
        return 2

    code, out, words = read_words(tool, 'hotplug', [0xE000ED00, 0xE0042000, 0x1FFF7A22])
    if code != 0:
        print('寄存器读取失败：')
        print('\n'.join(out.strip().splitlines()[-6:]))
        return 2

    idcode = (words.get(0xE0042000) or [None])[0]
    if idcode is None:
        print('DBGMCU_IDCODE 读取失败')
        return 2
    cpuid = (words.get(0xE000ED00) or [None])[0]
    flash_word = (words.get(0x1FFF7A22) or [None])[0]

    regions, degraded = probe_regions(tool)
    sram_kb = sum(
        size for name, _, _, size in REGIONS
        if name != 'CCM' and regions.get(name, {}).get('start') and regions.get(name, {}).get('end')
    )
    ccm_kb = 64 if (regions.get('CCM', {}).get('start') and regions.get('CCM', {}).get('end')) else 0

    reach_kb, oob_blocked = probe_flash_read(tool)

    measured = {
        'dev_id': idcode & 0xFFF,
        'rev_id': (idcode >> 16) & 0xFFFF,
        'cpuid': cpuid,
        'sram_kb': sram_kb,
        'ccm_kb': ccm_kb,
        'flash_declared_kb': (flash_word & 0xFFFF) if flash_word is not None else None,
        'flash_reach_kb': reach_kb,
        'oob_blocked': oob_blocked,
        'regions': regions,
    }

    bkp = None
    if args.deep:
        nm = find_tool('gnu-tools-for-stm32', 'arm-none-eabi-nm.exe', 'arm-none-eabi-nm')
        elf = Path(args.elf) if args.elf else None
        if elf is None:
            for parent in Path(__file__).resolve().parents:
                if (parent / '.git').is_dir():
                    elf = (parent / 'v2x-bot' / 'firmware' / 'v2x-bot-sub'
                           / 'build' / 'Debug' / 'v2x-bot-sub.elf')
                    break
        if elf and elf.is_file() and nm:
            reset_target(tool, settle=1.5)
            bkp = probe_bkpsram(tool, nm, elf)
        else:
            bkp = {'state': 'absent', 'note': '找不到 ELF 或 arm-none-eabi-nm'}

    rows = judge(part, measured)
    if bkp is not None:
        if bkp['state'] == 'ok':
            rows.append({'item': '备份 SRAM', 'expected': MARK_NA,
                         'actual': '读写正常', 'mark': MARK_OK})
        elif bkp['state'] == 'fail':
            rows.append({'item': '备份 SRAM', 'expected': MARK_NA,
                         'actual': '读写不一致', 'mark': MARK_BAD})
        else:
            rows.append({'item': '备份 SRAM', 'expected': MARK_NA,
                         'actual': f"未测（{bkp.get('note', '?')}）", 'mark': MARK_NA})

    mismatched = [r for r in rows if r['mark'] == MARK_BAD]
    family = FAMILIES.get(measured['dev_id'])

    if not mismatched:
        verdict = f"与丝印一致（{args.part}）"
    elif family:
        name, fam_sram, fam_ccm = family
        verdict = f"与丝印不符：硅片为 {name}"
        verdict += ('，容量与家族规格一致'
                    if (sram_kb == fam_sram and ccm_kb == fam_ccm)
                    else '，容量与家族规格不符')
        declared = measured['flash_declared_kb']
        if declared is not None and reach_kb is not None and reach_kb != declared:
            verdict += f"；FLASH_SIZE 声明 {declared} KB，实测可读 {reach_kb} KB"
    else:
        verdict = f"与丝印不符：DEV_ID 0x{measured['dev_id']:03X} 不在已知表中"

    notes = []
    if degraded:
        notes.append('注  存储区快路径失败，已逐字回退探测')
    if args.flash_write:
        attempts, vector = probe_flash_write(tool)
        detail = '，'.join(f"{kb}KB:{state}" for kb, _, state in attempts)
        notes.append(f'写入验证  {detail}')
        if vector is not None:
            notes.append(f'向量表    {VECTOR_ADDR:#010x} = {vector:#010x}')
    if not oob_blocked:
        notes.append(f'警告  {FLASH_OOB:#010x} 可读，Flash 边界超出预期档位')

    payload = {
        'info': info, 'claim': args.part, 'part': part,
        'measured': {k: v for k, v in measured.items() if k != 'regions'},
        'regions': regions, 'bkpsram': bkp, 'rows': rows,
        'verdict': verdict, 'notes': notes,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2) if args.json
          else render(info, rows, verdict, notes))

    if not args.keep_halted:
        reset_target(tool)

    return 1 if mismatched else 0


if __name__ == '__main__':
    sys.exit(main())
