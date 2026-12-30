# 数据展示

## 卡片 Card

- 容器：背景 `bg-elevated`，边框 1px `border-subtle`，圆角 `card.radius`，阴影 `shadow.sm`，内边距 `card.padding`，内容间距 `card.gap`。
- 标题使用卡片标题角色；副标题或描述使用辅助说明角色。
- 右上角可放标签、徽标或仅图标按钮，与标题同行对齐。
- 可点击卡片：悬停时阴影升为 `shadow.md`、边框 `border-default`，整体上移 1px。
- 底部操作区统一右对齐或左对齐，按钮间距 `spacing.2`。
- 规则：卡片内不再嵌套卡片；同一列表内卡片结构保持一致。

## 表格 Table

- 容器：圆角 `table.radius`，边框 1px `border-subtle`，超出裁剪或横向滚动；外层不得再叠加卡片阴影。
- 表头：背景 `bg-surface`，文字 `text-secondary`，字号 `fontSize.xs`，字重 `fontWeight.medium`，不换行。
- 单元格：内边距 `table.cell-padding-y` / `table.cell-padding-x`，字号 `fontSize.sm`，行底部边框 `border-subtle`。
- 行状态：悬停背景 `bg-hover`；选中行背景 `bg-selected`；不使用斑马纹。
- 对齐：文本左对齐，数值右对齐并使用等宽数字（`font-variant-numeric: tabular-nums`），操作列右对齐。
- 操作列：优先使用 `link` 或 `ghost` 按钮，最多展示 2 个直接操作，其余收进菜单。
- 空数据：在表格主体内嵌 Empty，不用空行占位；加载中使用骨架行。
- 规则：表头文案简短且为名词；列数超过 6 列时允许横向滚动，首列可固定。

## 树形控件 Tree

- 列表：项高 `tree.item-height`，圆角 `tree.item-radius`，水平内边距 `spacing.2`，字号 `fontSize.sm`。
- 层级缩进每级 `spacing.5`；层级引导线 1px、颜色 `border-subtle`（可选）。
- 展开箭头 `size.icon-sm`，折叠时旋转 -90°。
- 状态：悬停背景 `bg-hover`；选中使用导航选中。
- 节点图标使用弱化图标 `size.icon-sm`；选中时图标跟随文字色。
- 异步加载子节点时，在箭头位置显示 `size.icon-sm` 的 Spinner；多选树在节点左侧放置 Checkbox，父节点支持半选。
- 规则：空节点不显示展开箭头；整行可点击选中，箭头点击仅负责展开与折叠。
