"""在流程开始前检查鼠标活动，支持可取消的延后等待。"""
from __future__ import annotations

from threading import Event

RETRY_SECONDS = 60
MAX_DELAYS = 2
DEFAULT_MOUSE_IDLE_SECONDS = 2
MAX_MOUSE_IDLE_SECONDS = 3600


def wait_for_mouse_idle(monitor, seconds: int, stop_event: Event, log) -> bool:
    """最多延后两次。返回 False 表示取消或因持续活动跳过。"""
    if stop_event.is_set():
        return False
    if monitor is None:
        return True

    delays = 0
    while not stop_event.is_set():
        if not monitor.is_user_active(seconds):
            return True
        if delays >= MAX_DELAYS:
            log("鼠标仍有活动，已达到两次延后上限，跳过本次流程")
            return False
        delays += 1
        log(f"最近 {seconds} 秒检测到鼠标活动，第 {delays} 次延后 1 分钟")
        if stop_event.wait(RETRY_SECONDS):
            return False
    return False
