"""自定义标题栏：品牌标题 + 最小化/最大化/退出按钮，支持按住拖动窗口。"""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QToolButton, QWidget

from app.ui.theme import OS_COLOR, TEXT
from app.ui.visuals import make_icon


class TitleBar(QWidget):
    minimize_clicked = Signal()
    maximize_clicked = Signal()
    close_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._drag_pos = None
        self.setObjectName("titleBar")
        self.setFixedHeight(44)

        title = QLabel(
            f'<span style="font-size:15pt; font-weight:600; color:{TEXT};">Diplodoc</span>'
            f'<span style="font-size:15pt; font-weight:600; color:{OS_COLOR};">OS</span>'
        )
        title.setTextFormat(Qt.RichText)
        self._title = title

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 0, 6, 0)
        layout.setSpacing(2)
        logo = QLabel(self)
        logo.setPixmap(make_icon("brand").pixmap(QSize(23, 26)))
        self._logo = logo
        self._background_button = None
        layout.addWidget(logo)
        layout.addSpacing(5)
        layout.addWidget(title)
        layout.addStretch(1)

        self.btn_min = self._make_button("minimize", "最小化")
        self.btn_max = self._make_button("maximize", "最大化")
        self.btn_close = self._make_button("close", "关闭窗口")
        self.btn_close.setObjectName("closeBtn")
        self.btn_min.clicked.connect(lambda: self.minimize_clicked.emit())
        self.btn_max.clicked.connect(lambda: self.maximize_clicked.emit())
        self.btn_close.clicked.connect(lambda: self.close_clicked.emit())

        layout.addWidget(self.btn_min)
        layout.addWidget(self.btn_max)
        layout.addWidget(self.btn_close)

    def _make_button(self, icon_name: str, tooltip: str) -> QToolButton:
        btn = QToolButton(self)
        btn.setObjectName("winBtn")
        btn.setIcon(make_icon(icon_name, "#625b72"))
        btn.setIconSize(QSize(18, 18))
        btn.setFixedSize(34, 30)
        btn.setToolTip(tooltip)
        btn.setAutoRaise(True)
        btn.setCursor(Qt.PointingHandCursor)
        return btn

    def set_background_menu(self, menu):
        button = QToolButton(self)
        button.setObjectName("winBtn")
        button.setText("后台  ▾")
        button.setMenu(menu)
        button.setPopupMode(QToolButton.InstantPopup)
        button.setMinimumHeight(30)
        self._background_button = button
        self.layout().insertWidget(self.layout().count() - 3, button)

    def set_ui_scale(self, scale):
        self.setFixedHeight(round(44 * scale))
        size = 15 * scale
        self._title.setText(
            f'<span style="font-size:{size:.1f}pt; font-weight:600; color:{TEXT};">Diplodoc</span>'
            f'<span style="font-size:{size:.1f}pt; font-weight:600; color:{OS_COLOR};">OS</span>'
        )
        self._logo.setPixmap(make_icon("brand").pixmap(QSize(round(23 * scale), round(26 * scale))))
        for button in (self.btn_min, self.btn_max, self.btn_close):
            button.setFixedSize(round(34 * scale), round(30 * scale))
            button.setIconSize(QSize(round(18 * scale), round(18 * scale)))
        if self._background_button is not None:
            self._background_button.setMinimumHeight(round(30 * scale))

    # ---- 拖动窗口 ----
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and not self.window().isMaximized():
            self._drag_pos = (
                event.globalPosition().toPoint()
                - self.window().frameGeometry().topLeft()
            )
            event.accept()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and (event.buttons() & Qt.LeftButton):
            if not self.window().isMaximized():
                self.window().move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.maximize_clicked.emit()
            event.accept()
        super().mouseDoubleClickEvent(event)
