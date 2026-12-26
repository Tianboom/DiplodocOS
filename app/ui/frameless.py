"""无边框窗口：拖拽四边/四角调整大小。"""
from __future__ import annotations

import sys
from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QApplication

# 触发缩放的边缘判距（像素）
MARGIN = 6


def _edges_at(widget, pos) -> Qt.Edges:
    m = MARGIN
    r = widget.rect()
    edges = Qt.Edges(0)
    if pos.x() <= m:
        edges |= Qt.LeftEdge
    if pos.x() >= r.width() - m:
        edges |= Qt.RightEdge
    if pos.y() <= m:
        edges |= Qt.TopEdge
    if pos.y() >= r.height() - m:
        edges |= Qt.BottomEdge
    return edges


def _cursor_for(edges: Qt.Edges):
    tb = edges & (Qt.TopEdge | Qt.BottomEdge)
    lr = edges & (Qt.LeftEdge | Qt.RightEdge)
    if tb and lr:
        if edges in (Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.BottomEdge):
            return Qt.SizeFDiagCursor
        return Qt.SizeBDiagCursor
    if tb:
        return Qt.SizeVerCursor
    if lr:
        return Qt.SizeHorCursor
    return None


class FramelessResizeMixin:
    """混入无边框窗口，提供四边/四角缩放。

    用法：`class XxxWindow(FramelessResizeMixin, QMainWindow/QWidget)`，
    并在子类 `__init__` 末尾调用 `self._init_frameless_resize()`。
    """

    def _init_frameless_resize(self) -> None:
        self.setMouseTracking(True)
        QApplication.instance().installEventFilter(self)

    def nativeEvent(self, event_type, message):
        # Windows 拖动窗口边缘时维持宽高比。
        if sys.platform == "win32" and getattr(self, "_lock_aspect_ratio", False):
            import ctypes
            from ctypes import wintypes
            try:
                msg = ctypes.cast(int(message), ctypes.POINTER(wintypes.MSG)).contents
                if msg.message == 0x0214:  # WM_SIZING
                    rect = ctypes.cast(msg.lParam, ctypes.POINTER(wintypes.RECT)).contents
                    edge = int(msg.wParam)
                    ratio = 1180 / 800
                    if edge in (3, 6):  # 上、下边
                        rect.right = rect.left + round((rect.bottom - rect.top) * ratio)
                    else:
                        height = round((rect.right - rect.left) / ratio)
                        if edge in (4, 5):  # 左上、右上
                            rect.top = rect.bottom - height
                        else:
                            rect.bottom = rect.top + height
                    return True, 1
            except (ValueError, TypeError, OSError):
                pass
        return super().nativeEvent(event_type, message)

    def eventFilter(self, obj, event):
        if not self.isVisible() or self.isMaximized() or self.windowHandle() is None:
            return super().eventFilter(obj, event)

        etype = event.type()
        if etype not in (QEvent.MouseMove, QEvent.MouseButtonPress):
            return super().eventFilter(obj, event)

        gp = event.globalPosition().toPoint()
        if not self.frameGeometry().contains(gp):
            return super().eventFilter(obj, event)

        pos = self.mapFromGlobal(gp)

        # 标题栏区域交给拖动，不触发缩放（避免顶部边缘与拖动冲突）
        title_bar = getattr(self, "title_bar", None)
        if title_bar is not None and title_bar.geometry().contains(pos):
            return super().eventFilter(obj, event)

        edges = _edges_at(self, pos)
        if etype == QEvent.MouseMove:
            cursor = _cursor_for(edges)
            if cursor is not None:
                self.setCursor(cursor)
            else:
                self.unsetCursor()
        elif (
            etype == QEvent.MouseButtonPress
            and event.button() == Qt.LeftButton
            and edges
        ):
            self.windowHandle().startSystemResize(edges)
            return True

        return super().eventFilter(obj, event)
