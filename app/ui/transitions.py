"""短距离位移与淡入，支持快速切换及系统减少动画设置。"""
import ctypes
import sys

from PySide6.QtCore import QObject, QPoint, QParallelAnimationGroup, QPropertyAnimation, QEasingCurve
from PySide6.QtWidgets import QGraphicsOpacityEffect


def animations_enabled():
    if sys.platform == "win32":
        try:
            enabled = ctypes.c_int(1)
            # SPI_GETCLIENTAREAANIMATION
            if ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0):
                return bool(enabled.value)
        except (AttributeError, OSError):
            pass
    return True


class PageTransitions(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._group = None
        self._page = None
        self._origin = QPoint()
        self._effect = None

    def stop(self):
        group, page, effect = self._group, self._page, self._effect
        self._group = self._page = self._effect = None
        if group is not None:
            group.stop()
            group.deleteLater()
        if page is not None:
            page.move(self._origin)
            if effect is not None:
                page.setGraphicsEffect(None)

    def play(self, page, direction=1, fade=True):
        self.stop()
        if not animations_enabled() or not page.isVisible():
            return
        self._page = page
        self._origin = page.pos()
        group = QParallelAnimationGroup(self)
        self._group = group

        slide = QPropertyAnimation(page, b"pos", group)
        slide.setDuration(220)
        slide.setStartValue(self._origin + QPoint(12 * direction, 0))
        slide.setEndValue(self._origin)
        slide.setEasingCurve(QEasingCurve.OutCubic)
        group.addAnimation(slide)

        if fade:
            effect = QGraphicsOpacityEffect(page)
            page.setGraphicsEffect(effect)
            self._effect = effect
            effect.setOpacity(.84)
            opacity = QPropertyAnimation(effect, b"opacity", group)
            opacity.setDuration(190)
            opacity.setStartValue(.84)
            opacity.setEndValue(1.0)
            opacity.setEasingCurve(QEasingCurve.OutCubic)
            group.addAnimation(opacity)

        def finish():
            if self._group is group:
                self.stop()

        group.finished.connect(finish)
        group.start()
