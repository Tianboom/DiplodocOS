"""流程录制：把鼠标左键点击、键入文字、特殊键/组合键记录为登录步骤。"""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, Signal

from app.models.step import Step

_MODIFIER_SET = {"ctrl", "alt", "shift", "win"}
_MODIFIER_MAP = {
    "ctrl": "ctrl", "ctrl_l": "ctrl", "ctrl_r": "ctrl",
    "alt": "alt", "alt_l": "alt", "alt_r": "alt", "alt_gr": "alt",
    "shift": "shift", "shift_l": "shift", "shift_r": "shift",
    # pynput 在 Windows 上把 Win 键称为 cmd；pyautogui 需要 win
    "cmd": "win", "cmd_l": "win", "cmd_r": "win",
}


def _key_name(key) -> str:
    try:
        from pynput import keyboard
    except Exception:
        return ""
    if isinstance(key, keyboard.KeyCode):
        return (key.char or "").lower()
    name = getattr(key, "name", "") or ""
    return _MODIFIER_MAP.get(name, name)


def _point_in_rect(x: int, y: int, rect) -> bool:
    if not rect:
        return False
    rx, ry, rw, rh = rect
    return rx <= x <= rx + rw and ry <= y <= ry + rh


class FlowRecorder(QObject):
    """录制用户操作，实时发出步骤列表。"""

    steps_updated = Signal(list)
    stop_requested = Signal()
    error = Signal(str)

    def __init__(self, ignore_rect=None, parent=None):
        super().__init__(parent)
        self._ignore_rect = ignore_rect  # (x, y, w, h)，忽略落在本软件窗口内的点击
        self._lock = threading.Lock()
        self._steps: list[Step] = []
        self._text_buffer = ""
        self._modifiers: set[str] = set()
        self._mouse_listener = None
        self._keyboard_listener = None
        self._started = False

    # ---------- 启停 ----------
    def start(self) -> bool:
        if self._started:
            return True
        try:
            from pynput import keyboard, mouse
        except Exception as exc:
            self.error.emit(str(exc))
            return False

        self._steps = []
        self._text_buffer = ""
        self._modifiers.clear()
        try:
            self._mouse_listener = mouse.Listener(on_click=self._on_click)
            self._keyboard_listener = keyboard.Listener(
                on_press=self._on_press, on_release=self._on_release
            )
            self._mouse_listener.start()
            self._keyboard_listener.start()
            self._started = True
            return True
        except Exception as exc:
            self._stop_listeners()
            self.error.emit(str(exc))
            return False

    def stop(self) -> None:
        if not self._started:
            return
        self._flush_text()
        self._stop_listeners()
        self._started = False

    def snapshot(self) -> list[Step]:
        with self._lock:
            return list(self._steps)

    # ---------- 内部 ----------
    def _stop_listeners(self) -> None:
        for listener in (self._mouse_listener, self._keyboard_listener):
            if listener is not None:
                try:
                    listener.stop()
                except Exception:
                    pass
        self._mouse_listener = None
        self._keyboard_listener = None

    def _append(self, step: Step) -> None:
        with self._lock:
            self._steps.append(step)
        self._emit()

    def _emit(self) -> None:
        with self._lock:
            snapshot = list(self._steps)
        self.steps_updated.emit(snapshot)

    def _flush_text(self) -> None:
        with self._lock:
            text = self._text_buffer
            self._text_buffer = ""
        if text:
            self._append(Step(type="input_text", text=text))

    # ---------- 事件 ----------
    def _on_click(self, x, y, button, pressed) -> None:
        try:
            from pynput import mouse

            if not pressed or button != mouse.Button.left:
                return
        except Exception:
            return
        if _point_in_rect(int(x), int(y), self._ignore_rect):
            return
        self._flush_text()
        self._append(Step(type="click_point", x=int(x), y=int(y)))

    def _on_press(self, key) -> None:
        try:
            from pynput import keyboard
        except Exception:
            return

        if key == keyboard.Key.f9:
            self.stop_requested.emit()
            return

        name = _key_name(key)
        if name in _MODIFIER_SET:
            with self._lock:
                self._modifiers.add(name)
            return

        # 退格：从缓冲区删一个字符
        if key == keyboard.Key.backspace and not self._modifiers:
            with self._lock:
                self._text_buffer = self._text_buffer[:-1]
            return

        # 可打印字符（Shift 打大写也算文字）
        if isinstance(key, keyboard.KeyCode):
            char = key.char
            if char and char.isprintable() and self._modifiers <= {"shift"}:
                with self._lock:
                    self._text_buffer += char
                return

        # 组合键
        if self._modifiers:
            self._flush_text()
            combo = "+".join(sorted(self._modifiers) + [name])
            self._append(Step(type="hotkey", keys=combo))
            return

        # 其它特殊键
        if name:
            self._flush_text()
            self._append(Step(type="hotkey", keys=name))

    def _on_release(self, key) -> None:
        name = _key_name(key)
        if name in _MODIFIER_SET:
            with self._lock:
                self._modifiers.discard(name)
