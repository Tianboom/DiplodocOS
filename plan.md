# 定时自动登录软件 — 项目计划（Plan）

> 工作目录：`D:\autoproject`
> 更新日期：2026-12-13
> 当前状态：**开发完成（Part 1–6 已实现并通过自检）**

---

## 1. 项目目标

制作一个 Windows 桌面软件（Python + 可视化 UI），实现「按北京时间、按课程表、用节点式流程自动登录账号」：

- 从 `.txt` 批量导入账号（数字号码 + 科目），**自动保存**。
- 以 **北京时间（UTC+8）** 为基准，按课程表在设定时间自动执行登录。
- 课程表支持 **单选执行课表**：每次打开程序手动选一个课表执行。
- 登录流程用 **节点图（拖动、连线、IF 分支）** 编排；支持**录制**自动生成节点。
- 登录动作全部通过 **模拟鼠标点击坐标 + 键盘输入** 完成，不含验证码等环节。
- 点击分两种：**固定坐标** 与 **屏幕识别**（图像模板 / 颜色）。
- 可视化界面：账号、课程表、节点流程、日志；支持**托盘后台运行**。

---

## 2. 技术选型与依赖

| 项目 | 选择 | 说明 |
|---|---|---|
| 语言 | Python 3.13.9 | `D:\python.exe` |
| GUI | PySide6 | 界面、线程、信号 |
| 节点图 | **NodeGraphQt 0.6.44** | 拖动/连线/IF 节点，依赖 Qt.py |
| 鼠标/键盘模拟 | pyautogui | 点击、按键 |
| 中文输入 | pyperclip + Ctrl+V | pyautogui 不支持中文 |
| 屏幕识别 | opencv-python + numpy + mss | 模板匹配 + 颜色识别 |
| 定时调度 | QThread + 北京时间轮询 | 每 0.5s 核对 |
| 配置存储 | JSON | `data\config.json` |
| DPI | Qt6 自带 Per-Monitor V2 | 按物理像素，适配 125% |

依赖清单（`requirements.txt`）：
```
PySide6
tzdata
pyautogui
pyperclip
opencv-python
numpy
mss
pynput
NodeGraphQt>=0.6.44
Qt.py>=1.4.1
setuptools>=60
```

> **`setuptools` 是必需的**：NodeGraphQt 0.6.44 内部 `from distutils.version import LooseVersion`，而 Python 3.12+ 已移除 distutils；安装 setuptools 可提供兼容层。

---

## 3. 目录结构（与实际代码一致）

```
D:\autoproject\
├── plan.md
├── 格式要求.txt                # 账号/课程表导入格式说明
├── requirements.txt
├── main.py                     # 入口（先建 QApplication 再 import 业务模块）
├── app\
│   ├── __init__.py
│   ├── ui\
│   │   ├── main_window.py      # 主窗口、登录队列、托盘、日志桥
│   │   ├── account_panel.py    # 账号导入/编辑（自动保存）
│   │   ├── timetable_panel.py  # 课程表（9 节、单选执行、导入）
│   │   ├── flow_graph_panel.py # 节点流程图（开始/步骤/IF/结束、录制、F8）
│   │   ├── step_edit_dialog.py # 单步编辑弹窗
│   │   └── log_panel.py        # 日志控件
│   ├── core\
│   │   ├── scheduler.py        # 北京时间课程表调度
│   │   ├── graph_runner.py     # 节点流程执行器（含 IF）
│   │   ├── automation.py       # 鼠标键盘执行 + 占位符替换
│   │   ├── vision.py           # 截屏/模板/颜色
│   │   └── flow_recorder.py    # 流程录制（pynput）
│   ├── models\
│   │   ├── account.py          # 账号模型 + 解析
│   │   ├── timetable.py        # 课程表模型 + 导入解析 + TriggerDef
│   │   ├── step.py             # 步骤模型
│   │   └── flow.py             # IF 条件模型
│   └── utils\
│       ├── config.py           # 路径 + JSON 读写
│       ├── beijing_time.py     # 北京时间
│       └── point_recorder.py   # F8 采点（全局热键）
├── data\
│   ├── accounts.txt            # 示例账号（导入用）
│   ├── config.json             # 账号/课程表/流程图等（用户数据，勿删）
│   └── templates\              # 识别模板图片
└── logs\
    ├── run.log                 # 运行日志
    └── crash.log               # faulthandler 崩溃日志
```

