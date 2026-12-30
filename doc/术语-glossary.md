---
include:
  - 核心术语
  - 易混术语的区别

exclude:
  - 操作步骤
  - 决策理由
  - 实施进度
---

# skills-hub 术语表

读其它文档遇到不确定的词时查这里。定义只写"是什么"，不写"怎么做"或"为什么"。
机制细节见 [`架构-architecture.md`](./架构-architecture.md)，规则见 [`参考-reference.md`](./参考-reference.md)。

## 1. 术语

| 术语 | 含义 |
|---|---|
| **hub** | 本仓库。跨项目复用 skill 的唯一真源，即 GitHub 仓库 `xiaolight001/skill-hub` |
| **skill** | 一个顶层目录 + 其中的 `SKILL.md`（frontmatter 含 `name`、`description`） |
| **宿主项目** | 使用 hub 内 skill 的项目，例如 `v2x-sandbox`。仓库里不含 hub 的任何文件 |
| **cc switch** | 本机人工配置的技能来源切换工具；它把 `xiaolight001/skill-hub` 配成来源，把各 skill 安装成本机副本并链接进工具目录。不是本仓库的一部分 |
| **本机副本** | cc switch 从来源安装下来的 skill 目录（`~/.cc-switch/skills/<name>`），工具实际加载的就是它；若其 `SKILL.md` frontmatter 含非法 YAML，工具会静默跳过 |
| **扫描根** | AI 工具查找 skill 的固定目录，例如 `agent/skills`。hub 不能挂在这里 |
| **catalog** | 工具加载到上下文里的 skill 目录，每项只含 `name` + `description` |
| **渐进披露** | 先只给 catalog，命中后才加载正文。skill 机制的基础 |
| **中文短名** | `description` 开头的 `【短中文名】` 前缀，供 catalog 里快速辨识 |
| **领域前缀** | `name` 开头的 `agent-` `ui-` `doc-` `code-` `hw-` `debug-` `test-` `git-` `core-` `media-` `req-` 之一，用于按领域分组 |
| **快照** | 带日期的时点材料，例如实测数据、进度、复核结论。会过期，只作对比基线 |
| **决策记录** | 为什么这么定、否决了什么。只增不改，被取代时保留原文加删除线 |

## 2. 容易混的两对

| 容易混 | 区别 |
|---|---|
| hub 正文 vs 宿主私有 skill | hub 正文在本仓库、是唯一可编辑副本（工具经 cc switch 的本机副本读到它）；宿主私有 skill 在 `agent/skills`，不进 hub |
| 快照 vs 变更记录 | 快照说"某天是什么样"，会被新快照取代；变更记录说"某天改了什么"，只追加 |
