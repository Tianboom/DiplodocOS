"""银白、银灰与紫色的全局 Qt 主题。"""
from pathlib import Path
from PySide6.QtGui import QFontDatabase

BG = "#F4F3F8"
SURFACE = "#FFFFFF"
SURFACE_2 = "#EAE9F0"
BORDER = "#D6D3E0"
TEXT = "#242130"
MUTED = "#676375"
ACCENT = "#7150B8"
ACCENT_TEXT = "#FFFFFF"
OS_COLOR = "#7150B8"
DARK_PURPLE = "#6343A6"
_ASSETS = Path(__file__).resolve().parent / "assets"
CHECK_ICON = (_ASSETS / "check-purple.svg").as_posix()
CHEVRON_ICON = (_ASSETS / "chevron-purple.svg").as_posix()
FONT_EN = "Segoe UI"
FONT_ZH = "Microsoft YaHei UI"


def register_fonts() -> None:
    # 使用系统字体，保持 Windows 缩放与中文回退一致。
    pass


STYLESHEET = f"""
QWidget {{
    font-family: "{FONT_EN}", "{FONT_ZH}", "Microsoft YaHei";
    font-size: 13px;
    color: {TEXT};
}}
QMainWindow, QDialog {{ background: {BG}; }}
QWidget#appContent, QWidget#pageHost {{ background: {BG}; }}
QWidget#titleBar {{
    background: #F9F8FC;
    border-bottom: 1px solid {BORDER};
}}
QWidget#sideNav {{
    background: #E4E2EC;
    border-right: 1px solid {BORDER};
}}
QLabel#navCaption, QLabel#pageSubtitle, QLabel#sectionCaption {{ color: {MUTED}; }}
QLabel#pageTitle {{ font-size: 25px; font-weight: 600; color: {TEXT}; }}
QPushButton {{
    background: #FFFFFF; color: {TEXT};
    border: 1px solid {BORDER}; border-radius: 7px;
    padding: 7px 12px; min-height: 18px;
}}
QPushButton:hover {{ background: #F1EBFC; border-color: #AA93D6; }}
QPushButton:pressed {{ background: #E5DBF6; border-color: {ACCENT}; }}
QPushButton:focus {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ background: #EDEBF1; color: #888394; border-color: #DCD9E3; }}
QPushButton[role="primary"] {{ background: {ACCENT}; color: white; border-color: {ACCENT}; }}
QPushButton[role="primary"]:hover {{ background: #6241AA; }}
QPushButton[role="primary"]:pressed {{ background: #523294; }}
QPushButton[role="primary"]:disabled {{ background: #E5E1EB; color: #8D8798; border-color: {BORDER}; }}
QPushButton[role="danger"] {{ color: #88465D; }}
QPushButton[role="danger"]:hover {{ background: #F8E8EF; border-color: #C889A1; }}
QPushButton#navButton {{
    text-align: left; padding: 11px 12px; min-height: 22px;
    border: 1px solid transparent; background: transparent; color: #514C61;
}}
QPushButton#navButton:hover {{ background: #E1DBED; }}
QPushButton#navButton:checked {{
    background: #DDD1F3; color: #50318D; border: 1px solid #C6B4E5; font-weight: 600;
}}
QToolButton#winBtn {{ background: transparent; border: none; border-radius: 6px; }}
QToolButton#winBtn:hover {{ background: #E6DDF4; }}
QToolButton#closeBtn {{ background: transparent; border: none; border-radius: 6px; }}
QToolButton#closeBtn:hover {{ background: #B9435F; }}
QTabWidget::pane {{ background: {BG}; border: none; }}
QTabBar::tab {{ background: {SURFACE}; padding: 8px 16px; color: {MUTED}; }}
QTabBar::tab:selected {{ background: #E5DAF7; color: {DARK_PURPLE}; }}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTimeEdit, QDateTimeEdit {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 6px;
    padding: 5px 8px; color: {TEXT}; min-height: 19px;
    selection-background-color: #DCCCF5; selection-color: {TEXT};
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QTimeEdit:focus {{
    border: 1px solid {ACCENT};
}}
QComboBox::drop-down {{ width: 22px; border: none; }}
QComboBox::down-arrow {{ image: url("{CHEVRON_ICON}"); width: 12px; height: 8px; }}
QComboBox QAbstractItemView {{
    background: white; border: 1px solid {BORDER}; selection-background-color: #E6DCF7;
    selection-color: {TEXT}; color: {TEXT};
}}
QAbstractItemView {{
    background: {SURFACE}; color: {TEXT}; border: 1px solid {BORDER};
    selection-background-color: #E7DDF8; selection-color: {TEXT};
    alternate-background-color: #F6F4FA;
}}
QTableWidget {{ gridline-color: #E0DDE8; border-radius: 8px; }}
QHeaderView::section {{
    background: {SURFACE_2}; color: #514B60; border: none;
    border-bottom: 1px solid {BORDER}; padding: 7px;
}}
QTableCornerButton::section {{ background: {SURFACE_2}; border: 1px solid {BORDER}; }}
QTextEdit, QPlainTextEdit {{
    background: white; color: {TEXT}; border: 1px solid {BORDER}; border-radius: 8px;
    selection-background-color: #E5D9FA; selection-color: {TEXT};
}}
QStatusBar, QMenuBar {{ background: {SURFACE_2}; color: {MUTED}; }}
QMenuBar::item:selected, QMenu::item:selected {{ background: #E6DBF8; color: {DARK_PURPLE}; }}
QMenu {{ background: white; border: 1px solid {BORDER}; padding: 4px; }}
QMenu::item {{ padding: 6px 24px 6px 12px; border-radius: 4px; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 4px; }}
QCheckBox {{ spacing: 7px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid #A49BAE; border-radius: 4px; background: white; }}
QCheckBox::indicator:checked {{ image: url("{CHECK_ICON}"); border-color: {ACCENT}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
    background: #BFB7CC; border-radius: 4px; min-height: 24px; min-width: 24px;
}}
QScrollBar::handle:hover {{ background: #A79BB9; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QSplitter::handle {{ background: #DCD8E5; }}
QSplitter::handle:vertical {{ height: 5px; }}
QSplitter::handle:horizontal {{ width: 5px; }}
QGroupBox {{ border: 1px solid {BORDER}; border-radius: 8px; margin-top: 12px; padding: 10px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; color: {MUTED}; }}
"""