> 旧文件 `app/ui/steps_panel.py`、`app/core/step_runner.py` 已删除；旧配置键 `steps`/`schedule`/`recorded_points` 已不再使用（保留无害）。

---

## 4. 核心设计

### 4.1 账号
- 格式：**数字号码 + 空格 + 科目**（中文）；账号间可用 Tab 或换行。
- **txt 导入**：账号页「导入 txt 账号文件」，UTF-8/GBK 自动识别，行首 `#` 为注释；导入为**追加**，完全相同的「号码+科目」会自动跳过。
- 导入/添加/删除/清空/编辑单元格都会**自动保存**到 `config.json` 的 `accounts`。
- 编辑单元格 400ms 防抖；关闭窗口前强制落盘。
- 账号变化会刷新课程表的科目下拉框。

### 4.2 课程表与单选执行
- **列**：星期一～星期五、**星期六A**、**星期六B** + 若干「临时」列（可增删、改名；临时列可选星期几/每天）。
- **行**：每天 **9 节**：
  - 上午 5 节：`07:58 / 08:48 / 09:38 / 10:28 / 11:18`
  - 下午 4 节：`14:18 / 15:13 / 16:03 / 16:53`
- **左侧每节默认时间可设置**：右键左侧「节次 / 时间」列 → 设置该节时间（保存到 `config.json` 的 `timetable.period_times`）；修改后只同步仍在用旧默认时间的格子，手工改过时间的格子保持不变。
- **执行课表（单选）**：顶部「执行课表」下拉框，每次打开程序手动选**一个**列；
  - 未选择时不触发；
  - 选择不持久化（重启后回到「（未选择）」）；
  - 选中后**不按真实星期**，该列所有「有科目 + 特殊启用」的格子按时间触发，每天每格一次。
- **每个格子**：科目、时间、特殊启用；右键可编辑/清空/立即执行本格科目。
- **课程表 txt 导入**：格式见 `格式要求.txt`；支持「按行」与「按格」两种；导入重置 7 个固定列（9 格），临时列保留；读取编码 UTF-8/GBK 兼容。
- **连续相同科目不重复登录**：同一执行课表里，若当前节科目与上一节有效（已启用）科目相同，则当前节不再触发登录；科目为空或未启用的格子会打断连续判断。
- 旧数据迁移：8 节自动补第 9 节 16:53；「星期六」→星期六A、「星期天/星期日」→星期六B。

### 4.3 节点式登录流程（流程(节点) 页）
- 节点类型（NodeGraphQt）：
  - **开始** `flow.StartNode`：1 个输出 `out`。
  - **步骤** `flow.StepNode`：1 个输入 `in`、1 个输出 `out`；属性 `step_json`。
  - **IF** `flow.IfNode`：1 个输入 `in`、输出 `true` / `false`；属性 `condition_json`。
  - **结束** `flow.EndNode`：1 个输入 `in`。
- 输入口使用 `multi_input=True`，**一个 in 可接多条线**；输出口默认单连接（分叉用 IF）。
- 操作：拖动移动、输出口拖到输入口连线、双击节点编辑、右键空白处用 NodeGraphQt 菜单加节点（也有工具栏按钮）。
- 流程图自动保存到 `config.json` 的 `flow_graph`（NodeGraphQt 序列化）；节点移动等变更 400ms 防抖保存。
- 勾选「定时登录使用本流程」为**旧版遗留开关**：当前登录**始终**走节点流程，该勾选不再影响执行（可移除）。

### 4.4 步骤类型与占位符
- `click_point`：点击固定坐标。
- `input_text`：输入文本；占位符 `{number}`/`{号码}`→账号号码，`{subject}`/`{科目}`→科目；非 ASCII 走剪贴板粘贴。
- `hotkey`：组合键（`ctrl+v` / `enter` / `tab` 等）；大小写与别名自动规范化（`cmd`/`super`/`windows` → `win`，`win + D` → `win+d`）。
- `wait`：等待 N 秒。
- `click_image`：模板匹配后点击中心。
- `click_color`：颜色识别后点击最大色块中心。

