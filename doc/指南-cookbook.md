---
include:
  - 新增 skill
  - 项目启用
  - 升级 bump
  - 退役
  - 私有 skill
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
# description 必须以 `短中文名` 加一个空格开头
python _meta/validate.py
python doc-management/scripts/index_docs.py lint .
git add stm32-can; git commit -m "feat(stm32-can): 初版"
git push
```

## 2. 项目启用（首次接入）

```powershell
# 在已有宿主项目根目录操作
# 1) 添加 submodule
git submodule add https://github.com/xiaolight001/skill-hub.git vendor/skills-hub

# 2) 在 cc switch 里把 vendor/skills-hub 配置为技能来源（人工操作）
#    项目专属 skill 如需可见，把宿主 agent/skills 也配成来源
```

### 新机器 / 干净克隆

```powershell
git clone --recurse-submodules <project-url> <project-dir>
Set-Location <project-dir>

# 已克隆但 submodule 未初始化时使用
git submodule update --init --recursive
```

若 GitHub 私有仓库需要凭据，先完成 Git 凭据认证再初始化 submodule。cc switch 的来源配置不在仓库内，换机器后由人工确认一次。

### 宿主 README

把初始化命令写进项目 README，新环境才不会静默缺技能：

````markdown
共享技能通过 `vendor/skills-hub` Git submodule 引入，由 cc switch 直接指向 `vendor/skills-hub` 作为技能来源。

```powershell
git submodule update --init --recursive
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

只升级一个项目、其余保持旧版，是**正常且期望**的行为（稳定性由 pin 保证）。此流程不依赖子模块检出分支或默认分支名称。

回滚同一条 gitlink：`git -C vendor/skills-hub checkout <old-sha>`，再 `git add vendor/skills-hub` 并提交。

## 4. 退役

hub 侧删目录 + 推送；宿主项目的 submodule bump 后自动消失，cc switch 无需改动。

## 5. 私有 / 项目专属 skill

三类形态都合法，按"是否需要跟上游走"选：

| 形态 | 适用 | 位置 | 更新方式 |
|---|---|---|---|
| **本地实体** | 自己写的、只此一地 | `agent/skills/<name>/SKILL.md` 及资源 | 直接改，随项目提交 |
| **独立 submodule** | 上游有自己的仓库，想跟着上游 | `agent/skills/<name>/`（gitlink） | `git -C agent/skills/<name> pull` 再 bump |
| **资产目录（非 skill）** | 无 `SKILL.md` 的配套文件 | `agent/skills/<name>-ext/` | 随项目 |

规则：

- 私有 skill **不进 hub**；放在宿主 `agent/skills`，在 cc switch 中额外指向该目录即可被工具看到。
- 判断标准见 [`AGENTS.md`](../AGENTS.md)「不要做」：是否依赖上游专属设施，与被几个项目使用无关。`easyeda-api` 是上游 submodule，含 `node_modules`，会被 Hub 的依赖目录校验拒绝 → 私有。
- 若某私有 skill 后来需要多个项目共享，且不依赖宿主专属设施：整体迁进 hub，原项目删除本地副本，并在决策记录里补一条。

## 6. 迁移单个项目（清单与回滚）

**清单**

1. `git rm -r` 旧实体副本（先确认已进 hub）。
2. 按 [§2](#2-项目启用首次接入) 第 1 步添加 submodule。
3. 如项目有私有 skill，保留在 `agent/skills` 并在 cc switch 中额外配置来源。
4. `git rm -r --cached` 掉 `.cursor/skills`、`.github/skills` 里的旧实体副本并删除本地目录。
5. 在 cc switch 里把 `vendor/skills-hub` 配成技能来源（人工操作）。
6. 实机验证一次 skill 命中。
7. 提交并推送。

**回滚**：`git revert` 该次提交 + 恢复实体目录；hub 不受影响。
