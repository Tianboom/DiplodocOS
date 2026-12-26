"""节点式流程编辑：拖动节点、连线、IF 分支、保存/运行。"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from NodeGraphQt import BaseNode, NodeGraph
from NodeGraphQt.constants import PipeLayoutEnum, ViewerEnum

from app.core.flow_recorder import FlowRecorder
from app.core import flow_templates
from app.core.graph_runner import GraphRunner
from app.models.flow import CONDITION_LABELS, Condition
from app.models.step import Step
from app.ui.partbutton import PartButton
from app.ui.step_edit_dialog import StepEditDialog
from app.utils import config
from app.ui.config_save import save_config_update
from app.utils.point_recorder import PointRecorder

_TEMPLATE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp"}
NODE_COLORS = {
    "start": (194, 223, 211),
    "step": (199, 184, 235),
    "if": (234, 211, 172),
    "end": (210, 211, 223),
}


# ---------------- 节点类型 ----------------
def _style_node(node: BaseNode, rgb: tuple) -> None:
    """浅色节点配深色文字与银灰描边。"""
    node.set_color(*rgb)
    node.set_property("text_color", (36, 33, 48, 255))
    node.set_property("border_color", (149, 137, 172, 255))


class StartNode(BaseNode):
    __identifier__ = "flow"
    NODE_NAME = "开始"
    KIND = "start"

    def __init__(self):
        super().__init__()
        self.add_output("out")
        _style_node(self, NODE_COLORS["start"])


class StepNode(BaseNode):
    __identifier__ = "flow"
    NODE_NAME = "步骤"
    KIND = "step"

    def __init__(self):
        super().__init__()
        self.add_input("in", multi_input=True)
        self.add_output("out")
        self.create_property(
            "step_json", json.dumps(Step(type="click_point").to_dict(), ensure_ascii=False)
        )
        _style_node(self, NODE_COLORS["step"])


class IfNode(BaseNode):
    __identifier__ = "flow"
    NODE_NAME = "IF"
    KIND = "if"

    def __init__(self):
        super().__init__()
        self.add_input("in", multi_input=True)
        self.add_output("true")
        self.add_output("false")
        self.create_property(
            "condition_json", json.dumps(Condition().to_dict(), ensure_ascii=False)
        )
        _style_node(self, NODE_COLORS["if"])


class EndNode(BaseNode):
    __identifier__ = "flow"
    NODE_NAME = "结束"
    KIND = "end"

    def __init__(self):
        super().__init__()
        self.add_input("in", multi_input=True)
        _style_node(self, NODE_COLORS["end"])


# ---------------- IF 条件编辑 ----------------
class IfEditDialog(QDialog):
    def __init__(self, condition: Condition, template_provider, parent=None):
        super().__init__(parent)
        self.setWindowTitle("编辑 IF 条件")
        self.template_provider = template_provider

        self.kind_combo = QComboBox()
        for kind, label in CONDITION_LABELS.items():
            self.kind_combo.addItem(label, kind)
        index = self.kind_combo.findData(condition.kind)
        self.kind_combo.setCurrentIndex(index if index >= 0 else 0)
        self.kind_combo.currentIndexChanged.connect(self._on_kind_changed)

        self.stack = QStackedWidget()

        self.page_image = QWidget()
        lay = QHBoxLayout(self.page_image)
        lay.setContentsMargins(0, 0, 0, 0)
        self.image_combo = QComboBox()
        self.image_combo.setEditable(True)
        self.image_combo.setMinimumWidth(160)
        self.btn_refresh = PartButton("刷新")
        self.btn_refresh.clicked.connect(self._refresh_templates)
        self.threshold_spin = QDoubleSpinBox()
        self.threshold_spin.setRange(0.30, 0.99)
        self.threshold_spin.setSingleStep(0.05)
        self.threshold_spin.setValue(0.80)
        lay.addWidget(QLabel("模板"))
        lay.addWidget(self.image_combo)
        lay.addWidget(self.btn_refresh)
        lay.addWidget(QLabel("相似度≥"))
        lay.addWidget(self.threshold_spin)
        lay.addStretch(1)
        self.stack.addWidget(self.page_image)

        self.page_color = QWidget()
        lay = QHBoxLayout(self.page_color)
        lay.setContentsMargins(0, 0, 0, 0)
        self.r_spin = QSpinBox()
        self.r_spin.setRange(0, 255)
        self.g_spin = QSpinBox()
        self.g_spin.setRange(0, 255)
        self.b_spin = QSpinBox()
        self.b_spin.setRange(0, 255)
        self.tol_spin = QSpinBox()
        self.tol_spin.setRange(1, 100)
        self.tol_spin.setValue(10)
        for label, spin in (("R", self.r_spin), ("G", self.g_spin), ("B", self.b_spin)):
            lay.addWidget(QLabel(label))
            lay.addWidget(spin)
        lay.addWidget(QLabel("容差"))
        lay.addWidget(self.tol_spin)
        lay.addStretch(1)
        self.stack.addWidget(self.page_color)

        self.page_always = QWidget()
        lay = QHBoxLayout(self.page_always)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(QLabel("该条件永远成立（常用于测试分支）"))
        lay.addStretch(1)
        self.stack.addWidget(self.page_always)

        form = QFormLayout(self)
        form.addRow("条件类型", self.kind_combo)
        form.addRow(self.stack)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

        self._refresh_templates()
        if condition.image:
            index = self.image_combo.findText(condition.image)
            if index >= 0:
                self.image_combo.setCurrentIndex(index)
            else:
                self.image_combo.setEditText(condition.image)
        self.threshold_spin.setValue(float(condition.threshold))
        self.r_spin.setValue(int(condition.r))
        self.g_spin.setValue(int(condition.g))
        self.b_spin.setValue(int(condition.b))
        self.tol_spin.setValue(int(condition.tolerance))
        self._on_kind_changed(self.kind_combo.currentIndex())

    def _on_kind_changed(self, index: int) -> None:
        if 0 <= index < self.stack.count():
            self.stack.setCurrentIndex(index)

    def _refresh_templates(self) -> None:
        current = self.image_combo.currentText()
        files = self.template_provider() if self.template_provider else []
        self.image_combo.blockSignals(True)
        self.image_combo.clear()
        self.image_combo.addItems(files)
        if current:
            index = self.image_combo.findText(current)
            if index >= 0:
                self.image_combo.setCurrentIndex(index)
            else:
                self.image_combo.setEditText(current)
        self.image_combo.blockSignals(False)

    def result_condition(self) -> Condition:
        condition = Condition(kind=self.kind_combo.currentData())
        if condition.kind == "image_exists":
            condition.image = self.image_combo.currentText().strip()
            condition.threshold = self.threshold_spin.value()
        elif condition.kind == "color_exists":
            condition.r = self.r_spin.value()
            condition.g = self.g_spin.value()
            condition.b = self.b_spin.value()
            condition.tolerance = self.tol_spin.value()
        return condition


# ---------------- 流程面板 ----------------
class FlowGraphPanel(QWidget):
    recording_started = Signal()
    recording_stopped = Signal()

    def __init__(self, log_panel=None, automation=None, parent=None):
        super().__init__(parent)
        self.log_panel = log_panel
        self.automation = automation
        self._runner: GraphRunner | None = None
        self.flow_recorder = None
        self._recording = False
        self._record_prev = None
        self._record_end = None
        self._recorded_count = 0
        self._record_base_y = 120
        self._f8_was_active = False
        self._loading_template = False
        self.point_recorder = PointRecorder()
        self.point_recorder.point_captured.connect(self._on_f8_point)
        self.graph = NodeGraph()
        self.graph.register_nodes([StartNode, StepNode, IfNode, EndNode])
        self._build_ui()
        self._load()
        self._ensure_defaults()
        self._apply_node_colors()
        # 初始化完成后再接信号，避免载入时反复保存
        self.graph.node_double_clicked.connect(self._on_node_double_clicked)
        self.graph.session_changed.connect(self._on_session_changed)
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._save)
        self._setup_shortcuts()
        self.graph.undo_stack().indexChanged.connect(self._on_session_changed)

    # ---------- UI ----------
    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        row1 = QHBoxLayout()
        for text, handler in (
            ("＋ 开始", self._add_start_node),
            ("＋ 步骤", self._add_step_node),
            ("＋ IF", self._add_if_node),
            ("＋ 结束", self._add_end_node),
        ):
            button = PartButton(text)
            button.clicked.connect(handler)
            row1.addWidget(button)
        row1.addStretch(1)
        for text, handler in (
            ("编辑选中", self.edit_selected),
            ("删除选中", self._delete_selected),
            ("自动排列", self._auto_layout),
            ("保存流程", self._save),
        ):
            button = PartButton(text)
            button.clicked.connect(handler)
            row1.addWidget(button)
        layout.addLayout(row1)

        template_row = QHBoxLayout()
        for text, handler in (
            ("保存为模板", self._save_template),
            ("套用模板", self._apply_template),
        ):
            button = PartButton(text)
            button.clicked.connect(handler)
            template_row.addWidget(button)
        template_row.addStretch(1)
        layout.addLayout(template_row)

        row2 = QHBoxLayout()
        self.chk_use_for_schedule = QCheckBox("定时登录使用本流程")
        self.chk_use_for_schedule.toggled.connect(lambda _checked: self._save())
        row2.addWidget(self.chk_use_for_schedule)

        self.chk_f8 = QCheckBox("F8 采点")
        self.chk_f8.toggled.connect(self._toggle_f8)
        row2.addWidget(self.chk_f8)
        self.lbl_hint = QLabel("画布快捷键 Ctrl+C / Ctrl+V / Ctrl+X / Ctrl+Z / Ctrl+Y / Ctrl+D / Ctrl+S / Delete")
        self.lbl_hint.setWordWrap(True)
        self.lbl_hint.setObjectName("sectionCaption")
        row2.addStretch(1)
        self.btn_record_start = PartButton("开始录制流程")
        self.btn_record_start.clicked.connect(self.start_recording)
        self.btn_record_stop = PartButton("停止录制 (F9)")
        self.btn_record_stop.setEnabled(False)
        self.btn_record_stop.clicked.connect(self.stop_recording)
        self.lbl_record = QLabel("录制：未开始")
        row2.addWidget(self.btn_record_start)
        row2.addWidget(self.btn_record_stop)
        row2.addWidget(self.lbl_record)

        self.btn_run = PartButton("运行流程")
        self.btn_run.clicked.connect(self.run_flow)
        self.btn_stop = PartButton("停止")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._stop_run)
        row2.addWidget(self.btn_run)
        row2.addWidget(self.btn_stop)
        layout.addLayout(row2)
        layout.addWidget(self.lbl_hint)

        widget = self.graph.widget
        if widget is not None:
            layout.addWidget(widget)

        self.chk_f8.setChecked(True)  # 启用 F8 采点
        self._style_graph()

    def _setup_shortcuts(self) -> None:
        viewer = self.graph.viewer()
        # NodeGraphQt 自带的撤销菜单动作不再注册快捷键，避免重复触发。
        for action in (viewer.qaction_for_undo(), viewer.qaction_for_redo()):
            if action:
                action.setShortcuts([])
        self._graph_actions = []
        bindings = (
            ("复制", QKeySequence.StandardKey.Copy, self.graph.copy_nodes),
            ("剪切", QKeySequence.StandardKey.Cut, self._cut_nodes),
            ("粘贴", QKeySequence.StandardKey.Paste, self._paste_nodes),
            ("撤销", QKeySequence.StandardKey.Undo, self.graph.undo_stack().undo),
            ("重做", QKeySequence.StandardKey.Redo, self.graph.undo_stack().redo),
            ("全选", QKeySequence.StandardKey.SelectAll, self._select_all_nodes),
            ("保存流程", QKeySequence.StandardKey.Save, self._save),
        )
        for label, key, handler in bindings:
            action = QAction(label, viewer)
            action.setShortcuts(QKeySequence.keyBindings(key))
            action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            action.triggered.connect(lambda _checked=False, fn=handler: fn())
            viewer.addAction(action)
            self._graph_actions.append(action)
        duplicate = QAction("复制副本", viewer)
        duplicate.setShortcut(QKeySequence("Ctrl+D"))
        duplicate.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        duplicate.triggered.connect(lambda: self.graph.duplicate_nodes(self.graph.selected_nodes()))
        viewer.addAction(duplicate)
        self._graph_actions.append(duplicate)
        delete = QAction("删除节点", viewer)
        delete.setShortcut(QKeySequence(Qt.Key.Key_Delete))
        delete.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        delete.triggered.connect(self._delete_selected)
        viewer.addAction(delete)
        self._graph_actions.append(delete)

    def _cut_nodes(self) -> None:
        if self.graph.selected_nodes():
            self.graph.cut_nodes()

    def _paste_nodes(self) -> None:
        from PySide6.QtWidgets import QApplication

        try:
            data = json.loads(QApplication.clipboard().text())
            nodes = data.get("nodes", {})
            if not nodes or any(n.get("type_") not in flow_templates.NODE_PORTS
                                for n in nodes.values()):
                return
            self.graph.paste_nodes(adjust_graph_style=False)
            self._on_session_changed()
        except (ValueError, TypeError, AttributeError, KeyError) as exc:
            self._log(f"无法粘贴流程节点：{exc}")

    def _select_all_nodes(self) -> None:
        for node in self.graph.all_nodes():
            node.set_selected(True)

    def _save_template(self) -> None:
        directory = config.DATA_DIR / "flow_templates"
        try:
            directory.mkdir(parents=True, exist_ok=True)
            path, _ = QFileDialog.getSaveFileName(
                self, "保存完整流程模板", str(directory / "flow_template.json"),
                "流程模板 (*.json)",
            )
            if not path:
                return
            template = flow_templates.make_template(
                self.graph.serialize_session(), config.TEMPLATES_DIR,
                self.chk_use_for_schedule.isChecked(),
            )
            flow_templates.write_template(Path(path), template)
        except (OSError, ValueError, TypeError) as exc:
            QMessageBox.warning(self, "保存模板失败", str(exc))
            return
        self._log("完整流程模板已保存")

    def _apply_template(self) -> None:
        if self.is_busy():
            QMessageBox.information(self, "提示", "请先停止运行或录制。")
            return
        directory = config.DATA_DIR / "flow_templates"
        path, _ = QFileDialog.getOpenFileName(
            self, "套用完整流程模板", str(directory if directory.exists() else config.DATA_DIR),
            "流程模板或配置 (*.json);;所有文件 (*)",
        )
        if not path:
            return
        try:
            template = flow_templates.read_template(Path(path))
        except (OSError, ValueError, TypeError) as exc:
            QMessageBox.warning(self, "读取模板失败", str(exc))
            return
        if QMessageBox.question(
            self, "套用模板",
            "套用会替换当前画布。程序会先保存当前流程的备份，可通过套用模板恢复。是否继续？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return

        previous = self.graph.serialize_session()
        previous_flag = self.chk_use_for_schedule.isChecked()
        try:
            backup = flow_templates.make_template(
                previous, config.TEMPLATES_DIR, previous_flag, require_images=False,
            )
            backup_name = f"backup-{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:8]}.json"
            flow_templates.write_template(directory / backup_name, backup)
            session = flow_templates.prepare_template(template, config.TEMPLATES_DIR)
        except (OSError, ValueError, TypeError) as exc:
            QMessageBox.warning(self, "套用模板失败", str(exc))
            return

        self._save_timer.stop()
        self._loading_template = True
        try:
            self.graph.deserialize_session(session)
            self._apply_node_colors()
            self.chk_use_for_schedule.blockSignals(True)
            self.chk_use_for_schedule.setChecked(bool(template.get("use_flow_for_schedule", False)))
            self.chk_use_for_schedule.blockSignals(False)
            if not self._save():
                raise RuntimeError("配置保存失败，已恢复原画布")
        except Exception as exc:
            self.graph.deserialize_session(previous)
            self.chk_use_for_schedule.blockSignals(True)
            self.chk_use_for_schedule.setChecked(previous_flag)
            self.chk_use_for_schedule.blockSignals(False)
            QMessageBox.warning(self, "套用模板失败", str(exc))
            return
        finally:
            self._loading_template = False
        self._log(f"已套用流程模板，原流程备份为 {backup_name}")

    def _style_graph(self) -> None:
        """画布背景 / 网格 / 连线样式（NodeGraphQt 用 QSS 样式不了，走 API）。"""
        self.graph.set_background_color(244, 243, 248)
        self.graph.set_grid_color(211, 205, 223)
        self.graph.set_grid_mode(ViewerEnum.GRID_DISPLAY_DOTS.value)
        self.graph.set_pipe_style(PipeLayoutEnum.CURVED.value)

    def _apply_node_colors(self) -> None:
        """载入流程后重新应用当前主题的节点配色。"""
        for node in self.graph.all_nodes():
            kind = getattr(node, "KIND", None)
            if kind in NODE_COLORS:
                _style_node(node, NODE_COLORS[kind])

    # ---------- 对外 ----------
    def use_for_schedule(self) -> bool:
        return self.chk_use_for_schedule.isChecked()

    def has_flow(self) -> bool:
        snapshot = self.snapshot()
        if not snapshot.get("start_id"):
            return False
        return any(node.get("type") == "step" for node in snapshot["nodes"].values())

    def snapshot(self) -> dict:
        nodes: dict = {}
        edges: dict = {}
        for node in self.graph.all_nodes():
            kind = getattr(node, "KIND", None)
            item = {"type": kind, "name": node.name()}
            if kind == "step":
                try:
                    item["step"] = json.loads(node.get_property("step_json") or "{}")
                except Exception:
                    item["step"] = {}
            elif kind == "if":
                try:
                    item["condition"] = json.loads(
                        node.get_property("condition_json") or "{}"
                    )
                except Exception:
                    item["condition"] = {}
            nodes[node.id] = item

            mapping: dict = {}
            for port_name, port in node.outputs().items():
                connected = port.connected_ports()
                if connected:
                    mapping[port_name] = connected[0].node().id
            edges[node.id] = mapping

        start_nodes = self.graph.get_nodes_by_type("flow.StartNode")
        start_id = start_nodes[0].id if start_nodes else None
        return {"nodes": nodes, "edges": edges, "start_id": start_id}

    def shutdown(self) -> None:
        if self._save_timer.isActive():
            self._save_timer.stop()
            self._save()
        self.point_recorder.stop()
        if self._recording:
            self.stop_recording()
        runner = self._runner
        self._runner = None
        if runner is not None and runner.isRunning():
            runner.stop()
            runner.wait(3000)

    # ---------- 内部 ----------
    def _log(self, message: str) -> None:
        if self.log_panel is not None:
            self.log_panel.log(message)

    def _template_files(self) -> list[str]:
        try:
            return sorted(
                path.name
                for path in config.TEMPLATES_DIR.glob("*")
                if path.suffix.lower() in _TEMPLATE_SUFFIXES
            )
        except Exception:
            return []

    def _next_pos(self):
        count = len(self.graph.all_nodes())
        return [80 + (count % 4) * 220, 120 + (count // 4) * 140]

    # ---------- 节点 ----------
    def _add_start_node(self) -> None:
        self.graph.create_node("flow.StartNode", name="开始", pos=self._next_pos())

    def _add_step_node(self) -> None:
        node = self.graph.create_node("flow.StepNode", name="步骤", pos=self._next_pos())
        self._edit_step_node(node)

    def _add_if_node(self) -> None:
        node = self.graph.create_node("flow.IfNode", name="IF", pos=self._next_pos())
        self._edit_if_node(node)

    def _add_end_node(self) -> None:
        self.graph.create_node("flow.EndNode", name="结束", pos=self._next_pos())

    def edit_selected(self) -> None:
        nodes = self.graph.selected_nodes()
        if not nodes:
            QMessageBox.information(self, "提示", "请先选中一个节点。")
            return
        node = nodes[0]
        kind = getattr(node, "KIND", None)
        if kind == "step":
            self._edit_step_node(node)
        elif kind == "if":
            self._edit_if_node(node)
        else:
            QMessageBox.information(self, "提示", "该节点无需编辑。")

    def _on_node_double_clicked(self, node) -> None:
        kind = getattr(node, "KIND", None)
        if kind == "step":
            self._edit_step_node(node)
        elif kind == "if":
            self._edit_if_node(node)

    def _edit_step_node(self, node) -> None:
        try:
            step = Step.from_dict(json.loads(node.get_property("step_json") or "{}"))
        except Exception:
            step = Step(type="click_point")
        dialog = StepEditDialog(step, self._template_files, self)
        if dialog.exec() == QDialog.Accepted:
            result = dialog.result_step()
            node.set_property("step_json", json.dumps(result.to_dict(), ensure_ascii=False))
            node.set_name(result.summary() or "步骤")
            self._save()

    def _edit_if_node(self, node) -> None:
        try:
            condition = Condition.from_dict(json.loads(node.get_property("condition_json") or "{}"))
        except Exception:
            condition = Condition()
        dialog = IfEditDialog(condition, self._template_files, self)
        if dialog.exec() == QDialog.Accepted:
            result = dialog.result_condition()
            node.set_property(
                "condition_json", json.dumps(result.to_dict(), ensure_ascii=False)
            )
            node.set_name(f"IF：{result.label()}")
            self._save()

    def _delete_selected(self) -> None:
        nodes = self.graph.selected_nodes()
        if nodes:
            self.graph.delete_nodes(nodes)

    def _auto_layout(self) -> None:
        self.graph.auto_layout_nodes()
        self.graph.fit_to_selection()

    # ---------- 持久化 ----------
    def _load(self) -> None:
        data = config.load_json(config.CONFIG_FILE, {}) or {}
        flow = data.get("flow_graph")
        if flow:
            try:
                self.graph.deserialize_session(flow)
            except Exception:
                self.graph.clear_session()
        self.chk_use_for_schedule.setChecked(bool(data.get("use_flow_for_schedule", False)))

    def _ensure_defaults(self) -> None:
        if not self.graph.all_nodes():
            start = self.graph.create_node("flow.StartNode", name="开始", pos=[80, 120])
            end = self.graph.create_node("flow.EndNode", name="结束", pos=[640, 120])
            start.outputs()["out"].connect_to(end.inputs()["in"])
            self._save()

    def _on_session_changed(self, *_args) -> None:
        if not self._loading_template and hasattr(self, "_save_timer"):
            self._save_timer.start(400)

    def _save(self) -> bool:
        return save_config_update(self, {
            "flow_graph": self.graph.serialize_session(),
            "use_flow_for_schedule": self.chk_use_for_schedule.isChecked(),
        })

    # ---------- 录制 ----------
    def _app_window_rect(self):
        geo = self.window().frameGeometry()
        return (geo.x(), geo.y(), geo.width(), geo.height())

    def _find_record_append_point(self):
        """确定录制追加位置：优先插到「结束」节点之前，保留现有流程。"""
        end_nodes = self.graph.get_nodes_by_type("flow.EndNode")
        end_node = end_nodes[0] if end_nodes else None
        if end_node is not None:
            incoming = end_node.inputs()["in"].connected_ports()
            if incoming:
                prev_port = incoming[0]
                prev_node = prev_port.node()
                try:
                    prev_port.disconnect_from(end_node.inputs()["in"])
                except Exception:
                    pass
                return prev_node, end_node

        start_nodes = self.graph.get_nodes_by_type("flow.StartNode")
        start = start_nodes[0] if start_nodes else None
        if start is None:
            start = self.graph.create_node(
                "flow.StartNode", name="开始", pos=self._next_pos()
            )
        prev = start
        if start.outputs()["out"].connected_ports():
            for node in self.graph.all_nodes():
                if "out" in node.outputs() and not node.outputs()["out"].connected_ports():
                    prev = node
                    break
        if end_node is None:
            end_node = self.graph.create_node(
                "flow.EndNode", name="结束", pos=self._next_pos()
            )
        return prev, end_node

    def is_busy(self) -> bool:
        return self._runner is not None or self._recording

    def _toggle_f8(self, checked: bool) -> None:
        if self._recording:
            self.chk_f8.blockSignals(True)
            self.chk_f8.setChecked(False)
            self.chk_f8.blockSignals(False)
            return
        if checked:
            if self.point_recorder.start():
                self._log("F8 采点已启用：按 F8 生成点击节点")
            else:
                self.chk_f8.blockSignals(True)
                self.chk_f8.setChecked(False)
                self.chk_f8.blockSignals(False)
                self._log("F8 采点启动失败（pynput 不可用或被占用）")
        else:
            self.point_recorder.stop()
            self._log("F8 采点已关闭")

    def _on_f8_point(self, x: int, y: int) -> None:
        if self._recording:
            return
        step = Step(type="click_point", x=int(x), y=int(y))
        dialog = StepEditDialog(step, self._template_files, self)
        if dialog.exec() == QDialog.Accepted:
            result = dialog.result_step()
            self._append_node_at_end(result)
            self._save()
            self._log(f"F8 采点并添加节点：{result.summary()}")

    def _append_node_at_end(self, step: Step) -> None:
        prev, end = self._find_record_append_point()
        node = self.graph.create_node(
            "flow.StepNode", name=step.summary() or "步骤", pos=self._next_pos()
        )
        node.set_property("step_json", json.dumps(step.to_dict(), ensure_ascii=False))
        if prev is not None:
            prev.outputs()["out"].connect_to(node.inputs()["in"])
        if end is not None:
            node.outputs()["out"].connect_to(end.inputs()["in"])

    def start_recording(self) -> None:
        if self._recording:
            return
        self._f8_was_active = self.chk_f8.isChecked()
        if self._f8_was_active:
            self.point_recorder.stop()
        self._record_prev, self._record_end = self._find_record_append_point()
        self._recorded_count = 0
        existing = self.graph.all_nodes()
        self._record_base_y = max((node.pos()[1] for node in existing), default=120) + 140
        self.flow_recorder = FlowRecorder(ignore_rect=self._app_window_rect())
        self.flow_recorder.steps_updated.connect(self._on_record_steps)
        self.flow_recorder.stop_requested.connect(self.stop_recording)
        self.flow_recorder.error.connect(lambda message: self._log(f"录制失败：{message}"))
        if not self.flow_recorder.start():
            self._log("录制启动失败（pynput 不可用或被占用）")
            self.flow_recorder = None
            return
        self._recording = True
        self.recording_started.emit()
        self.btn_record_start.setEnabled(False)
        self.btn_record_stop.setEnabled(True)
        self.btn_run.setEnabled(False)
        self.lbl_record.setText("录制：录制中（按 F9 停止）")
        self._log("开始录制流程：会追加到现有流程，操作完成后按 F9 停止")

    def _append_recorded_steps(self, snapshot) -> None:
        new_steps = snapshot[self._recorded_count:]
        for offset, step in enumerate(new_steps):
            index = self._recorded_count + offset
            pos = [80 + index * 220, self._record_base_y]
            node = self.graph.create_node(
                "flow.StepNode", name=step.summary() or "步骤", pos=pos
            )
            node.set_property(
                "step_json", json.dumps(step.to_dict(), ensure_ascii=False)
            )
            if self._record_prev is not None:
                self._record_prev.outputs()["out"].connect_to(node.inputs()["in"])
            self._record_prev = node
        self._recorded_count = len(snapshot)

    def _on_record_steps(self, snapshot) -> None:
        if not self._recording:
            return
        self._append_recorded_steps(snapshot)

    def stop_recording(self) -> None:
        if not self._recording:
            return
        recorder = self.flow_recorder
        self.flow_recorder = None
        if recorder is not None:
            recorder.stop()
            self._append_recorded_steps(recorder.snapshot())
        self._recording = False
        end = self._record_end
        if end is None:
            end = self.graph.create_node(
                "flow.EndNode", name="结束", pos=self._next_pos()
            )
        if self._record_prev is not None:
            self._record_prev.outputs()["out"].connect_to(end.inputs()["in"])
        self._save()
        self.recording_stopped.emit()
        self.btn_record_start.setEnabled(True)
        self.btn_record_stop.setEnabled(False)
        self.btn_run.setEnabled(True)
        self.lbl_record.setText("录制：未开始")
        if self._f8_was_active:
            self.point_recorder.start()
            self._f8_was_active = False
        self._log(f"录制结束，追加了 {self._recorded_count} 个步骤节点")

    # ---------- 运行 ----------
    def run_flow(self) -> None:
        if self._runner is not None or self._recording:
            return
        snapshot = self.snapshot()
        if not snapshot.get("start_id"):
            QMessageBox.information(self, "提示", "请先添加「开始」节点。")
            return
        self._runner = GraphRunner(snapshot, self.automation, context={})
        self._runner.progress.connect(self._log)
        self._runner.finished_ok.connect(lambda: self._log("流程运行完成"))
        self._runner.failed.connect(lambda message: self._log(f"流程运行失败：{message}"))
        self._runner.finished.connect(self._on_thread_finished)
        self.btn_run.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self._log("开始运行流程（测试模式，无账号上下文）...")
        self._runner.start()

    def _stop_run(self) -> None:
        if self._runner is not None and self._runner.isRunning():
            self._runner.stop()
            self._log("正在停止流程...")

    def _on_thread_finished(self) -> None:
        runner = self._runner
        self._runner = None
        if runner is not None:
            runner.deleteLater()
        self.btn_run.setEnabled(True)
        self.btn_stop.setEnabled(False)
