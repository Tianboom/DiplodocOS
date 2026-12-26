# UI 美化指南（给其他 AI / 开发者）

> 目标：在不破坏现有功能的前提下，统一美化界面（配色、字体、间距、按钮、表格、节点图）。
> 技术栈：**PySide6（Qt6）+ NodeGraphQt 0.6.44**。
> 本文档只讲“怎么安全地改 UI”，业务逻辑见 `plan.md`。

---

## 0. 三条硬约束（先读，违反会出问题）

1. **不要改 `main.py` 的 import 顺序**：必须先 `QApplication`，再 `from app.ui.main_window import MainWindow`。
   `pyautogui` 在 import 时会调用 `SetProcessDPIAware()`，抢在 Qt 之前会导致 DPI 警告。
2. **不要在子线程里碰 Qt 控件**。后台线程通过信号回主线程（现有 `MainWindow.log_message`、`GraphRunner.progress` 等）。
3. **不要重命名**被业务代码引用的控件属性/方法（见第 5 节清单），也不要改 NodeGraphQt 的节点标识 `flow.*` 和属性键 `step_json` / `condition_json`。

---

## 1. 界面文件地图

| 文件 | 负责的界面 |
|---|---|
| `app/ui/main_window.py` | 主窗口、页签、日志区、状态栏、菜单栏、系统托盘 |
| `app/ui/account_panel.py` | 「账号管理」页 |
| `app/ui/timetable_panel.py` | 「课程表」页 + `CellEditDialog` |
| `app/ui/flow_graph_panel.py` | 「流程(节点)」页、节点类、`IfEditDialog` |
| `app/ui/step_edit_dialog.py` | 步骤编辑弹窗 `StepEditDialog` |
| `app/ui/log_panel.py` | 底部日志控件 |

---

## 2. 当前界面结构（便于定位）

### 主窗口 `MainWindow`
```
QMainWindow
├── menuBar「后台」→ 隐藏到后台 / 退出
├── central: QSplitter(Vertical)
│   ├── QTabWidget: self.tabs
│   │   ├── 账号管理: self.account_panel
│   │   ├── 课程表:   self.timetable_panel
│   │   └── 流程(节点): self.flow_panel
│   └── 日志: self.log_panel
└── statusBar：北京时间 / 账号数 / 待登录
```

### 账号管理 `AccountPanel`
- 按钮：`btn_import`、`btn_add`、`btn_remove`、`btn_clear`
- 表格：`table`（2 列：号码、科目；可双击编辑）
- 信号：`accounts_changed`

### 课程表 `TimetablePanel`
- `combo_profile`：单选执行课表
- `btn_add_temp`、`btn_import`
- `lbl_status`、`btn_start`、`btn_stop`、`lbl_hint`
- `table`：第 0 行表头，第 1~9 行是 9 节课；格子颜色在 `_update_cell_item()` 里
- 弹窗 `CellEditDialog`：`subject_combo`、`time_edit`、`enabled_chk`

### 流程(节点) `FlowGraphPanel`
- 顶栏按钮（在 `_build_ui` 的循环里创建，未保存为属性）：
  `＋开始 / ＋步骤 / ＋IF / ＋结束 / 编辑选中 / 删除选中 / 自动排列 / 保存流程`
- 第二行：`chk_use_for_schedule`（遗留开关）、`chk_f8`、`lbl_hint`、
  `btn_record_start`、`btn_record_stop`、`lbl_record`、`btn_run`、`btn_stop`
- 画布：`self.graph`（NodeGraphQt `NodeGraph`），`self.graph.widget` 是嵌入的控件
- 节点类：`StartNode`、`StepNode`、`IfNode`、`EndNode`（都在本文件）
- 弹窗：`IfEditDialog`、`StepEditDialog`（后者在 `step_edit_dialog.py`）

### 日志 `LogPanel`
- `text`：只读 `QTextEdit`（当前有内联字体样式）

---

## 3. 样式入口（推荐做法）

### 3.1 新建主题文件
创建 `app/ui/theme.py`：

