# 表单控件

## 输入框 Input

- 尺寸：高 `control.height-sm/md/lg`（默认 md），水平内边距 `control.padding-x`，圆角 `control.radius`，字号 `control.font-size`。
- 颜色：背景 `bg-elevated`，文字 `text-primary`，占位符 `text-tertiary`，边框 `border-default`。
- 状态：悬停边框 `border-strong`；聚焦边框 `border-focus`，外发光 `focus-ring`；错误边框 `danger-default`，聚焦外发光 `danger-ring`；禁用使用禁用组合。
- 结构：标签在上，字号 `fontSize.sm`、字重 `fontWeight.medium`，与控件间距 `spacing.2`；辅助说明使用标注角色；错误信息使用 `fontSize.xs`，颜色 `danger-default`。
- 前缀图标位于左侧，使用弱化图标 `size.icon-sm`，与输入文字间距 `spacing.2`；必填项在标签右侧显示 `danger-default` 星号，选填项不标注。
- 规则：占位符只给格式示例，不代替标签；输入框宽度占满表单项，不按文案长度收缩。

## 多行输入 Textarea

- 继承输入框视觉令牌；最小高度 `spacing.12`，默认高度约 88px。
- 内边距垂直 `spacing.2`、水平 `spacing.3`，行高 `lineHeight.normal`。
- 允许垂直拖拽缩放，禁止水平缩放；右下角缩放柄颜色继承边框。
- 超过 5 行显示字数统计，使用标注角色。

## 数字输入 Number Input

- 外观继承输入框；隐藏浏览器原生数字箭头，使用自绘步进按钮，避免各平台箭头样式不一致。
- 步进区位于输入框右侧，宽 `spacing.6`，上下按钮各占一半高度，以 1px `border-subtle` 与输入区分隔；输入框右侧内边距取 `spacing.8`。
- 步进图标使用 `size.icon-sm`，颜色 `text-tertiary`；悬停背景 `bg-hover`、图标 `text-primary`；到达 `min` / `max` 或输入框禁用时按钮不可用，颜色 `text-disabled`。
- 点击步进按 `step` 增减；输入为空时步进到 `min`（未设 `min` 时为 0）；按当前值与 `step` 的小数位精度格式化，避免 `0.1 + 0.2` 类浮点误差；直接输入时实时更新按钮可用状态。
- 输入规则与输入框一致；必须声明 `min` / `max` / `step`，默认值应落在范围内。

## 下拉选择 Select

- 触发器与输入框一致，右侧箭头使用弱化图标 `size.icon-sm`，展开时旋转 180°。
- 展开面板沿用 `navigation.md` 的 Menu 面板、选项与已选样式，宽度与触发器一致，最大高度 320px，超出滚动。
- 触发方式：点击、Enter 或方向键打开；方向键移动选项，Enter 选择，Esc 或点击外部关闭。
- 多选值以 Tag 形式放在触发器内，超出宽度换行；标签间距 `spacing.1`。
- 禁用态与输入框一致。

## 复选框 Checkbox

- 尺寸 `checkbox.size`，圆角 `checkbox.radius`，未选中边框 `border-strong`。
- 选中与半选使用主填充，边框同为 `primary-default`。
- 悬停未选中时边框取 `primary-default`；禁用背景 `bg-subtle`、边框 `border-default`。
- 标签位于右侧，间距 `spacing.2`，字号 `fontSize.md`；多选组垂直间距 `spacing.3`，或水平间距 `spacing.5`。
- 点击热区覆盖整行（标签可点）；半选状态仅用于父级全选场景。

## 单选框 Radio

- 尺寸 `radio.size`，圆形，未选中边框 `border-strong`。
- 选中：边框 `primary-default`，中心圆点直径 6px、颜色 `primary-default`。
- 状态与 Checkbox 相同；同组互斥，默认至少选一项（除非业务允许清空）。
- 选项不超过 5 个时水平排列，超过则垂直排列。

## 开关 Switch

- 轨道宽 `switch.width`、高 `switch.height`，圆角 `radius.full`；滑块直径 `switch.thumb`，背景 `on-primary`，阴影 `shadow.sm`。
- 关闭背景 `border-strong`，开启背景 `primary-default`；滑块位移 2px 边距。
- 切换使用通用状态动效规则；标签位于右侧，间距 `spacing.2`；禁用轨道取 `bg-subtle`，滑块取 `border-default`，不降低整体透明度。
- 切换立即生效，若操作不可撤销需在旁给出说明。

## 滑块 Slider

- 轨道高 `slider.track-height`，背景 `border-default`；已选区间背景 `primary-default`；圆角 `radius.full`。
- 滑块直径 `slider.thumb-size`，背景 `on-primary`，边框 2px `primary-default`，阴影 `shadow.sm`。
- 拖拽中滑块可放大至 18px（仅视觉放大，不改变布局）。
- 当前值显示在右侧或滑块上方，`fontSize.sm` + `text-secondary`；离散档位需给出刻度说明。

## 日期时间选择 DatePicker / DateTimePicker

- 触发器与输入框一致，配日历图标 `size.icon-sm`。
- 面板：背景 `bg-elevated`，圆角 `radius.xl`，阴影 `shadow.lg`，内边距 `spacing.4`，边框 `border-default`。
- 头部：月份标题字重 `fontWeight.medium`，两侧上/下月为仅图标按钮（ghost，sm）。
- 星期行使用标注角色，七列等宽。
- 日期格：尺寸 `datepicker.cell-size`，圆角 `datepicker.radius`；悬停背景 `bg-hover`；选中使用主填充；当天文字 `primary-text` 且字重 `fontWeight.medium`；非本月日期文字 `text-tertiary`。
- 日期区间：起止日使用主填充，区间内日期使用主弱填充。
- 时间选择：小时与分钟各用一个 Select，位于日期网格下方，间距 `spacing.3`；需要秒时再增加一列。
- 面板最大宽度 320px；关闭后再次打开保留已选值。

## 上传 Upload

- 拖拽区：圆角 `upload.radius`，背景 `bg-surface`，1px 虚线边框 `border-strong`，内边距 `spacing.6`，内容居中。
- 拖拽悬停中：边框 `primary-default`，背景 `primary-subtle`。
- 内容：上传图标使用弱化图标 `size.icon-lg`；主文案使用正文角色；格式与大小限制提示使用标注角色。
- 文件列表：每项高度不小于 `spacing.10`，圆角 `radius.md`，悬停背景 `bg-hover`；进度使用 Progress 令牌；失败项边框或图标取 `danger-default`，并给出重试操作。
- 规则：限制条件必须在拖拽区内声明；上传中不允许重复选择同一文件触发二次提交。

## 表单 Form

- 布局：标签顶对齐；表单项垂直间距 `spacing.4`，分组间距 `spacing.8`。
- 列数：默认单列；宽度不小于 720px 时可用两列，列间距 `spacing.4`；窄屏始终单列。
- 校验时机：失焦时校验并展示错误，提交时校验全部；错误文案说明修复方式，不使用“格式错误”等模糊表述。
- 提交中：主按钮进入 loading 并禁用，避免重复提交；成功或失败结果通过 Toast 或提示条反馈。
- 控件宽度与栅格对齐，同一行控件的标签与输入框基线一致。
