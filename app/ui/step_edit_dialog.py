"""单步编辑弹窗（节点流程使用）。"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QWidget,
)

from app.models.step import STEP_TYPE_LABELS, Step
from app.ui.partbutton import PartButton
from app.utils.hotkeys import normalize_hotkey


class StepEditDialog(QDialog):
    """编辑一个步骤：类型 + 对应参数。"""

    def __init__(self, step: Step, template_provider, parent=None):
        super().__init__(parent)
        self.setWindowTitle("编辑步骤")
        self.template_provider = template_provider
        self._build(step)

    def _build(self, step: Step) -> None:
        self.type_combo = QComboBox()
        for step_type, label in STEP_TYPE_LABELS.items():
            self.type_combo.addItem(label, step_type)
        index = self.type_combo.findData(step.type)
        self.type_combo.setCurrentIndex(index if index >= 0 else 0)
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)

        self.stack = QStackedWidget()

        self.page_click = QWidget()
        lay = QHBoxLayout(self.page_click)
        lay.setContentsMargins(0, 0, 0, 0)
        self.x_spin = QSpinBox()
        self.x_spin.setRange(0, 20000)
        self.y_spin = QSpinBox()
        self.y_spin.setRange(0, 20000)
        lay.addWidget(QLabel("X"))
        lay.addWidget(self.x_spin)
        lay.addWidget(QLabel("Y"))
        lay.addWidget(self.y_spin)
        lay.addStretch(1)
        self.stack.addWidget(self.page_click)

        self.page_text = QWidget()
        lay = QHBoxLayout(self.page_text)
        lay.setContentsMargins(0, 0, 0, 0)
        self.text_edit = QLineEdit()
        self.text_edit.setPlaceholderText("文字；{number}=账号号码，{subject}=科目")
        self.btn_num = PartButton("插入{号码}")
        self.btn_num.clicked.connect(lambda: self.text_edit.insert("{number}"))
        self.btn_sub = PartButton("插入{科目}")
        self.btn_sub.clicked.connect(lambda: self.text_edit.insert("{subject}"))
        lay.addWidget(self.text_edit)
        lay.addWidget(self.btn_num)
        lay.addWidget(self.btn_sub)
        self.stack.addWidget(self.page_text)

        self.page_hotkey = QWidget()
        lay = QHBoxLayout(self.page_hotkey)
        lay.setContentsMargins(0, 0, 0, 0)
        self.keys_edit = QLineEdit("ctrl+v")
        self.keys_edit.setPlaceholderText("例：ctrl+v、alt+tab、win+d（Win 键写作 win）")
        self.keys_edit.setToolTip(
            "多个键用 + 分隔；大小写不敏感。cmd / super / windows 都会自动当作 win。"
        )
        lay.addWidget(self.keys_edit)
        self.stack.addWidget(self.page_hotkey)

        self.page_wait = QWidget()
        lay = QHBoxLayout(self.page_wait)
        lay.setContentsMargins(0, 0, 0, 0)
        self.seconds_spin = QDoubleSpinBox()
        self.seconds_spin.setRange(0.0, 600.0)
        self.seconds_spin.setValue(1.0)
        self.seconds_spin.setSuffix(" 秒")
        lay.addWidget(self.seconds_spin)
        lay.addStretch(1)
        self.stack.addWidget(self.page_wait)

        self.page_image = QWidget()
        lay = QHBoxLayout(self.page_image)
        lay.setContentsMargins(0, 0, 0, 0)
        self.image_combo = QComboBox()
        self.image_combo.setEditable(True)
        self.image_combo.setMinimumWidth(180)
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

        form = QFormLayout(self)
        form.addRow("步骤类型", self.type_combo)
        form.addRow(self.stack)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

        # 载入初始值
        self.x_spin.setValue(int(step.x))
        self.y_spin.setValue(int(step.y))
        self.text_edit.setText(step.text)
        self.keys_edit.setText(normalize_hotkey(step.keys) if step.keys else "")
        self.seconds_spin.setValue(float(step.seconds))
        self.threshold_spin.setValue(float(step.threshold))
        self.r_spin.setValue(int(step.r))
        self.g_spin.setValue(int(step.g))
        self.b_spin.setValue(int(step.b))
        self.tol_spin.setValue(int(step.tolerance))
        self._refresh_templates()
        if step.image:
            idx = self.image_combo.findText(step.image)
            if idx >= 0:
                self.image_combo.setCurrentIndex(idx)
            else:
                self.image_combo.setEditText(step.image)
        self._on_type_changed(self.type_combo.currentIndex())

    def _on_type_changed(self, index: int) -> None:
        if 0 <= index < self.stack.count():
            self.stack.setCurrentIndex(index)

    def _refresh_templates(self) -> None:
        current = self.image_combo.currentText()
        files = self.template_provider() if self.template_provider else []
        self.image_combo.blockSignals(True)
        self.image_combo.clear()
        self.image_combo.addItems(files)
        if current:
            idx = self.image_combo.findText(current)
            if idx >= 0:
                self.image_combo.setCurrentIndex(idx)
            else:
                self.image_combo.setEditText(current)
        self.image_combo.blockSignals(False)

    def result_step(self) -> Step:
        step_type = self.type_combo.currentData()
        step = Step(type=step_type)
        if step_type == "click_point":
            step.x = self.x_spin.value()
            step.y = self.y_spin.value()
        elif step_type == "input_text":
            step.text = self.text_edit.text()
        elif step_type == "hotkey":
            step.keys = normalize_hotkey(self.keys_edit.text())
        elif step_type == "wait":
            step.seconds = self.seconds_spin.value()
        elif step_type == "click_image":
            step.image = self.image_combo.currentText().strip()
            step.threshold = self.threshold_spin.value()
        elif step_type == "click_color":
            step.r = self.r_spin.value()
            step.g = self.g_spin.value()
            step.b = self.b_spin.value()
            step.tolerance = self.tol_spin.value()
        return step
