"""应用设置页面。"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFormLayout, QLabel, QSpinBox, QVBoxLayout, QWidget

from app.core.mouse_preflight import DEFAULT_MOUSE_IDLE_SECONDS, MAX_MOUSE_IDLE_SECONDS
from app.utils import config
from app.ui.config_save import save_config_update


class SettingsPanel(QWidget):
    mouse_idle_seconds_changed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        data = config.load_json(config.CONFIG_FILE, {}) or {}
        settings = data.get("settings", {})
        if not isinstance(settings, dict):
            settings = {}
        seconds = settings.get("mouse_idle_seconds", DEFAULT_MOUSE_IDLE_SECONDS)
        if type(seconds) is not int or not 1 <= seconds <= MAX_MOUSE_IDLE_SECONDS:
            seconds = DEFAULT_MOUSE_IDLE_SECONDS
        self._saved_seconds = seconds

        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.mouse_idle_seconds = QSpinBox(self)
        self.mouse_idle_seconds.setRange(1, MAX_MOUSE_IDLE_SECONDS)
        self.mouse_idle_seconds.setSuffix(" 秒")
        self.mouse_idle_seconds.setKeyboardTracking(False)
        self.mouse_idle_seconds.setValue(seconds)
        form.addRow("执行前鼠标检测时长", self.mouse_idle_seconds)
        layout.addLayout(form)
        hint = QLabel("执行前检查最近这段时间内的鼠标活动。有活动时延后 1 分钟再检查，最多延后两次。", self)
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addStretch(1)
        self.mouse_idle_seconds.valueChanged.connect(self._save_mouse_idle_seconds)

    def _save_mouse_idle_seconds(self, seconds: int) -> None:
        if not save_config_update(self, {"mouse_idle_seconds": seconds}, "settings"):
            self.mouse_idle_seconds.blockSignals(True)
            self.mouse_idle_seconds.setValue(self._saved_seconds)
            self.mouse_idle_seconds.blockSignals(False)
            return
        self._saved_seconds = seconds
        self.mouse_idle_seconds_changed.emit(seconds)
