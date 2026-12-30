# 基础元素

通用排版、图标与状态规则见 `../foundations.md`。

## 按钮 Button

变体：`primary`、`secondary`、`ghost`、`danger`、`link`。

| 尺寸 | 高度 | 水平内边距 | 字号 | 图标 |
|---|---|---|---|---|
| sm | `size.control-sm` | `spacing.3` | `fontSize.sm` | `size.icon-sm` |
| md（默认） | `size.control-md` | `spacing.4` | `fontSize.md` | `size.icon-sm` |
| lg | `size.control-lg` | `spacing.5` | `fontSize.md` | `size.icon-md` |

- 容器：圆角 `button.radius`，内容间距 `spacing.2`，字重 `button.font-weight`；无图标时文本居中。
- 变体配色：
  - `primary`：背景 `primary-default`，悬停 `primary-hover`，按下 `primary-active`，前景 `on-primary`。
  - `secondary`：背景 `bg-elevated`，悬停 `bg-hover`，按下 `bg-active`，前景 `text-primary`，边框 `border-default`。
  - `ghost`：透明背景，悬停 `bg-hover`，按下 `bg-active`，文字 `text-secondary`，悬停文字 `text-primary`。
  - `danger`：背景 `danger-default`，悬停 `danger-hover`，前景 `on-primary`。
  - `link`：无背景、无内边距、高度自适应，文字 `text-link`。
- 禁用：使用禁用组合，边框 `border-subtle`。
- loading：保持原宽度与原变体配色，仅禁止重复触发；图标位替换为 `size.icon-sm` 的 Spinner，文案不变。
- 仅图标按钮为正方形，边长等于对应尺寸高度。
- 规则：同一视觉区域最多一个 `primary`；破坏性操作使用 `danger` 并配二次确认；文案用动宾结构（如“保存更改”），不用“确定”“提交”，表单主按钮可用“保存”；禁用时在附近说明原因，不得以禁用替代错误提示。

## 链接 Link

- 行内链接取 `text-link`，继承所在文本字号与字重；悬停取 `primary-hover` 并加下划线。
- 独立操作链接使用 `fontWeight.medium`，不加下划线；已访问链接不使用额外颜色。

## 标签 Tag

- 尺寸：高 `tag.height`，水平内边距 `tag.padding-x`，字号 `tag.font-size`，圆角 `tag.radius`。
- 变体配色（背景 / 文字）：`neutral` 取 `bg-subtle` / `text-secondary`；`primary` 取 `primary-subtle` / `primary-text`；`success` 取 `success-subtle` / `success-text`；`warning` 取 `warning-subtle` / `warning-text`；`danger` 取 `danger-subtle` / `danger-text`。
- 可关闭标签右侧放 `size.icon-sm` 关闭图标，悬停取 `text-secondary`；文案不超过 6 个字符，用于分类或状态摘要，不承担操作。

## 徽标 Badge

- 数字徽标：高 `badge.height`，最小宽 `badge.min-width`，圆角 `radius.full`，背景 `danger-default`，文字 `on-primary`，字号 `badge.font-size`；超过 99 显示 `99+`。
- 红点徽标：直径 `spacing.2`，无文字；附着在图标或头像右上角，偏移为徽标尺寸的 1/4，不单独作为状态说明。

## 分割线 Divider

- 水平：1px `border-subtle`，上下间距 `spacing.4`。
- 垂直：高 `spacing.4`，左右间距 `spacing.3`。
- 带文字：文字使用标注角色，两侧线条等宽。

## 分栏 Split

- 容器圆角 `radius.lg`，背景 `bg-canvas` 或 `bg-surface`，不得两侧各画边框。
- 分隔条 1px `border-subtle`，悬停与拖拽中为 `border-strong`，可拖拽区域宽度不小于 `spacing.3`。
- 窄屏（小于 768px）改为上下堆叠或单栏切换，不保留无法拖拽的窄分栏。
