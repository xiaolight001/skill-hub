# Python 桌面映射指南

适用于 Tkinter 与 PyQt / PySide。Qt QSS 之外的其他框架按同一令牌语义映射。

## 令牌读取

- 应用启动时读取 `tokens.json`，按当前主题解析 `{...}` 引用，得到路径到具体值的映射表（如 `semantic.color.primary-default` → `#0039C8`）。
- 主题切换时重新解析 `dark` 或 `light`，刷新样式与关键控件颜色；不得在两处各维护一份色值。
- PyQt / PySide：将解析结果注入 QSS 模板，或转换为 `QColor` / `QPalette`；深浅主题各生成一份 QSS，切换时调用 `app.setStyleSheet()`。
- Tkinter：将解析结果放入主题字典，配置 `ttk.Style` 与 `tk` 控件选项；切换主题时重建 `ttk.Style` 并重新 `configure`。

## 颜色与透明度

- 十六进制值可直接用于 QSS、`QColor` 与 Tk 颜色参数。
- `rgba(...)` 值在 Qt 中可用 `QColor(r, g, b, a)` 或 QSS `rgba()`；在 Tkinter 中不支持透明，需按当前背景色做 alpha 合成后再使用（如 `focus-ring`、`bg-hover`、`bg-mask`）。
- 遮罩 `semantic.color.bg-mask` 用于弹窗背景层；Tkinter 实现遮罩时合成不透明深色背景或使用半透明顶层窗口。

## 字体

- `primitive.font.sans` 是回退栈。按运行平台选择：
  - Windows：`Segoe UI` 优先，中文回退 `Microsoft YaHei`。
  - macOS：`-apple-system` / `SF Pro Text` 优先，中文回退 `PingFang SC`。
  - Linux：`Noto Sans CJK SC` 或发行版默认无衬线字体。
- Qt：`QFont.setFamilies([...])` 可传入回退列表（Qt 6）；字号用 `setPixelSize()` 直接取令牌像素值，避免 pt 换算偏差。
- Tkinter：一个 `Font` 只能指定单一族名，先用 `tkinter.font.families()` 探测首个可用族名；用负数字号表示像素（如 `-14` 对应 `fontSize.md`）。
- 等宽字体使用系统等宽栈；不打包字体文件。

## 圆角与阴影

- Qt：QSS 支持 `border-radius`；阴影使用 `QGraphicsDropShadowEffect`，按 `semantic.shadow.*` 的模糊半径与偏移近似，深色主题阴影透明度更高。
- Tkinter：原生控件不支持圆角与阴影；用 `Canvas` 自绘关键容器，或接受直角并保持颜色、边框与间距一致，不强行仿制阴影。

## 状态映射

| 令牌语义 | QSS / Qt | Tkinter |
|---|---|---|
| 默认 | 基础规则 | `style.configure` |
| hover | `:hover` | `style.map` 的 `active` |
| 按下 | `:pressed` | `style.map` 的 `pressed` |
| 禁用 | `:disabled` | `state="disabled"` 与 `style.map` |
| 聚焦 | `:focus` / `:focus-visible` | 绑定 `<FocusIn>` 切换边框或高亮 |
| 选中 | `:checked` / `QPalette.Highlight` | `style.map` 的 `selected` |
| 半选 | `:indeterminate` | 自绘 Canvas 或三态 `Checkbutton` 近似 |

- 选中背景取 `semantic.color.bg-selected`，选中文字取 `primary-text`；进度条、滑块应与令牌一致。
- 状态变化需同时覆盖控件与其图标，避免仅改文字颜色。

## 尺寸与布局

- 内边距、外边距直接取 `primitive.spacing.*` 的像素值；控件高度取 `primitive.size.control-sm/md/lg`。
- 高 DPI：Qt 6 默认启用缩放，按设备像素比换算；Tkinter 用 `tk.call("tk", "scaling", ...)` 适配，不写死窗口尺寸。
- 布局中的间距、圆角、控件高度均从令牌读取，不出现魔法数字。

## 控件对照

| 控件 | PyQt / PySide | Tkinter |
|---|---|---|
| 按钮 | `QPushButton` + QSS | `ttk.Button` + `style.map` |
| 输入框 | `QLineEdit` / `QTextEdit` | `ttk.Entry` / `tk.Text` |
| 下拉 | `QComboBox` | `ttk.Combobox` |
| 复选 / 单选 | `QCheckBox` / `QRadioButton` | `ttk.Checkbutton` / `ttk.Radiobutton` |
| 开关 | 自绘或 `QCheckBox` 定制 QSS | `ttk.Checkbutton` 定制样式或 Canvas 自绘 |
| 滑块 | `QSlider` + QSS | `ttk.Scale` |
| 表格 / 树 | `QTableView` / `QTreeView` | `ttk.Treeview` |
| 对话框 | `QDialog` + 遮罩 | `tk.Toplevel` + `grab_set()` |
| 提示 | `QToolTip` / 自绘 Toast | 自绘无边框 `Toplevel` |
