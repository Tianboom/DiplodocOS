"""主窗口导航与页面标题。"""
from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import QButtonGroup, QLabel, QPushButton, QVBoxLayout, QWidget

from app.ui.visuals import make_icon
from app.ui.portrait import Portrait

PAGES = (
    ("账号管理", "管理账号号码与科目对应关系。", "accounts"),
    ("课程表", "选择执行课表，管理课程时间与调度。", "calendar"),
    ("流程编辑", "编辑节点、连接步骤并运行流程。", "flow"),
    ("设置", "调整执行前的鼠标活动检测。", "settings"),
)


class SideNavigation(QWidget):
    page_requested = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("sideNav")
        self.setFixedWidth(220)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 25, 13, 16)
        layout.setSpacing(6)
        caption = QLabel("工作空间", self)
        caption.setObjectName("navCaption")
        layout.addWidget(caption)
        layout.addSpacing(7)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = []
        for index, (name, _, icon) in enumerate(PAGES):
            button = QPushButton(make_icon(icon), name, self)
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setIconSize(QSize(20, 20))
            button.setMinimumHeight(42)
            self.group.addButton(button, index)
            button.clicked.connect(lambda _checked=False, i=index: self.page_requested.emit(i))
            layout.addWidget(button)
            self.buttons.append(button)
        layout.addStretch(1)
        self.portrait = Portrait(self)
        self.portrait.setMaximumHeight(320)
        layout.addWidget(self.portrait)
        layout.addSpacing(5)
        footer = QLabel("DIPLODOCOS", self)
        footer.setObjectName("navCaption")
        layout.addWidget(footer)
        self.set_current(0)

    def set_ui_scale(self, scale):
        self.setFixedWidth(round(220 * scale))
        for button in self.buttons:
            button.setMinimumHeight(round(42 * scale))
            button.setIconSize(QSize(round(20 * scale), round(20 * scale)))
        self.portrait.setMaximumHeight(round(320 * scale))
        self.portrait.set_ui_scale(scale)

    def set_current(self, index):
        for i, button in enumerate(self.buttons):
            button.setChecked(i == index)
            button.setIcon(make_icon(PAGES[i][2], "#6343a6" if i == index else "#716b80"))


class PageHeading(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        self.title = QLabel(self)
        self.title.setObjectName("pageTitle")
        self.subtitle = QLabel(self)
        self.subtitle.setObjectName("pageSubtitle")
        layout.addWidget(self.title)
        layout.addWidget(self.subtitle)
        self.set_current(0)

    def set_current(self, index):
        name, description, _ = PAGES[index]
        self.title.setText(name)
        self.subtitle.setText(description)