### 4.5 屏幕识别
- 模板匹配：`cv2.matchTemplate`，默认灰度，阈值可调；失败返回 None。
- 颜色识别：RGB + 容差掩码，取面积最大连通域中心。
- 模板图放 `data/templates/`（png/jpg/bmp）。
- 识别失败会抛异常 → 日志提示，不会误点。

### 4.6 执行引擎
- `GraphRunner`（QThread）从「开始」节点沿连线执行：
  - 步骤节点：`Automation.execute(step, context)`；
  - IF 节点：用 `Vision` 判断条件，走 `true`/`false`；
  - 结束节点停止；
  - 未连接的出口视为流程结束；
  - 最多执行 500 个节点，防死循环。
- 账号上下文 `{number, subject}` 在登录时注入。
- 定时/手动触发进入**串行队列**，逐个执行；同一时间只跑一个流程。
- **鼠标使用检测**：全局监听鼠标移动/点击/滚轮（`app/utils/mouse_activity.py`）。流程开始前检查最近 N 秒的活动，N 在设置页配置，默认 2 秒。检测到活动时延后 60 秒再检查，最多延后两次，仍有活动则跳过。流程执行期间不再因鼠标活动自动停止。

### 4.7 录制与 F8 采点
- **录制流程**（节点页）：
  - 点「开始录制流程」→ 在目标程序操作 → 按 **F9** 停止；
  - 鼠标左键点击 → `click_point` 节点；
  - 连续打印字符 → 合并 `input_text`；
  - 特殊键/组合键 → `hotkey`；
  - 录制**追加**到现有流程：临时断开进入「结束」的连线，新节点接在断点后，停止时接回。
- **F8 采点**（节点页勾选，默认开）：
  - 按 F8 捕获鼠标坐标 → 弹窗确认 → 在流程中插入点击节点（结束前）。
  - 录制期间 F8 临时关闭，录制结束恢复。
- 录制忽略落在本软件窗口内的点击；不支持中文输入法组合文本（会记成拼音/原始按键）。

### 4.8 后台托盘
- 关闭（X）/最小化 → 隐藏到系统托盘，从任务栏消失，程序继续运行。
- 托盘菜单：显示主界面 / 隐藏到后台 / 退出；左键单击切换显示。
- 菜单栏「后台」：隐藏到后台 / 退出。
- 无系统托盘时，关闭窗口正常退出。
- 真正退出用托盘/菜单「退出」。

### 4.9 UI 与日志
- 页签：**账号管理 / 课程表 / 调试页 / 设置**；下方常驻日志；状态栏显示北京时间、账号数、待登录数。
- 日志同时写入 `logs/run.log`；崩溃写 `logs/crash.log`（faulthandler + excepthook）。

---

## 5. 完成度与验收

| 阶段 | 内容 | 状态 |
|---|---|---|
| Part 1 | 项目骨架、账号导入、主界面、日志 | ✅ 完成 |
| Part 2 | 课程表（现 9 节、星期六A/B、单选执行） | ✅ 完成 |
| Part 3 | 鼠标键盘执行、F8 采点、录制（已并入节点流程） | ✅ 完成 |
| Part 4 | 屏幕识别（模板/颜色） | ✅ 完成 |
| Part 5 | 端到端登录（定时/手动 → 科目匹配账号 → 执行） | ✅ 完成 |
| Part 6 | 节点图编程、IF、录制、账号自动保存、托盘后台 | ✅ 完成 |

**关键验收点**（均已通过自检脚本）：
1. 账号保存/重载、防抖与关闭落盘。
2. 课程表 9 节、16:53、星期六A/B、单选执行、旧数据迁移。
3. 节点图建点/连线/多输入/序列化/执行（含 IF 分支）。
4. 录制追加、F8 插入点击节点。
5. 托盘图标/隐藏/显示接口。
6. 全工程 `compileall` 通过、主窗口无界面冒烟通过。

---

## 6. 数据与配置格式

