"""北京时间定时调度引擎（课程表版）。

后台线程按北京时间轮询课程表：
命中「今天 + 当前 HH:MM」的已启用格子就触发一次；
同一天同一格（key）只触发一次。
"""
from __future__ import annotations

from typing import Callable, Iterable

from PySide6.QtCore import QThread, Signal

from app.models.timetable import TriggerDef
from app.utils.beijing_time import beijing_now


class SchedulerWorker(QThread):
    triggered = Signal(object)  # 参数：TriggerDef

    def __init__(
        self,
        triggers_provider: Callable[[], Iterable[TriggerDef]],
        parent=None,
    ):
        super().__init__(parent)
        self._triggers_provider = triggers_provider
        self._stop_requested = False
        self._fired_keys: set = set()

    def stop(self) -> None:
        self._stop_requested = True

    def run(self) -> None:
        last_date = None
        while not self._stop_requested:
            now = beijing_now()
            today = now.date()

            # 跨天清空「今日已触发」记录
            if today != last_date:
                self._fired_keys.clear()
                last_date = today

            current_hhmm = now.strftime("%H:%M")
            weekday = now.weekday()

            try:
                triggers = list(self._triggers_provider())
            except Exception:
                triggers = []

            for trigger in triggers:
                if trigger.weekday != -1 and trigger.weekday != weekday:
                    continue
                if trigger.time != current_hhmm:
                    continue
                key = (today, trigger.key)
                if key in self._fired_keys:
                    continue
                self._fired_keys.add(key)
                self.triggered.emit(trigger)

            self.msleep(500)
