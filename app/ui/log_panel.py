"""调试日志面板：界面实时显示 + 写入 logs/run.log。"""
from __future__ import annotations

from PySide6.QtWidgets import QLabel, QTextEdit, QVBoxLayout, QWidget

from app.utils import config
from app.utils.beijing_time import beijing_now_str


class LogPanel(QWidget):
    """只读日志控件。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        config.ensure_dirs()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 0)
        caption = QLabel("运行日志", self)
        caption.setObjectName("sectionCaption")
        layout.addWidget(caption)
        self.text = QTextEdit(self)
        self.text.setReadOnly(True)
        self.text.setStyleSheet(
            "font-family: Consolas, 'Microsoft YaHei'; font-size: 12px;"
        )
        layout.addWidget(self.text)

    def log(self, message: str, level: str = "INFO") -> None:
        """追加一条带北京时间的日志，并落盘。"""
        line = f"[{beijing_now_str()}] [{level}] {message}"
        self.text.append(line)
        try:
            config.ensure_dirs()
            with config.LOG_FILE.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
        except OSError:
            pass
