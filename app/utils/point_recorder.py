"""鼠标点位录制：监听全局热键（默认 F8），记录当前鼠标坐标。"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal


class PointRecorder(QObject):
    """按热键时发出 point_captured(x, y)。"""

    point_captured = Signal(int, int)

    def __init__(self, hotkey: str = "<f8>", parent=None):
        super().__init__(parent)
        self._hotkey = hotkey
        self._listener = None

    def is_active(self) -> bool:
        return self._listener is not None

    def start(self) -> bool:
        if self._listener is not None:
            return True
        try:
            from pynput import keyboard

            self._listener = keyboard.GlobalHotKeys({self._hotkey: self._on_trigger})
            self._listener.start()
            return True
        except Exception:
            self._listener = None
            return False

    def stop(self) -> None:
        listener = self._listener
        self._listener = None
        if listener is not None:
            try:
                listener.stop()
            except Exception:
                pass

    def _on_trigger(self) -> None:
        try:
            import pyautogui

            x, y = pyautogui.position()
        except Exception:
            return
        self.point_captured.emit(int(x), int(y))
