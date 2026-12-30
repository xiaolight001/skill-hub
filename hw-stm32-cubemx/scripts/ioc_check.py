#!/usr/bin/env python3
"""核对 CubeMX .ioc 配置与可选硬件网表、生成代码及调试配置。

用法：
    python ioc_check.py <工程目录> [--netlist 网表视图 --mcu MCU位号]
        [--hse-hz 外部高速时钟频率] [--generated-dir 生成物目录]
        [--launch launch.json]

退出码：0 = 无 ERROR；1 = 存在 ERROR。
规则见同目录上级的「规格.md」。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

POWER_NET_RE = re.compile(
    r'(?i)(?:^|[_\-\s])(?:GND|AGND|DGND|PGND|VSS\d*|VDD\d*|VCC\d*|'
    r'VBAT|VBUS|VIN|VOUT|VREF|BATT(?:ERY)?\+?|POWER|PWR|'
    r'[+-]?\d+(?:[._]\d+)?V|\dV\d)(?:$|[_\-\s])'
)


def setup_stdout() -> None:
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except (AttributeError, ValueError):
        pass


def disp_width(text: str) -> int:
    """按终端显示宽度计（CJK 全角算 2 列）。"""
    return sum(2 if unicodedata.east_asian_width(ch) in ('W', 'F') else 1 for ch in text)


def pad(text: str, width: int) -> str:
    return text + ' ' * max(0, width - disp_width(text))


def parse_ioc(path: Path) -> dict:
    data = {}
    with path.open(encoding='utf-8', errors='replace') as handle:
        for raw in handle:
            line = raw.rstrip('\r\n')
            if not line or line.startswith('#'):
                continue
            if '=' not in line:
                continue
            key, value = line.split('=', 1)
            data[key.strip()] = value.strip()
    return data


def parse_ioc_pins(data: dict) -> dict:
    """返回 {端口名: {signal, label, mode, virtual}}。虚拟引脚不计入。"""
    pins = {}

    def ensure(port):
        if port not in pins:
            pins[port] = {'signal': '', 'label': '', 'mode': ''}
        return pins[port]

    for key, value in data.items():
        match = re.fullmatch(r'Mcu\.Pin\d+', key)
        if not match:
            continue
        if value.startswith('VP_'):
            continue
        if '-' in value:
            port, signal = value.split('-', 1)
            ensure(port)['signal'] = signal
        else:
            ensure(value)

    field_map = {'Signal': 'signal', 'GPIO_Label': 'label', 'Mode': 'mode'}
    for key, value in data.items():
        match = re.fullmatch(r'(P[A-Z]\d+)\.(Signal|GPIO_Label|Mode)', key)
        if not match:
            continue
        port, field = match.group(1), match.group(2)
        slot = ensure(port)
        if not slot[field_map[field]]:
            slot[field_map[field]] = value

    return pins


def normalize_port(pin_name: str) -> str:
    """'PA13(JTMS-SWDIO)' / 'PC14-OSC32_IN(PC14)' / 'PE2' -> 'PA13' / 'PC14' / 'PE2'。"""
    name = pin_name.split('(', 1)[0]
    name = name.split('-', 1)[0]
    return name.strip()


def parse_netlist(path: Path):
    """返回 (devices: {位号: {脚号: 引脚名}}, nets: {网络名: set((位号, 脚号))})。"""
    devices = {}
    nets = {}
    section = None
    current = []

    with path.open(encoding='utf-8', errors='replace') as handle:
        for raw in handle:
            line = raw.rstrip('\r\n')
            if not line.strip():
                current = []
                continue
            if line.startswith('$'):
                section = line.strip()
                current = []
                continue

            if section == '$DEVICES':
                if '|' in line and not line.startswith((' ', '\t')):
                    current = line.split('|', 1)[0].split()
                    for designator in current:
                        devices.setdefault(designator, {})
                elif current and line.startswith((' ', '\t')):
                    for token in line.split():
                        if '=' not in token:
                            continue
                        number, name = token.split('=', 1)
                        for designator in current:
                            devices[designator][number] = name
                else:
                    current = []

            elif section == '$NETS':
                match = re.match(r"^\s*(?:'([^']*)'|([^;]+?))\s*;\s*(.*)$", line)
                if not match:
                    continue
                name = match.group(1) if match.group(1) is not None else match.group(2).strip()
                nodes = nets.setdefault(name, set())
                for token in match.group(3).split():
                    if '.' not in token:
                        continue
                    designator, pin = token.split('.', 1)
                    nodes.add((designator, pin))

    return devices, nets


def find_upward(start: Path, relative: str, limit: int = 8):
    for depth, base in enumerate([start, *start.parents]):
        if depth > limit:
            break
        candidate = base / relative
        if candidate.exists():
            return candidate
    return None


def read_launch_frequency(path: Path):
    payload = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(payload, dict):
        raise ValueError('JSON 顶层必须是对象')
    configurations = payload.get('configurations', [])
    if not isinstance(configurations, list):
        raise ValueError('configurations 必须是数组')
    for config in configurations:
        if not isinstance(config, dict):
            raise ValueError('configurations 中的每项必须是对象')
        swo = config.get('swoConfig') or {}
        if not isinstance(swo, dict):
            raise ValueError('swoConfig 必须是对象')
        if swo.get('enabled') and swo.get('cpuFrequency'):
            return int(swo['cpuFrequency'])
    return None


def as_int(value, default=0):
    try:
        return int(str(value), 0)
    except (TypeError, ValueError):
        return default


def is_power_net(name: str) -> bool:
    return bool(POWER_NET_RE.search(name))


def find_generated_layout(directory: Path):
    layouts = (
        (Path('Core') / 'Inc', Path('Core') / 'Src'),
        (Path('Inc'), Path('Src')),
        (Path('.'), Path('.')),
    )
    for include_dir, source_dir in layouts:
        main_h = directory / include_dir / 'main.h'
        main_c = directory / source_dir / 'main.c'
        if main_h.is_file() and main_c.is_file():
            return main_h, main_c, source_dir
    return None


def check_generated(directory: Path, data: dict, pins: dict):
    """核对生成物是否与 .ioc 一致。CubeMX 对配置错误可能静默降级，只看 .ioc 无法发现。

    返回 (errors, infos)。
    """
    errors = []
    infos = []

    layout = find_generated_layout(directory)
    if not layout:
        infos.append(
            f'在 {directory} 下未找到 main.h 与 main.c（支持 Core/Inc + Core/Src、'
            'Inc + Src 或同目录布局），跳过生成物核对'
        )
        return errors, infos

    main_h, main_c, source_dir = layout
    msp_files = sorted((directory / source_dir).glob('*_hal_msp.c'))
    header = main_h.read_text(encoding='utf-8', errors='replace')
    source = main_c.read_text(encoding='utf-8', errors='replace')
    msp = '\n'.join(
        path.read_text(encoding='utf-8', errors='replace') for path in msp_files
    )

    # 1. GPIO 标签必须生成对应的 _Pin / _GPIO_Port 宏
    for port in sorted(pins):
        label = pins[port].get('label', '')
        if not label:
            continue
        if f'#define {label}_Pin' not in header:
            errors.append(
                f'{port} 的 GPIO_Label「{label}」未生成到 main.h（缺 #define {label}_Pin），配置可能未生效'
            )

    # 2. .ioc 里启用的 TIMn 必须生成 MX_TIMn_Init 且被 main 调用
    tim_ips = [v for k, v in data.items() if re.fullmatch(r'Mcu\.IP\d+', k) and v.startswith('TIM')]
    for tim in sorted(set(tim_ips)):
        if f'static void MX_{tim}_Init(void)' not in source:
            errors.append(
                f'{tim} 已在 .ioc 启用但未生成 MX_{tim}_Init（共享信号写法不当会静默降级）'
            )
        elif f'MX_{tim}_Init();' not in source:
            errors.append(f'{tim} 的 MX_{tim}_Init 已生成但未被 main 调用')

    # 3. 定时器通道引脚必须在 MSP 里配置为复用
    timer_ports = [p for p in pins if pins[p].get('signal', '').startswith('S_TIM')]
    for port in sorted(timer_ports):
        signal = pins[port]['signal']
        tim = signal.split('_')[1] if '_' in signal else ''
        if tim and f'AF' not in msp:
            infos.append(f'{port}（{signal}）未见 HAL_MspPostInit 的复用配置，请核对')
        elif tim and f'GPIO_AF' not in msp:
            infos.append(f'{port}（{signal}）未见 GPIO_AFx 复用设置，请核对')

    return errors, infos


def main() -> int:
    setup_stdout()

    parser = argparse.ArgumentParser(description='核对 .ioc、网表视图、生成物与调试配置')
    parser.add_argument('project', help='CubeMX 工程目录（直接包含一个 .ioc）')
    parser.add_argument('--netlist', help='hw-netlist-view 网表视图 .txt；不指定则跳过网表核对')
    parser.add_argument('--mcu', help='MCU 在网表中的位号；与 --netlist 配合使用')
    parser.add_argument(
        '--generated-dir',
        help='生成物根目录；默认工程目录，支持常见 Core/、Inc/Src 或同目录布局',
    )
    parser.add_argument(
        '--hse-hz',
        type=int,
        help='硬件资料给出的外部高速时钟频率（Hz）；不指定则不判定板级时钟值',
    )
    parser.add_argument('--launch', help='.vscode/launch.json，默认向上查找')
    args = parser.parse_args()

    project = Path(args.project).resolve()
    if not project.is_dir():
        print(f'工程目录不存在：{project}')
        return 1
    ioc_candidates = sorted(project.glob('*.ioc'))
    if not ioc_candidates:
        print(f'找不到 .ioc：{project}')
        return 1
    if len(ioc_candidates) > 1:
        print(f'工程目录中有多个 .ioc，请指定只包含目标 .ioc 的工程目录：{project}')
        for candidate in ioc_candidates:
            print(f'  {candidate.name}')
        return 1
    ioc_path = ioc_candidates[0]

    if args.mcu and not args.netlist:
        parser.error('--mcu 必须与 --netlist 一起使用')
    if args.hse_hz is not None and args.hse_hz <= 0:
        parser.error('--hse-hz 必须是正整数')

    netlist_path = Path(args.netlist).resolve() if args.netlist else None
    generated_dir = Path(args.generated_dir).resolve() if args.generated_dir else project
    launch_path = Path(args.launch).resolve() if args.launch else find_upward(
        project, Path('.vscode') / 'launch.json'
    )
    if netlist_path and not netlist_path.is_file():
        print(f'找不到网表视图：{netlist_path}')
        return 1
    if launch_path and not launch_path.is_file():
        print(f'找不到 launch 配置：{launch_path}')
        return 1
    if not generated_dir.is_dir():
        print(f'找不到生成物目录：{generated_dir}')
        return 1

    print('CubeMX 配置核对')
    print(f'  .ioc    {ioc_path}')
    print(f'  网表    {netlist_path if netlist_path else "（未找到，跳过交叉校验）"}')
    print(f'  生成物  {generated_dir}')
    print(f'  launch  {launch_path if launch_path else "（未找到，跳过频率校验）"}')
    print()

    errors = []
    warns = []
    infos = []

    data = parse_ioc(ioc_path)
    pins = parse_ioc_pins(data)

    if data.get('ProjectManager.KeepUserCode') != 'true':
        warns.append('ProjectManager.KeepUserCode 未开启，重生成会吞掉用户代码')
    if data.get('ProjectManager.BackupPrevious') != 'true':
        infos.append('ProjectManager.BackupPrevious = false，重生成前不备份')

    hse_state = data.get('RCC.HSEState', '')
    hse_value = as_int(data.get('RCC.HSE_VALUE'))
    if args.hse_hz is not None:
        if 'ON' in hse_state and hse_value != args.hse_hz:
            errors.append(
                f'HSE 已启用但 RCC.HSE_VALUE = {hse_value} Hz，'
                f'硬件资料给出的频率为 {args.hse_hz} Hz'
            )
        elif 'ON' not in hse_state and hse_value != args.hse_hz:
            infos.append(
                f'HSE 未启用，RCC.HSE_VALUE = {hse_value} Hz；'
                f'启用 HSE 前应按硬件资料确认 {args.hse_hz} Hz'
            )
    elif 'ON' in hse_state:
        infos.append('HSE 已启用；未提供硬件参考频率，跳过板级时钟值核对')

    devices, nets = parse_netlist(netlist_path) if netlist_path else ({}, {})
    mcu_pins = devices.get(args.mcu, {}) if args.mcu else {}
    port_to_number = {}
    for number, name in mcu_pins.items():
        port_to_number[normalize_port(name)] = number

    number_to_nets = {}
    if args.mcu:
        for net_name, nodes in nets.items():
            for designator, pin in nodes:
                if designator == args.mcu:
                    number_to_nets.setdefault(pin, []).append(net_name)

    rows = []
    if mcu_pins:
        for port in sorted(pins):
            slot = pins[port]
            number = port_to_number.get(port)
            if number is None:
                errors.append(f'{port} 不在网表 {args.mcu} 引脚表中（.ioc 引脚名或 MCU 位号有误）')
                continue
            landed = number_to_nets.get(number, [])
            if not landed:
                warns.append(f'{port}（{slot["signal"] or "未设信号"}）已配置但网表中未连线')
                rows.append((port, slot['signal'] or '-', '（未连线）', '-'))
                continue
            if len(landed) > 1:
                errors.append(f'{port} 同时落在多个网络：{", ".join(landed)}')
            net_name = landed[0]
            peers = sorted(
                f'{designator}.{pin}'
                for designator, pin in nets[net_name]
                if designator != args.mcu
            )
            if is_power_net(net_name):
                warns.append(f'{port} 接在电源网络 {net_name} 上，却配置为 {slot["signal"] or "未设信号"}')
            rows.append((port, slot['signal'] or '-', net_name, ' '.join(peers) or '-'))

        print(f'已配置引脚 {len(pins)}')
        if rows:
            headers = ('引脚', '.ioc 信号', '网表网络')
            widths = [
                max([disp_width(headers[i])] + [disp_width(row[i]) for row in rows]) + 2
                for i in range(3)
            ]
            print('  ' + ''.join(pad(headers[i], widths[i]) for i in range(3)) + '对端')
            for row in rows:
                print('  ' + ''.join(pad(row[i], widths[i]) for i in range(3)) + row[3])
        else:
            print('  （尚无物理引脚配置）')
        print()

        unconfigured = []
        for number, name in mcu_pins.items():
            port = normalize_port(name)
            if port in pins or name.strip().upper() == 'NC':
                continue
            if not re.fullmatch(r'P[A-Z]\d+', port):
                continue
            landed = [
                n for n in number_to_nets.get(number, []) if not is_power_net(n)
            ]
            if landed:
                unconfigured.append(f'{port}→{landed[0]}')
        if unconfigured:
            infos.append(
                f'网表里接了非电源网络但 .ioc 未配置的引脚 {len(unconfigured)} 个：'
                + '、'.join(unconfigured[:40])
                + ('…' if len(unconfigured) > 40 else '')
            )
    else:
        if netlist_path and not args.mcu:
            infos.append('已提供网表视图但未提供 --mcu，跳过引脚交叉校验')
        elif netlist_path:
            infos.append(f'网表中找不到 MCU 位号 {args.mcu}，跳过引脚交叉校验')
        else:
            infos.append('未提供网表视图，跳过引脚交叉校验')

    if launch_path:
        try:
            launch_hz = read_launch_frequency(launch_path)
        except (OSError, TypeError, ValueError) as error:
            warns.append(f'无法解析 launch 配置 {launch_path}：{error}')
        else:
            sysclk = as_int(data.get('RCC.SYSCLKFreq_VALUE'))
            if launch_hz is None:
                infos.append('launch.json 未启用 SWO，跳过 cpuFrequency 校验')
            elif launch_hz != sysclk:
                warns.append(
                    f'launch.json cpuFrequency = {launch_hz} 与 .ioc SYSCLK = {sysclk} 不一致，SWO/ITM 会乱码'
                )

    gen_errors, gen_infos = check_generated(generated_dir, data, pins)
    errors.extend(gen_errors)
    infos.extend(gen_infos)

    if errors or warns or infos:
        print('问题')
        for message in errors:
            print(f'  [ERROR] {message}')
        for message in warns:
            print(f'  [WARN]  {message}')
        for message in infos:
            print(f'  [INFO]  {message}')
        print()

    print(f'结果  {len(errors)} 错误 / {len(warns)} 警告 / {len(infos)} 提示')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
