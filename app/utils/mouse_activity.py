"""全局鼠标活动检测：用户使用鼠标时，自动化操作让路。

- 使用 pynput 监听全局鼠标移动 / 点击 / 滚轮；
- 自动化自身产生的鼠标事件通过 suppress() 短暂忽略，避免误判；
- is_user_active() 判断最近一段时间内是否有鼠标活动；
"""
from __future__ import annotations

import threading
import time


class MouseActivityMonitor:
    def __init__(self, window: float = 2.0):
        self.window = window
        self._lock = threading.Lock()
        self._last_activity = 0.0
        self._suppress_until = 0.0
        self._listener = None

    # ---------- 监听器 ----------
    def start(self) -> bool:
        if self._listener is not None:
            return True
        try:
            from pynput import mouse

            self._listener = mouse.Listener(
                on_move=self._on_move,
                on_click=self._on_click,
                on_scroll=self._on_scroll,
            )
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

    # ---------- 活动记录 ----------
    def _record(self) -> None:
        now = time.monotonic()
        with self._lock:
            if now < self._suppress_until:
                return
            self._last_activity = now

    def _on_move(self, x, y) -> None:
        self._record()

    def _on_click(self, x, y, button, pressed) -> None:
        self._record()

    def _on_scroll(self, x, y, dx, dy) -> None:
        self._record()

    def suppress(self, seconds: float = 0.4) -> None:
        """忽略接下来 seconds 秒内的鼠标事件（自动化自身操作）。"""
        now = time.monotonic()
        with self._lock:
            self._suppress_until = max(self._suppress_until, now + max(0.0, seconds))

    def is_user_active(self, window: float | None = None) -> bool:
        """最近 window 秒内是否有鼠标活动。"""
        span = self.window if window is None else window
        now = time.monotonic()
        with self._lock:
            return self._last_activity > 0.0 and (now - self._last_activity) < span

    def clear(self) -> None:
        with self._lock:
            self._last_activity = 0.0
