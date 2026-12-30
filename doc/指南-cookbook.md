---
include:
  - 新增 skill
  - 项目启用
  - 升级 bump
  - 退役
  - 私有 skill
  - 多工具 junction
  - 迁移单个项目与回滚

exclude:
  - 架构说明
  - 规则与失败模式
  - 决策理由
---

# skills-hub 指南

**要动手做某件事时读这份**：每节是可执行步骤，末尾给验证命令。
不走这里的内容：规则见 [`参考-reference.md`](./参考-reference.md)，为什么这么规定见 [`决策-decisions.md`](./决策-decisions.md)。

## 1. 新增 skill（在 hub）

```powershell
cd <hub-root>
# 手工创建 stm32-can/SKILL.md，frontmatter 与正文按 参考-reference.md 的「目录与命名约束」填写
python _meta/validate.py --scope Hub
python doc-management/scripts/index_docs.py lint .
git add stm32-can; git commit -m "feat(stm32-can): 初版"
git push
```

## 2. 项目启用（首次接入）

```powershell
# 在已有宿主项目根目录操作
# 1) 添加 submodule
git submodule add https://github.com/xiaolight001/skill-hub.git vendor/skills-hub

# 2) 只挑本项目会用到的 skill，按 _meta/templates/stub.md 建桩
#    桩的 name / description 与 hub 正文逐字一致，不批量镜像 hub 目录

# 3) 把工具目录改成 junction（旧实体副本先按 [§7 迁移清单](#7-迁移单个项目清单与回滚) 处理）
python vendor/skills-hub/_meta/bootstrap_tools.py

# 4) 自检
python vendor/skills-hub/_meta/doctor.py
```

`.gitignore` 追加：

```gitignore
# Local junctions to agent/skills; recreated by vendor/skills-hub bootstrap.
.cursor/skills/
.github/skills/
```

#### 新机器 / 干净克隆

```powershell
git clone --recurse-submodules <project-url> <project-dir>
Set-Location <project-dir>

# 已克隆但 submodule 未初始化时使用
git submodule update --init --recursive

python vendor/skills-hub/_meta/bootstrap_tools.py
python vendor/skills-hub/_meta/doctor.py
python vendor/skills-hub/_meta/validate.py --scope Project
```

首次 bootstrap 前需确认宿主的 `agent/skills` 已存在，且工具目录下旧实体副本已按迁移 checklist 处理。若 GitHub 私有仓库需要凭据，先完成 Git 凭据认证再初始化 submodule。

#### 宿主 README

把初始化命令写进项目 README，新环境才不会静默缺技能：

````markdown
共享技能通过 `vendor/skills-hub` Git submodule 引入，项目启用的技能桩放在 `agent/skills`。

```powershell
git submodule update --init --recursive
python vendor/skills-hub/_meta/bootstrap_tools.py
```
````

## 3. 升级（bump）

```powershell
# 在宿主仓库根目录执行；子模块通常处于 detached HEAD，不使用 git pull
git -C vendor/skills-hub fetch origin
git -C vendor/skills-hub log --oneline --all --decorate -n 20
# 从已 fetch 的提交中选定并检出一个明确的 commit SHA
git -C vendor/skills-hub checkout <chosen-sha>

# 宿主仓库审阅 gitlink 变化后记录新版本
git diff --submodule=log -- vendor/skills-hub
git add vendor/skills-hub
git commit -m "chore(skills): bump to <chosen-sha>"
```

只升级一个项目、其余保持旧版，是**正常且期望**的行为（稳定性由 pin 保证）。此流程不依赖子模块检出分支或默认分支名称；bump 不影响 junction（目标路径不变）。

回滚同一条 gitlink：`git -C vendor/skills-hub checkout <old-sha>`，再 `git add vendor/skills-hub` 并提交。

## 4. 退役

hub 侧删目录 + 推送；各项目删桩。未删桩的项目由 validate 报"桩指向不存在"，立即暴露。

## 5. 私有 / 项目专属 skill

两类形态都合法，按"是否需要跟上游走"选：

| 形态 | 适用 | 位置 | 更新方式 |
|---|---|---|---|
| **本地实体** | 自己写的、只此一地 | `agent/skills/<name>/SKILL.md` 及资源 | 直接改，随项目提交 |
| **独立 submodule** | 上游有自己的仓库，想跟着上游 | `agent/skills/<name>/`（gitlink） | `git -C agent/skills/<name> pull` 再 bump |
| **资产目录（非 skill）** | 无 `SKILL.md` 的配套文件 | `agent/skills/<name>-ext/` | 随项目 |

规则：

- 私有 skill **不进 hub、不写桩**，与 hub 桩共存于 `agent/skills`；经 junction 自动对所有工具可见。
- 判断标准见 [`AGENTS.md`](../AGENTS.md)「不要做」：是否依赖上游专属设施，与被几个项目使用无关。`easyeda-api` 是上游 submodule，含 `node_modules`，会被 Hub 的依赖目录校验拒绝 → 私有。
- 若某私有 skill 后来需要多个项目共享，且不依赖宿主专属设施：整体迁进 hub，原项目改成桩，并在决策记录里补一条。

## 6. 多工具适配（junction）

#### 建立

```powershell
# 在项目根执行；junction 存的是绝对路径（reparse point 语义），用 %CD% 显式给全
cmd /c mklink /J .cursor\skills "%CD%\agent\skills"
cmd /c mklink /J .github\skills "%CD%\agent\skills"
```

或直接用 `python vendor/skills-hub/_meta/bootstrap_tools.py`（幂等，已存在则跳过）。

#### 验证

```powershell
(Get-Item .cursor\skills).LinkType    # Junction
(Get-Item .cursor\skills).Target      # 形如 Global\<盘符>:\<proj>\agent\skills（带命名空间前缀）
git check-ignore -v .cursor/skills    # 必须命中 .gitignore
```

#### 纪律

- junction **不提交**，只提交 `agent/skills` 里的桩；`.cursor/skills`、`.github/skills` 进 `.gitignore`。
- 删除联接点用 `cmd /c rmdir .cursor\skills`（只删链接本身）；**不要**用 `Remove-Item -Recurse`——PS 5.1 下会对 junction 弹确认，某些写法还会穿透到目标内容。
- **禁止 `git clean -xdf`**：git 会把 junction 当普通目录穿透，`-x` 会删掉被忽略的 junction 及其指向的内容（= 删掉 `agent/skills` 里的桩和私有 skill）。需要清理时用 `git clean -fd`（不带 `-x`）。
- **仓库搬家/重命名后必须重跑 bootstrap**：junction 存的是绝对路径，路径变了就是断链，工具会静默看不到 skill。`doctor` 会比对 `Target` 与实际 `agent/skills` 路径。
- 需要支持新工具时，先确认其 skill 目录和 junction 行为，再更新 `vendor/skills-hub/_meta/shared.py` 的 `TOOL_ROOTS`。

## 7. 迁移单个项目（清单与回滚）

**清单**

1. `git rm -r` 旧实体副本（先确认已进 hub）。
2. 按 [§2](#2-项目启用首次接入) 第 1 步添加 submodule。
3. 按需落桩。
4. **删除** `.cursor/skills`、`.github/skills` 的实体内容（含旧桩），`git rm -r --cached` 后 `.gitignore` 掉。
5. `bootstrap_tools.py` 建 junction。
6. `doctor` + 每个工具实机验证一次 skill 命中。
7. 提交并推送。

**回滚**：`git revert` 该次提交 + 删除 junction + 恢复实体目录；hub 不受影响。
