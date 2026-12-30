# skills-hub

跨项目复用的 skill 唯一真源。宿主项目以 Git submodule 把它固定在 `vendor/skills-hub`，在 `agent/skills` 放指向本仓库的桩；`.cursor/skills`、`.github/skills` 由 junction 指向同一份桩。

- 面向 AI 的规则、目录约定与命令：[AGENTS.md](./AGENTS.md)
- 文档职责一览：[doc/INDEX.md](./doc/INDEX.md)
- 动手步骤（接入项目、升级版本、junction）：[指南-cookbook](./doc/指南-cookbook.md)

安全约束（含禁用 `git clean -xdf`）见 [AGENTS.md](./AGENTS.md) 与 [参考 R13](./doc/参考-reference.md#6-风险与对策)。
