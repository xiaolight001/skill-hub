---
include:
  - 背景与目标
  - 关键事实
  - 三层职责与数据流
  - 挂载与版本
  - 按需暴露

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
| P3 | 集中到 hub 后，无关 skill 会干扰选择 | 全量登记会稀释选择准确率 |

### 1.2 目标 / 非目标

**目标**

- G1 单一真源：每个**可复用** skill 只有一份可编辑副本；项目专属 skill 不属于 hub，就地维护。
- G2 内嵌即用：项目以原生 git 语义引入，可独立 `pull` / `push`，宿主记录版本点。
- G3 按需暴露：项目只把用到的 skill 暴露给 AI，catalog 成本与该项目实际需求成正比。
- G4 零自研工具链：不引入 lock 文件、安装器、包管理器。

**非目标**

- N1 不做 skill 的运行时隔离/沙箱。
- N2 不做 skill 的市场化分发（他人一键安装）。
- N3 不统一各 AI 工具自身的配置格式（`.cursor` / `.github` / `.codebuddy` 各自保留）。

## 2. 关键事实

| 编号 | 事实 | 影响 |
|---|---|---|
| F1 | 主流实现（含 DSH）是**渐进披露**：system prompt 只含 `name + description`，正文由 `skill` 工具按需加载 | 只暴露项目实际需要的 skill |
| F2 | 全量正文不应被一次性注入 | 绝不能把 hub 目录暴露为扫描根 |
| F3 | 指针桩模式已在用，且每个约 0.3 KB | 可直接制度化，迁移成本≈0 |
| F4 | submodule 的 gitlink 天然记录 commit | 无需再发明 lock 文件 |
| F5 | `agent/skills` 是多项目约定的扫描根 | hub **不能**挂在这里 |
| F6 | 每个工具只认自己固定的 skill 目录，且基本不支持"额外扫描路径"配置 | 工具适配只有三种物理手段：复制 / 链接 / 指路 |

## 3. 架构

```
# <hub-root>、<project-root> 表示任意存放位置，与盘符、用户名、目录层级无关
<hub-root>\                             ← 唯一真源（GitHub，1 个 git 仓库）
├─ agent-experience\SKILL.md            每个 skill 一个顶层目录
├─ doc-management\SKILL.md
├─ doc\                                 项目文档，INDEX.md 由索引模式生成
├─ _meta\                               下划线前缀 = 非 skill 目录
│  ├─ validate.py                      内容校验
│  ├─ bootstrap_tools.py               建 junction
│  ├─ doctor.py                        检查 junction/桩/hub 状态
│  ├─ shared.py                        上面两个脚本共用的 junction 辅助
│  └─ templates\stub.md
├─ .gitattributes
├─ .gitignore
├─ AGENTS.md
└─ README.md

<project-root>\                         ← 消费项目
├─ vendor\skills-hub\                    ← submodule（整仓固定到某个 commit）
│  └─ runtime-debug\SKILL.md             （正文，AI 按需读取）
├─ agent\skills\                         ← 唯一桩层（实体文件，提交）
│  ├─ runtime-debug\SKILL.md             ← 桩，直指 hub
│  ├─ easyeda-api\                       ← 项目专属 skill：独立 submodule，不是桩
│  └─ easyeda-api-ext\                   ← 项目专属资产（无 SKILL.md）
├─ .cursor\skills   → junction → agent\skills
└─ .github\skills   → junction → agent\skills
```

三者关系：**junction 只负责"让每个工具看到同一份桩"；桩负责"按需指向 hub 正文"；hub 负责"存正文"。** 三层各管一件事，互不越界。

数据流：AI 只见桩（name + description） → 命中后读桩 → 桩指到 `vendor/skills-hub/<name>/SKILL.md` → 加载正文。项目专属 skill 则是"桩位直接是实体"，少一跳。

## 4. 挂载与版本

```bash
git submodule add <hub-url> vendor/skills-hub   # hub-url 与后续步骤见 指南「项目启用」
```

- 宿主仓库的 gitlink **就是 lock**：初始化 submodule 后精确复现记录的 hub commit。
- **默认不配** `submodule.<name>.branch`，不跑 `update --remote`。升级是显式决策，不是后台漂移。
- 因此**分支名（`main` / `master`）不进入任何配置**：远程仓库的默认分支是什么就跟着什么，不硬编码。
- 新克隆后还有一步不进 git 的动作：建 junction（[多工具适配](指南-cookbook.md#6-多工具适配junction)）。这是本方案唯一"仓库外状态"，用 `doctor` 兜底。

## 5. 按需暴露

项目只为实际使用的 hub skill 建立桩；不要把 hub 根目录作为工具的扫描根。
