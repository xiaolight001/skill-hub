---
name: hw-chip-verify
description: `芯片核对` 用 SWD 直读 STM32 的 DEV_ID、SRAM 分区与 Flash 容量，核对板载 MCU 与丝印是否一致。
---

# 芯片核对（hw-chip-verify）

权威规格是同目录 `规格.md`；正文冲突以规格为准。脚本：

```text
python vendor/skills-hub/hw-chip-verify/scripts/chip_verify.py [--part 型号] [--deep] [--flash-write] [--json]
```

## 为什么不用丝印

丝印可重印，且能与 revision 对上（本例丝印 `Z` 与 `REV_ID 0x2003` 一致）。只有硅片固化的 DEV_ID 与存储阵列容量骗不了人，因此判定只取这两类证据。

## 用法

```powershell
python vendor/skills-hub/hw-chip-verify/scripts/chip_verify.py --deep
```

脚本从 PATH 或 STM32Cube 安装目录查找 `STM32_Programmer_CLI` 与 `arm-none-eabi-nm`，不需要预先配置工具链。

| 参数 | 作用 |
| --- | --- |
| `--part` | 丝印型号，提供声明值；默认 `STM32F407VET6` |
| `--deep` | 读固件中的备份 SRAM 自检结果（需已烧写当前固件） |
| `--flash-write` | 额外验证 Flash 边界可编程；**会写 Flash 且不幂等** |
| `--json` | 机器可读输出，含 `info` / `measured` / `regions` / `rows` |
| `--keep-halted` | 结束时不让目标复位 |

快检约 0.7 s，`--deep` 约 2 s。

## 判读

| 结果 | 含义 | 下一步 |
| --- | --- | --- |
| `与丝印一致` | DEV_ID、SRAM、CCM、Flash 全部与型号表相符 | 正常开发 |
| `与丝印不符：硅片为 <家族>` | 硅片是另一家族 | 记录到该板的回板记录；核对采购渠道 |
| `容量与家族规格不符` | DEV_ID 与容量互相矛盾，可能是部分损坏或数据不可靠 | 复测；必要时换片 |
| `FLASH_SIZE 声明 X KB，实测可读 Y KB` | 容量寄存器被改写，与物理容量不一致 | 不要使用声明值以外的地址规划分区 |
| `备份 SRAM 未测` | 固件未驻留或变量不在 ELF | 先烧写当前固件再跑 `--deep` |
| `无法连接目标` | SWD 链路不通 | 检查接线、目标供电与复位状态，再确认调试器被识别 |

## 关键约束

- **区域末端必须 4 字节对齐**。`-w32` 拒绝未对齐地址，整批写入会失败并误判该区不存在。
- **Flash 容量只读不写**。写探测不幂等（目标字已编程时写不进去），只作 `--flash-write` 的可选加强项。
- **`--deep` 前必须复位并等固件跑完**。区域探测用 `mode=ur` 把内核停在复位态，此时自检未执行，读到的是假阴性。
- 符号地址从 ELF 取（`nm -S`），不写死；固件改布局后自动跟随。

## 不要做

- 不要凭 `0xFFFFFFFF` 判断容量——空片和被镜像的越界地址同样返回该值，越界要靠**读失败**确认。
- 不要在 `--deep` 时把备份 SRAM 的 `0xFFFFFFFF` 当成"读写不一致"，那是固件未驻留。
- 不要把结论复制到多份清单：一次事件的完整记录只写在该板的硬件记录文档里，待办清单只放指针。