```python
STYLESHEET = """
QWidget { font-family: "Microsoft YaHei", "Segoe UI"; font-size: 13px; color: #1F2328; }
QMainWindow, QDialog { background: #F5F7FA; }
QTabWidget::pane { border: 1px solid #D0D7DE; border-radius: 8px; background: #FFFFFF; }
QTabBar::tab { background: transparent; padding: 8px 18px; margin-right: 4px;
               border-radius: 6px; color: #57606A; }
QTabBar::tab:selected { background: #2F6FED; color: #FFFFFF; }
QTabBar::tab:hover:!selected { background: #EEF3FF; }
QPushButton { background: #FFFFFF; border: 1px solid #D0D7DE; border-radius: 6px;
              padding: 6px 12px; }
QPushButton:hover { background: #EEF3FF; border-color: #2F6FED; }
QPushButton:pressed { background: #DCE7FF; }
QPushButton:disabled { color: #8C959F; background: #F6F8FA; }
QPushButton#primaryButton { background: #2F6FED; color: #FFFFFF; border: none; }
QPushButton#primaryButton:hover { background: #1F5DD6; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTimeEdit {
    background: #FFFFFF; border: 1px solid #D0D7DE; border-radius: 6px; padding: 4px 8px;
}
QTableWidget { background: #FFFFFF; gridline-color: #E5E7EB;
               border: 1px solid #D0D7DE; border-radius: 6px; }
QHeaderView::section { background: #F6F8FA; color: #57606A; padding: 6px;
                       border: none; border-bottom: 1px solid #E5E7EB; }
QTextEdit { background: #FFFFFF; color: #1F2328; border: 1px solid #D0D7DE; border-radius: 6px; }
QStatusBar { background: #F6F8FA; color: #57606A; }
QMenu { background: #FFFFFF; border: 1px solid #D0D7DE; }
QMenu::item:selected { background: #EEF3FF; }
QCheckBox { spacing: 6px; }
"""
```

### 3.2 应用主题
在 `main.py` 创建 `QApplication` 之后、创建窗口之前：

```python
app = QApplication(sys.argv)
app.setApplicationName("定时自动登录软件")
app.setStyle("Fusion")                 # 统一不同 Windows 主题下的外观
from app.ui.theme import STYLESHEET
app.setStyleSheet(STYLESHEET)
from app.ui.main_window import MainWindow
```

> 必须保持“先 QApplication 再 import 业务模块”的顺序；`theme.py` 只是字符串，放在
> QApplication 之后导入是安全的。

### 3.3 局部样式
- 可对单个控件 `widget.setStyleSheet("...")`，但会覆盖全局 QSS 的对应属性。
- 给特殊按钮设置 `objectName` 再写选择器，例如：
  ```python
  self.btn_start.setObjectName("primaryButton")
  ```
  `QPushButton#primaryButton { ... }`。

---

## 4. 分模块美化建议

### 4.1 主窗口
- 页签、分割条、状态栏、菜单栏用全局 QSS。
- 日志区高度在 `splitter.setSizes([580, 180])`，可调。
- 可给页签加图标：`self.tabs.addTab(widget, QIcon(...), "账号管理")`。

### 4.2 账号管理
- 按钮统一用 QSS；「导入」可设 `objectName("primaryButton")` 突出。
- 表格列宽：`self.table.horizontalHeader().setStretchLastSection(True)` 已开。

### 4.3 课程表
- **格子颜色**在 `timetable_panel._update_cell_item()` 里写死：
  - 空：`#f5f5f5` / 字 `#999999`
  - 特殊启用关闭：`#eeeeee` / `#999999`
  - 正常：`#e8f5e9` / `#1b5e20`
  改成主题色时，改这里的 `QColor(...)` 即可（不要改逻辑判断）。
- 行高在 `_rebuild()`：`setRowHeight(row, 42)`；表头 `ROW_HEADER` 高度 40。
- 列宽：`setColumnWidth(0, 92)` 和每个列的 92/108。

### 4.4 流程(节点) —— NodeGraphQt
节点/连线是 QGraphicsItem 自绘，**QSS 样式不了它们**，要用 NodeGraphQt API：

```python
from NodeGraphQt.constants import PipeLayoutEnum, ViewerEnum

# 画布背景 / 网格 / 连线样式（在 FlowGraphPanel._build_ui 里 graph 创建后调用）
self.graph.set_background_color(245, 247, 250)
self.graph.set_grid_color(224, 228, 234)
self.graph.set_grid_mode(ViewerEnum.GRID_DISPLAY_DOTS.value)
self.graph.set_pipe_style(PipeLayoutEnum.CURVED.value)
```

**节点颜色**（建议按类型区分）：
```python
# 在节点类 __init__ 里，或创建节点后设置
start_node.set_color(46, 125, 50)    # 绿
step_node.set_color(47, 111, 237)    # 蓝
if_node.set_color(230, 126, 34)      # 橙
end_node.set_color(120, 130, 140)    # 灰
```
- 边框/文字颜色可通过属性设置（NodeGraphQt 0.6.44 模型字段为 `border_color` / `text_color`）：
  ```python
  node.set_property("border_color", (208, 215, 222, 255))
  node.set_property("text_color", (31, 35, 40, 255))
  ```
  > 若升级 NodeGraphQt，请以实际版本为准。

- 节点标题由 `node.set_name(...)` 控制（步骤节点会显示 `Step.summary()`）。
- 画布外围控件（滚动条/右键菜单）可以用 QSS 调。
- **不要**改节点 `__identifier__`（`flow`）和 `NODE_NAME` 之外的业务标识；`flow.StartNode` 等类型名被序列化数据引用。