`data/config.json`（**用户数据，勿随意删除**）常用键：

| 键 | 说明 |
|---|---|
| `accounts` | `[{number, subject}]` 账号 |
| `timetable` | `{columns: [{id, name, weekday, enabled, is_temp, cells:[{subject,time,enabled}]}], period_times: [9 个 HH:MM]}`（`period_times` 为左侧每节默认时间，缺省回退内置默认） |
| `flow_graph` | NodeGraphQt 序列化会话（节点位置/连线/属性） |
| `use_flow_for_schedule` | 旧版遗留开关（当前不生效） |
| `steps` / `schedule` / `recorded_points` | 旧版遗留（不再使用，可删） |

- `format要求`：账号与课程表导入格式见根目录 `格式要求.txt`。
- 模板：`data/templates/`；识别模板按文件名选择。

---

## 7. 第三方修改注意事项

### 7.1 import 顺序 / DPI（重要）
- `pyautogui`（及其依赖 pyscreeze/mouseinfo）在 **import 时**调用 `SetProcessDPIAware()`。
- 因此 `main.py` 必须**先创建 QApplication，再 import `app.ui.main_window`**；否则 Qt 会打印
  `qt.qpa.window: SetProcessDpiAwarenessContext() failed`。
- 不要手动调用 DPI 设置；Qt6 默认 Per-Monitor V2，pyautogui 坐标就是物理像素（1920×1080 @125%）。

### 7.2 线程与信号（防闪退）
- 工作线程：`SchedulerWorker`、`GraphRunner`、`FlowRecorder`（pynput 线程）。
- **禁止在工作线程直接操作 Qt 控件**。日志必须走信号：
  - `MainWindow.log_message → log_panel.log`（`MainWindow._log` 可在任意线程 emit）；
  - `FlowGraphPanel._log` 只在主线程/队列回调中使用；
  - `GraphRunner.progress` 连到 QObject 的**绑定方法**（Qt 自动排队），不要连裸 lambda 后再碰 GUI。
- 关闭/退出时：先 `stop()+wait()` 停止线程，再销毁窗口。
- `FlowRecorder` 内部有 `threading.Lock`；`steps_updated` 发的是快照列表。

### 7.3 NodeGraphQt（0.6.44）
- 依赖 `setuptools`（提供 distutils）与 `Qt.py`（自动选 PySide6）。
- 节点标识 `flow.StartNode` 等**不要随意改名**，否则旧 `flow_graph` 无法反序列化。
- 输入口写法：`self.add_input("in", multi_input=True)`（参数名是 `multi_input`，不是底层 `multi_port`）。
- 节点数据用**字符串属性**保存：`step_json` / `condition_json`（JSON dumps），因为它会随 `serialize_session()` 持久化。
- `graph.session_changed` 用于自动保存（400ms 防抖）；`graph.node_double_clicked` 传的是节点对象。
- 执行器不依赖 NodeGraphQt，而是先用 `FlowGraphPanel.snapshot()` 导出纯 dict（nodes/edges/start_id）。

### 7.4 组合键与第三方库（排查记录）
- NodeGraphQt 只负责节点画布（拖动/连线/序列化）；**组合键的执行和录制与它无关**。
- 执行：`app/core/automation.py` 用 pyautogui；录制：`app/core/flow_recorder.py` 用 pynput。
- 按键名差异：pynput 在 Windows 上把 Win 键叫 `cmd`/`cmd_l`/`cmd_r`，而 pyautogui 只认 `win`/`winleft`/`winright`；pyautogui 对单字符大写（如 `D`）会按 Shift 字符处理。
- 统一由 `app/utils/hotkeys.py` 规范化：全部转小写并做别名映射，录制、步骤编辑、执行三处共用，保证 `win+D`、`cmd+d` 都按 `win+d` 执行。

### 7.5 执行语义
- 执行从 `start_id` 开始，沿**输出口的第一条连接**走；输出默认单连接，分叉用 IF。
- 步骤节点只有一个 `out`；IF 有 `true`/`false`。
- **多输入（multi_input）只是画布上的汇合**，执行仍按单一路径走，不会同时执行多条分支。
- 流程最多走 500 个节点；未连接的出口视为结束。
- IF 条件目前：`image_exists`、`color_exists`、`always_true`。

