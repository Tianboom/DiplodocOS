"""银紫色欢迎页。"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QLabel, QPushButton, QSizeGrip, QVBoxLayout, QWidget

from app.ui.frameless import FramelessResizeMixin
from app.ui.theme import MUTED, OS_COLOR, TEXT
from app.ui.visuals import brand_icon, paint_welcome
from app.ui.ui_scale import UiScaleController


class WelcomeWindow(FramelessResizeMixin, QWidget):
    entered = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._lock_aspect_ratio = True
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setWindowIcon(brand_icon())
        self.setMinimumSize(944, 640)
        kicker = QLabel("D I P L O D O C  /  W O R K S P A C E")
        kicker.setStyleSheet(f"color: {OS_COLOR}; font-size: 12px; font-weight: 600;")
        title = QLabel(f'<span style="color:{TEXT};">Diplodoc</span><span style="color:{OS_COLOR};">OS</span>')
        title.setStyleSheet("font-size: 55px; font-weight: 600;")
        self._title = title
        subtitle = QLabel("账号、课程表与流程工作空间")
        subtitle.setStyleSheet(f"color: {MUTED}; font-size: 16px;")
        enter = QPushButton("进入工作空间  →")
        enter.setProperty("role", "primary")
        enter.setCursor(Qt.PointingHandCursor)
        enter.clicked.connect(self.entered)
        credit = QLabel("JurassicTech  ·  Designant: Tian feat. DeepSeek Harness")
        credit.setStyleSheet(f"color: {MUTED}; font-size: 12px;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(64, 40, 40, 32)
        layout.setSpacing(10)
        layout.addStretch(2)
        layout.addWidget(kicker)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addSpacing(18)
        layout.addWidget(enter, 0, Qt.AlignLeft)
        layout.addStretch(3)
        layout.addWidget(credit)
        self._size_grip = QSizeGrip(self)
        self._init_frameless_resize()
        self._scale_controller = UiScaleController(self)

    def set_ui_scale(self, scale):
        self._title.setStyleSheet(f"font-size: {round(55 * scale)}px; font-weight: 600;")

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_welcome(painter, self.rect())
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.entered.emit()
        super().mousePressEvent(event)
