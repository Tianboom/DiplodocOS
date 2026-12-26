"""鼠标键盘模拟执行器（基于 pyautogui），支持固定点位与屏幕识别点位。"""
from __future__ import annotations

import time

import pyautogui
import pyperclip

from app.core.mouse_preflight import DEFAULT_MOUSE_IDLE_SECONDS
from app.models.step import Step
from app.utils.hotkeys import parse_hotkey


class ExecutionCancelled(RuntimeError):
    """流程已收到停止请求。"""


class Automation:
    def __init__(self, log=None, vision=None, mouse_monitor=None):
        self._log = log or (lambda message: None)
        self.vision = vision
        self.mouse_monitor = mouse_monitor
        self.mouse_idle_seconds = DEFAULT_MOUSE_IDLE_SECONDS
        pyautogui.FAILSAFE = True   # 鼠标移到屏幕左上角可紧急中断
        pyautogui.PAUSE = 0.05

    def _suppress_mouse(self, seconds: float = 0.4) -> None:
        """忽略自动化自身产生的鼠标事件，避免被误判为用户操作。"""
        if self.mouse_monitor is not None:
            self.mouse_monitor.suppress(seconds)

    # ---------- 基础动作 ----------
    def screen_size(self):
        return pyautogui.size()

    def position(self):
        return pyautogui.position()

    def click_point(self, x, y, button: str = "left") -> None:
        self._suppress_mouse()
        pyautogui.click(x=int(x), y=int(y), button=button)

    def input_text(self, text: str, context=None) -> None:
        text = self._resolve(text, context)
        if not text:
            return
        if text.isascii():
            pyautogui.write(text, interval=0.02)
        else:
            # 中文等非 ASCII：写入剪贴板后 Ctrl+V，避免输入法/编码问题
            pyperclip.copy(text)
            time.sleep(0.08)
            pyautogui.hotkey("ctrl", "v")

    def hotkey(self, keys: str) -> None:
        parts = parse_hotkey(keys)
        if parts:
            pyautogui.hotkey(*parts)

    def wait(self, seconds: float, stop_event=None) -> None:
        duration = max(0.0, float(seconds))
        if stop_event is None:
            time.sleep(duration)
        elif stop_event.wait(duration):
            raise ExecutionCancelled("已停止")

    # ---------- 占位符替换 ----------
    def _resolve(self, text: str, context) -> str:
        """把 {number}/{号码} 替换为账号号码，{subject}/{科目} 替换为科目。"""
        if not text:
            return text
        context = context or {}
        number = context.get("number")
        subject = context.get("subject")
        if "{number}" in text or "{号码}" in text:
            if number is None:
                self._log("警告：文本包含 {number}，但当前无账号上下文，将按原样输入")
            else:
                text = text.replace("{number}", str(number)).replace("{号码}", str(number))
        if "{subject}" in text or "{科目}" in text:
            if subject is not None:
                text = text.replace("{subject}", str(subject)).replace("{科目}", str(subject))
        return text

    # ---------- 执行单步 ----------
    def execute(self, step: Step, context=None, stop_event=None) -> None:
        step_type = step.type
        if step_type == "click_point":
            self.click_point(step.x, step.y)
        elif step_type == "input_text":
            self.input_text(step.text, context)
        elif step_type == "hotkey":
            self.hotkey(step.keys)
        elif step_type == "wait":
            self.wait(step.seconds, stop_event)
        elif step_type == "click_image":
            result = self._require_vision().find_template(
                step.image, threshold=step.threshold
            )
            if result is None:
                raise RuntimeError(f"未找到模板图：{step.image}")
            self.click_point(result.x, result.y)
        elif step_type == "click_color":
            result = self._require_vision().find_color(
                (step.r, step.g, step.b), tolerance=step.tolerance
            )
            if result is None:
                raise RuntimeError(f"未找到颜色：RGB({step.r},{step.g},{step.b})")
            self.click_point(result.x, result.y)
        else:
            raise ValueError(f"未知步骤类型：{step_type}")

    def _require_vision(self):
        if self.vision is None:
            raise RuntimeError("未初始化屏幕识别模块")
        return self.vision