### 7.6 课程表 / 调度
- 单选执行课表**不持久化**；启动时为空，需手动选择。
- `trigger_defs()` 对选中列输出 `weekday=-1`（表示每天），调度器不按真实星期过滤。
- 旧 8 节/旧列名在加载时迁移；修改 `WEEKDAY_NAMES`/`PERIOD_TIMES` 会影响默认列与导入别名。
- 临时列的 `weekday` 仅影响表头显示（单选模式下不参与触发）。

### 7.7 录制
- `FlowRecorder` 用 pynput 监听：
  - 左键点击 → 点击节点；
  - 可打印字符缓冲 → 输入文本；
  - 组合键/特殊键 → 组合键；
  - F9 → 停止；
  - 本软件窗口内的点击被忽略（启动时记录窗口 rect，窗口移动后可能失效）。
- 节点页录制是**追加**：断开进入「结束」的边，接在断点后，停止时接回。
- 中文 IME 无法准确录制；录制出的文本是字面内容，需手动改 `{number}`。

### 7.8 托盘 / 退出
- 关闭/最小化隐藏到托盘；`setQuitOnLastWindowClosed(False)` 避免隐藏即退出。
- 真正退出：托盘菜单「退出」或菜单栏「后台 → 退出」，会 `_cleanup()`（落盘账号、停调度/登录/流程）。
- 无系统托盘时关闭窗口直接退出。

### 7.9 扩展指南
- **新增步骤类型**：
  1. `models/step.py`：`STEP_TYPE_LABELS` 加类型、`Step` 加字段、`summary/to_dict/from_dict` 处理；
  2. `ui/step_edit_dialog.py`：加对应表单页；
  3. `core/automation.py`：`execute()` 加分支。
- **新增 IF 条件**：`models/flow.py` 加 `CONDITION_LABELS`/字段；`ui/flow_graph_panel.py` 的 `IfEditDialog` 加页；`core/graph_runner.py` 的 `_evaluate` 加判断。
- **新增节点类型**：在 `flow_graph_panel.py` 加 `BaseNode` 子类（`__identifier__` 保持 `flow`）、注册、`snapshot()` 与 `GraphRunner` 处理。
- **新增识别方式**：扩展 `core/vision.py`，再在 `automation.py` 接步骤类型。
- **改定时规则**：`core/scheduler.py` + `ui/timetable_panel.py` 的 `trigger_defs()`。

---

## 8. 已知限制 / TODO

- NodeGraphQt 版本固定 0.6.44；升级需重新验证 API（`add_input` 参数名、序列化格式）。
- 节点图输出为单连接；如需一个出口连多个目标（扇出），需扩展 `snapshot()` 为多边 + 执行器支持多路径。
- 执行器不支持真正的并行分支/汇合语义（多输入仅视觉）。
- 录制不支持中文输入法组合；不支持拖拽/滚动等特殊鼠标动作。
- 单选执行课表不持久化；程序运行期间选中的课表每天都会触发（非“只跑一次”）。
- 旧配置键 `steps/schedule/recorded_points` 与 `use_flow_for_schedule` 为遗留，可清理。
- 无验证码/短信等处理（按需求设计）。
- 坐标依赖目标窗口位置/缩放固定；DPI 变化需重新确认。

---

## 9. 风险与注意事项

- **坐标漂移**：窗口移动/缩放会导致固定点位失效；建议固定窗口位置与 125% 缩放。
- **执行期间勿动鼠标键盘**；鼠标甩到屏幕左上角可紧急中断。
- **DPI**：截图工具需 DPI 感知，否则模板与屏幕分辨率不一致。
- **中文输入**：非 ASCII 走剪贴板，会占用一次剪贴板。
- **数据文件**：`data/config.json` 是用户配置，请勿随意删除；`logs/crash.log` 可用于排查闪退。
- **导入顺序**：改 `main.py` 时不要把业务模块 import 提前到 QApplication 之前。
- **线程**：任何新增的后台线程都不要直接碰 GUI，统一用信号回主线程。
