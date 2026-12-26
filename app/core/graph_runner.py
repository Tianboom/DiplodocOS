"""节点流程执行器：从「开始」节点沿连线执行，支持 IF 分支。"""
from __future__ import annotations

from threading import Event

from PySide6.QtCore import QThread, Signal

from app.core.automation import Automation, ExecutionCancelled
from app.core.mouse_preflight import wait_for_mouse_idle
from app.models.flow import Condition
from app.models.step import Step

MAX_NODES = 500


class GraphRunner(QThread):
    progress = Signal(str)
    finished_ok = Signal()
    failed = Signal(str)

    def __init__(self, snapshot: dict, automation: Automation, context=None, parent=None):
        super().__init__(parent)
        self._snapshot = snapshot
        self._automation = automation
        self._context = dict(context or {})
        self._stop_event = Event()
        self._aborted = False

    def stop(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        try:
            if not wait_for_mouse_idle(
                self._automation.mouse_monitor,
                self._automation.mouse_idle_seconds,
                self._stop_event,
                self.progress.emit,
            ):
                self._aborted = True
                if self._stop_event.is_set():
                    self.progress.emit("已停止")
                return
            self._execute()
            if not self._aborted:
                self.finished_ok.emit()
        except ExecutionCancelled:
            self._aborted = True
            self.progress.emit("已停止")
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))

    def _execute(self) -> None:
        nodes = self._snapshot.get("nodes", {})
        edges = self._snapshot.get("edges", {})
        current = self._snapshot.get("start_id")

        if not current or current not in nodes:
            raise RuntimeError("流程没有「开始」节点")

        count = 0
        while current:
            if self._stop_event.is_set():
                self._aborted = True
                self.progress.emit("已停止")
                return
            count += 1
            if count > MAX_NODES:
                raise RuntimeError("流程执行步数过多，可能存在死循环")

            node = nodes.get(current)
            if node is None:
                raise RuntimeError(f"找不到节点：{current}")
            kind = node.get("type")

            if kind == "end":
                self.progress.emit("流程结束")
                return

            if kind == "start":
                current = edges.get(current, {}).get("out")
                continue

            if kind == "step":
                step = Step.from_dict(node.get("step", {}))
                self.progress.emit(f"执行：{step.summary()}")
                self._automation.execute(step, self._context, stop_event=self._stop_event)
                current = edges.get(current, {}).get("out")
                continue

            if kind == "if":
                condition = Condition.from_dict(node.get("condition", {}))
                result = self._evaluate(condition)
                branch = "true" if result else "false"
                self.progress.emit(
                    f"判断【{condition.label()}】：{'成立' if result else '不成立'} → {branch}"
                )
                current = edges.get(current, {}).get(branch)
                continue

            raise RuntimeError(f"未知节点类型：{kind}")

        self.progress.emit("流程结束（无后续节点）")

    def _evaluate(self, condition: Condition) -> bool:
        vision = self._automation.vision
        if vision is None:
            raise RuntimeError("未初始化屏幕识别模块")
        if condition.kind == "image_exists":
            return (
                vision.find_template(condition.image, threshold=condition.threshold)
                is not None
            )
        if condition.kind == "color_exists":
            return (
                vision.find_color(
                    (condition.r, condition.g, condition.b),
                    tolerance=condition.tolerance,
                )
                is not None
            )
        if condition.kind == "always_true":
            return True
        raise RuntimeError(f"未知条件类型：{condition.kind}")
