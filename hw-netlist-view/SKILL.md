---
name: hw-netlist-view
description: `网表视图` 从 .enet 网表生成紧凑的 AI 检查视图并校验。
---

# 网表视图（hw-netlist-view）

权威规格是同目录 `规格.md`；正文冲突以规格文档为准。脚本：

```text
python vendor/skills-hub/hw-netlist-view/scripts/enet_view.py build <enet> [--out FILE]
python vendor/skills-hub/hw-netlist-view/scripts/enet_view.py check <view> [enet]
```

要点：

- 单一权威源 = 嘉立创 EDA 导出的 JSON 网表 `.enet`（`components[].pinInfoMap[].name/net` + `props` 型号/封装/值），**不依赖 `.tel`**。
- `build` 独立生成视图文件（默认与 `.enet` 同名 `.txt`），含头部注释 + 三段：
  - `$DEVICES`：主行 位号列表 | 型号 | 封装 | 值，续行 脚号=引脚名（同型号共享，每行 5 个）
  - `$NETS`：网络 -> 节点（由 pinInfoMap 反推，按位号排序）
  - `$DESC`：型号 | 描述（全量 Description，排序同 $DEVICES；供核对 BOM 额定值）
- 存在位号缺号（如 `D2`、`USBC1`、`hole2`）时，头部注释追加一行 `# 位号缺号: ...`，供核对预留号。
- `check` 校验视图内部一致性（`$NETS` 与 `$DEVICES` 续行展开引脚集合一致）；`check <view> <enet>` 追加**同步校验**：从 `.enet` 重生成并逐段比对 `$DEVICES`/`$NETS`/`$DESC`（忽略头部注释），拦截「视图过期」（含型号/封装/值/描述变化），并输出变更概览与差异行。
- 未接引脚（NC 空闲脚、设计悬空）以 `脚号=NC` 入 `$DEVICES` 续行，`check` 自动忽略。
- **AI 读取约定**：检查原理图时**只读 `.txt`**（视图文件）；**不要读取 `.enet` 原始文件**——它是数千行 JSON、含大量 LCSC/Datasheet/3D 元数据，直接喂给模型会 token 爆炸。`.enet` 只由脚本 `build`/`check` 消费。
- 其余约定（格式、排序、失败条件）以 `规格.md` 为准。

## build

1. 从嘉立创 EDA 导出 JSON 网表 `.enet`（只需这一份）。
2. 跑 `build`；报告器件数 / 已连接引脚 / 网络数 / 未接引脚 / 位号缺号（有则报告）。
3. 产出视图文件（默认 `.txt`，`--out` 可另存）。

## check

- `check <view>` 校验内部一致性；`check <view> <enet>` 追加同步校验（与 `.enet` 重生成结果逐段比对），不一致即失败并输出变更概览（新增/删除器件、网络、改动引脚）与段内容差异行。
- 原理图改脚、重导 `.enet` 后重跑 `build` → `check <view> <enet>`，确保视图与设计文档一致。
