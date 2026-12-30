---
include:
  - 目录约定
  - 常用命令
  - 新增或修改 skill 的步骤
  - 写 skill 的原则
  - 硬约束
  - 不要做
  - 宿主项目侧

exclude:
  - 具体 skill 的内容
  - 历史决策理由
---

# Skills Hub 使用说明（面向 AI）

跨项目复用的 skill 唯一真源。宿主项目以 Git submodule 形式把它固定在 `vendor/skills-hub`。

## 目录约定

| 路径 | 作用 |
|---|---|
| `<name>/SKILL.md` | 顶层目录 = 一个可复用 skill，`name` 必须等于目录名 |
| `doc/` | 项目文档，按用途分层：`架构-`、`参考-`、`指南-`、`决策-`、`事故-`、`变更史-`、`快照-`、`术语-` 前缀各一份；`doc/INDEX.md` 是职责一览，脚本生成 |
| `_meta/` | 管理脚本与模板，不是 skill |
| `_meta/validate.py` | Hub / 宿主两种范围的内容校验 |
| `_meta/bootstrap_tools.py` | 在宿主项目建/修工具目录 junction |
| `_meta/doctor.py` | 检查 submodule、junction、忽略规则、桩指针 |
| `_meta/shared.py` | bootstrap 与 doctor 共用的 junction 辅助 |
| `_meta/templates/stub.md` | 宿主项目里的指针桩模板 |

## 常用命令

需要 Python 3.9+；低于该版本时脚本打印原因并以退出码 2 结束。命令中的 `python` 指本机解释器，不绑定具体路径。

```powershell
# 在 hub 根校验全部 skill（结构）与文档链接
python _meta/validate.py --scope Hub
python doc-management/scripts/index_docs.py lint .
```

宿主项目侧的初始化、自检与克隆步骤见 [指南 §2](./doc/指南-cookbook.md#2-项目启用首次接入)。

## 新增或修改 skill

1. 在 hub 根建 `<name>/SKILL.md`，frontmatter 只写 `name`、`description`。
2. `name` 用小写字母、数字、连字符，且必须等于目录名。
3. `description` 只写“何时使用”，说明触发场景；不设字数上限，但不要写“怎么做”。
4. 正文用中文书写；命令、API、字段名、模式串、代码块保持英文原样，不翻译。
5. 需要附带脚本或规格时放在同一 skill 目录内，且只用标准库。
6. 跑 `python _meta/validate.py --scope Hub` 与 `python doc-management/scripts/index_docs.py lint .`，通过后再提交。

根索引只在 `doc/` 内启用，skill 目录与 `_meta/` 不参与索引，因此新建 skill 目录不需要任何标记文件。

## 写 skill 时遵循的原则

修改或新增任何 `SKILL.md` 前先读 [`agent-experience`](./agent-experience/SKILL.md)。它规定面向模型的文本如何组织：最小上下文起步、发现路径显式、关键约束前置、输出有界、同一事实只说一次。

本仓库最容易违反的是后两条。同一条规则一旦被复制到架构、参考、指南、README、模板多处，改动时就会留下过期引用（已废止的 D10 曾同时出现在 5 个位置）。改规则前先确认它只在一个地方完整陈述，其余位置只放指针。

## 硬约束

- Hub 技能正文与资源**不得出现盘符绝对路径**（如 `D:\...`）或 `http://localhost`；这类内容换项目即失效。
- 不收录构建产物与无关二进制：`*.pyc`、`node_modules/`、`.venv/`、`__pycache__/`、`*.zip`、`*.ttf`、`*.exe`、`*.dll` 等会被校验拒绝。
- 路径一律相对编写（桩里用 `vendor/skills-hub/<name>/SKILL.md`，脚本里用相对当前工作目录的路径）。
- 从其他项目迁移内容时，用 `git ls-files` / `git archive` 只取**受跟踪**文件，不要整目录复制，避免带入未跟踪的产物。

## 不要做

- 收录门槛不是“被几个项目使用”，而是**是否依赖某个上游专属设施**：不依赖具体仓库结构、内部 CLI 或自有框架的技能才适合进 hub。
- 不要在 Hub 里记录“哪个项目启用了哪些 skill”——启用清单属于宿主项目（`agent/skills` 的桩）。
- 不要把 Python 解释器路径或其他机器相关配置提交进仓库。
- 在宿主项目里不要执行 `git clean -xdf`：Git 会穿透被忽略的 junction，删掉 `agent/skills` 的真实内容。
- 不要手工编辑 `INDEX.md` 这类由 skill 生成的文件。

## 宿主项目侧

宿主只启用本项目会用到的技能，不把 hub 整体镜像进项目。

- **引入方式**：以 Git submodule 固定在 `vendor/skills-hub`，由 `.gitmodules` 记录 path 与 url；不复制文件进项目。
- **启用清单**：只为实际会用到的 skill 建 `agent/skills/<name>/SKILL.md` 桩，`name`、`description` 从 hub 正文逐字复制，正文指向 `vendor/skills-hub/<name>/SKILL.md`。桩集合即启用清单，停用就删桩。
- **工具目录**：`.cursor/skills`、`.github/skills` 是指向 `agent/skills` 的本地 junction；写进 `.gitignore` 并注明由 `bootstrap_tools.py` 重建，不提交。
- **README**：写明初始化命令（`git submodule update --init --recursive` 与 `python vendor/skills-hub/_meta/bootstrap_tools.py`），否则新环境会静默缺少技能。
- **提交前自检**：`python vendor/skills-hub/_meta/doctor.py` 与 `python vendor/skills-hub/_meta/validate.py --scope Project`。步骤见 [指南 §2](./doc/指南-cookbook.md#2-项目启用首次接入)。