### 4.5 日志
- `log_panel.py` 里有内联字体样式：
  ```python
  self.text.setStyleSheet("font-family: Consolas, 'Microsoft YaHei'; font-size: 12px;")
  ```
  想统一主题时，删掉这行或把它并入全局 QSS。
- 日志文字颜色可改成深色主题（`QTextEdit { background:#0D1117; color:#C9D1D9; }`）。

### 4.6 弹窗
- `StepEditDialog`（`step_edit_dialog.py`）：类型下拉 + 6 个参数页。
- `IfEditDialog`（`flow_graph_panel.py`）：条件类型 + 参数页。
- `CellEditDialog`（`timetable_panel.py`）：科目/时间/特殊启用。
- 这些弹窗会自动继承全局 QSS 的 `QDialog/QLineEdit/QComboBox/...` 样式。

---

## 5. 可安全修改 / 禁止修改清单

### ✅ 可以改
- 全局/局部 QSS、颜色、字体、圆角、间距、边框。
- 窗口标题、按钮文字、提示文字（`lbl_hint` 等）。
- 表格行高/列宽、`splitter` 初始比例。
- 日志区字体/颜色。
- 节点颜色/画布颜色/网格/连线样式。
- 托盘图标：把 `MainWindow._make_icon()` 改成 `QIcon(你的.ico路径)`。

### ⚠️ 可以改但别破坏引用
以下属性/方法被其他模块调用，**改名前先全局搜索**：
- `MainWindow`：`log_message`、`log_panel`、`account_panel`、`timetable_panel`、`flow_panel`、`automation`、`_log`、`_cleanup`、`tray`。
- `AccountPanel`：`get_accounts`、`flush_save`、`accounts_changed`。
- `TimetablePanel`：`trigger_defs`、`refresh_subjects`、`set_running`、`combo_profile`、`table`、`_find_column`。
- `FlowGraphPanel`：`is_busy`、`has_flow`、`snapshot`、`shutdown`、`graph`、`chk_f8`、`btn_run`、`btn_stop`、`btn_record_start`、`btn_record_stop`、`lbl_record`、`_log`。
- 节点类：`KIND`、`flow.*` 标识、属性键 `step_json` / `condition_json`。

### ❌ 不要改
- `main.py` 的导入顺序。
- 任何“子线程直接操作控件”的写法。
- NodeGraphQt 的节点类型名/属性键（会导致旧 `flow_graph` 无法加载）。
- 删除 `logs/`、`data/config.json` 相关逻辑。
- 把 `QApplication.setQuitOnLastWindowClosed(False)` 去掉（否则隐藏窗口会直接退出）。

---

## 6. 验证修改是否安全

### 6.1 语法编译
```powershell
D:\python.exe -m compileall -q D:\autoproject
```

### 6.2 无界面冒烟（构造主窗口，不显示）
```powershell
$env:QT_QPA_PLATFORM = "offscreen"
& "D:\python.exe" -c "import sys; sys.path.insert(0, r'D:\autoproject'); from PySide6.QtWidgets import QApplication; from app.ui.main_window import MainWindow; app=QApplication(sys.argv); w=MainWindow(); print('UI_OK'); w._quitting=True; w._cleanup()"
```
> 出现 `QFontDatabase: Cannot find font directory ...` 是 offscreen 环境的正常提示。

### 6.3 人工检查
1. 三个页签都能打开、无报错。
2. 账号导入/编辑/删除正常。
3. 课程表：选执行课表、右键编辑、9 行显示正常。
4. 流程图：加节点、连线、双击编辑、保存后重启仍在。
5. 日志正常滚动；关闭/最小化到托盘。

---

## 7. 推荐设计方向（可选）

- 统一主色 `#2F6FED`，背景 `#F5F7FA`，卡片 `#FFFFFF`，边框 `#D0D7DE`。
- 中文用「Microsoft YaHei」，日志用「Consolas」。
- 按钮圆角 6px，主按钮实心、次按钮描边。
- 表格斑马纹（QSS `alternate-background-color` + `setAlternatingRowColors(True)`）。
- 节点按类型着色（绿=开始、蓝=步骤、橙=IF、灰=结束），画布浅色网格。
- 状态栏显示北京时间与队列数（已有）。

---

## 8. 注意

- 本程序按 **125% 缩放 / 1920×1080** 设计，UI 改动不要依赖固定像素导致布局溢出。
- 改 QSS 后若某些控件样式不生效，检查是否有**内联 `setStyleSheet`** 覆盖（日志区目前有）。
- NodeGraphQt 版本固定 0.6.44；升级后需重新验证节点样式 API。
- 修改 UI 不影响 `data/config.json` 的数据结构，但**不要**改节点类型名/属性键。
