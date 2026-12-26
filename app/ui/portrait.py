"""侧栏人物图，始终按原图宽高比完整显示。"""
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget


class Portrait(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        path = Path(__file__).resolve().parent / "assets" / "character.png"
        self._image = QPixmap(str(path))
        self._scale = 1.0
        self._preview = QPixmap()
        self._preview_size = QSize()
        self.setAccessibleName("人物插画")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

    def sizeHint(self):
        width = round(194 * self._scale)
        height = round(width * self._image.height() / self._image.width()) if not self._image.isNull() else 0
        return QSize(width, height)

    def minimumSizeHint(self):
        return QSize(0, 0)

    def set_ui_scale(self, scale):
        self._scale = scale
        self.updateGeometry()
        self.update()

    def paintEvent(self, event):
        if self._image.isNull() or self.width() < 2 or self.height() < 2:
            return
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        size = self._image.size()
        size.scale(self.size(), Qt.KeepAspectRatio)
        pixel_size = size * self.devicePixelRatioF()
        if pixel_size != self._preview_size:
            self._preview = self._image.scaled(pixel_size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self._preview_size = pixel_size
        target = QRectF((self.width() - size.width()) / 2, (self.height() - size.height()) / 2,
                        size.width(), size.height())
        painter.drawPixmap(target, self._preview, QRectF(self._preview.rect()))
