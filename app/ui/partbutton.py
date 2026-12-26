"""兼容原有控件名称，按钮外观由全局主题绘制。"""
from PySide6.QtWidgets import QPushButton, QTabBar


class PartButton(QPushButton):
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        if text in {"导入 txt 账号文件", "开始调度", "运行流程", "保存流程", "开始录制流程"}:
            self.setProperty("role", "primary")
        elif text in {"删除选中", "清空", "停止", "停止调度"}:
            self.setProperty("role", "danger")


class PartTabBar(QTabBar):
    """保留兼容接口，页签由 Qt 主题绘制。"""
    pass
