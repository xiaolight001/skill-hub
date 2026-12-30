---
include:
  - 背景与目标
  - 关键事实
  - 架构与数据流
  - 来源与版本

exclude:
  - 命名与格式规则
  - 操作步骤
  - 决策理由
  - 实测数据
---

# skills-hub 架构

**改任何部分之前先读这份**：系统由什么组成、三层如何分工、数据怎么流。
不走这里的内容：规则与失败模式见 [`参考-reference.md`](./参考-reference.md)，动手步骤见 [`指南-cookbook.md`](./指南-cookbook.md)，取舍理由见 [`决策-decisions.md`](./决策-decisions.md)。

## 1. 背景

工作区里的项目技术栈跨度大（嵌入式 STM32、EDA、前端、文生图、文档处理）。AI 技能（skill）已经自然生长成跨项目复用的资产，此前处于"复制粘贴"阶段。

> 迁移前的现状体检是时点快照，见 [现状体检](快照-status.md#1-现状体检迁移前快照)。

### 1.1 要解决的问题

| 编号 | 问题 | 现状代价 |
|---|---|---|
| P1 | 同一 skill 存在多份可写副本 | 同一 skill 最多 4 份（`agent` + `.cursor` + `.github` + `.codebuddy`），改一处不会传导到其余副本 |
| P2 | 更新一个 skill 需要在多个项目各做一遍 | 每个使用项目都要手工复制，容易漏 |

### 1.2 目标 / 非目标

**目标**

- G1 单一真源：每个**可复用** skill 只有一份可编辑副本；项目专属 skill 不属于 hub，就地维护。
- G2 零入侵接入：宿主项目不引入 hub 文件，由 cc switch 直接以 GitHub 仓库为技能来源。
- G4 零自研工具链：不引入 lock 文件、安装器、包管理器。

**非目标**

- N1 不做 skill 的运行时隔离/沙箱。
- N2 不做 skill 的市场化分发（他人一键安装）。
- N3 不统一各 AI 工具自身的配置格式（`.cursor` / `.github` / `.codebuddy` 各自保留）。

## 2. 关键事实

| 编号 | 事实 | 影响 |
|---|---|---|
| F1 | 主流实现（含 DSH）是**渐进披露**：system prompt 只含 `name + description`，正文由 `skill` 工具按需加载 | catalog 只付每个 skill 的 name + description |
| F4 | cc switch 以 GitHub 仓库为技能来源，把每个 skill 安装到本机副本并链接进各工具的 skill 目录 | 宿主项目里不需要任何 hub 文件 |
| F5 | `agent/skills` 是多项目约定的扫描根 | hub **不能**挂在这里 |
| F6 | 每个工具只认自己固定的 skill 目录，且基本不支持"额外扫描路径"配置 | 工具适配由 cc switch 统一完成 |

## 3. 架构

```
# <hub-root>、<project-root> 表示任意存放位置，与盘符、用户名、目录层级无关
<hub-root>\                             ← 唯一真源（GitHub，1 个 git 仓库）
├─ agent-experience\SKILL.md            每个 skill 一个顶层目录
├─ doc-management\SKILL.md
├─ doc\                                 项目文档，INDEX.md 由索引模式生成
├─ _meta\                               下划线前缀 = 非 skill 目录
│  └─ validate.py                      内容校验
├─ .gitattributes
├─ .gitignore
├─ AGENTS.md
└─ README.md

<cc-switch-skills>\<name>\SKILL.md       ← cc switch 从 GitHub 安装的本机副本
   └─ ──目录链接──> ~/.copilot/skills\<name>、~/.dsh/skills\<name> 等工具目录

<project-root>\                         ← 消费项目（不含 hub 的任何文件）
└─ agent\skills\                         ← 项目专属 skill（可选）
   ├─ easyeda-api\                       ← 项目专属 skill：独立 submodule
   └─ easyeda-api-ext\                   ← 项目专属资产（无 SKILL.md）
```

cc switch 负责把 GitHub 仓库 `xiaolight001/skill-hub`（以及需要时的宿主 `agent/skills`）配置为技能来源；本仓库不实现 cc switch，宿主项目里不放桩、不建 junction、也不引入 hub 文件。

数据流：cc switch 配置 GitHub 来源 → 安装本机副本并链接进工具目录 → 工具看到每个 skill 的 `name + description` → 命中后由 `skill` 工具加载该副本的 `SKILL.md` 正文。

## 4. 来源与版本

- **来源**：cc switch 直接以 GitHub 仓库 `xiaolight001/skill-hub` 为技能来源，不经过任何宿主仓库内的挂载点。
- **不记录版本**：没有 submodule、`.gitmodules` 或 lock 文件；宿主仓库里既不记录 hub 的提交，也不复制正文。
- **升级**：由 cc switch 侧刷新来源完成，不按项目 pin（[指南 §3](指南-cookbook.md#3-更新来源)）。
- **不进 git 的一步**：cc switch 的来源配置在本机，换机器或新克隆后由人确认一次（[指南 §2](指南-cookbook.md#2-项目启用首次接入)）。
