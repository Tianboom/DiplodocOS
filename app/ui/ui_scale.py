"""窗口尺寸变化时，按统一倍率调整界面尺寸。"""
import re

from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtWidgets import QGraphicsView, QLayout, QAbstractItemView
from shiboken6 import isValid

from app.ui.theme import STYLESHEET

BASE_WIDTH = 1180
BASE_HEIGHT = 800


def scale_for_size(width, height):
    return max(.8, min(1.6, width / BASE_WIDTH, height / BASE_HEIGHT))


def scaled_stylesheet(scale):
    def replace(match):
        return f"{max(1, round(float(match.group(1)) * scale))}px"
    return re.sub(r"(\d+(?:\.\d+)?)px", replace, STYLESHEET)


def _is_native_view_layout(layout):
    widget = layout.parentWidget()
    while widget is not None:
        if isinstance(widget, (QGraphicsView, QAbstractItemView)):
            return True
        if type(widget).__module__.startswith("NodeGraphQt"):
            return True
        widget = widget.parentWidget()
    return False


class UiScaleController(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.scale = 1.0
        self.layouts = []
        for layout in window.findChildren(QLayout):
            try:
                if not isValid(layout) or _is_native_view_layout(layout):
                    continue
                margins = layout.contentsMargins()
                self.layouts.append((layout, (margins.left(), margins.top(), margins.right(), margins.bottom()),
                                     layout.spacing()))
            except RuntimeError:
                continue
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(90)
        self.timer.timeout.connect(self.apply)
        window.installEventFilter(self)

    def eventFilter(self, obj, event):
        if obj is self.window and event.type() == QEvent.Resize:
            self.timer.start()
        return False

    def apply(self):
        scale = scale_for_size(self.window.width(), self.window.height())
        if abs(scale - self.scale) < .015:
            return
        self.scale = scale
        for layout, margins, spacing in self.layouts:
            if not isValid(layout):
                continue
            layout.setContentsMargins(*(round(v * scale) for v in margins))
            if spacing >= 0:
                layout.setSpacing(round(spacing * scale))
        self.window.setStyleSheet("" if abs(scale - 1) < .001 else scaled_stylesheet(scale))
        self.window.set_ui_scale(scale)
