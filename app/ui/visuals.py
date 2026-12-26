"""原版恐龙品牌图标与界面线性图标。"""
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap

_ASSETS = Path(__file__).resolve().parent / "assets"


def brand_icon():
    return QIcon(str(_ASSETS / "dip.ico"))


@lru_cache(maxsize=1)
def _brand_image():
    return QPixmap(str(_ASSETS / "dip.png"))


def make_icon(kind, color="#625480", size=24):
    if kind == "brand":
        return brand_icon()
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.scale(size * 2 / 24, size * 2 / 24)
    painter.setPen(QPen(QColor(color), 1.65, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.setBrush(Qt.NoBrush)
    if kind == "accounts":
        painter.drawEllipse(QRectF(8, 3, 8, 8))
        path = QPainterPath(QPointF(4, 21))
        path.cubicTo(4, 12, 20, 12, 20, 21)
        painter.drawPath(path)
    elif kind == "calendar":
        painter.drawRoundedRect(QRectF(3, 5, 18, 16), 3, 3)
        painter.drawLine(3, 10, 21, 10)
        painter.drawLine(8, 3, 8, 7)
        painter.drawLine(16, 3, 16, 7)
        painter.drawLine(8, 15, 11, 15)
        painter.drawLine(15, 15, 17, 15)
    elif kind == "flow":
        painter.drawRoundedRect(QRectF(3, 3, 7, 6), 1.4, 1.4)
        painter.drawRoundedRect(QRectF(14, 15, 7, 6), 1.4, 1.4)
        path = QPainterPath(QPointF(6.5, 9))
        path.lineTo(6.5, 18)
        path.lineTo(14, 18)
        painter.drawPath(path)
    elif kind == "settings":
        for y, x in ((6, 8), (12, 15), (18, 10)):
            painter.drawLine(3, y, 21, y)
            painter.setBrush(QColor("#f4f3f8"))
            painter.drawEllipse(QRectF(x - 2, y - 2, 4, 4))
            painter.setBrush(Qt.NoBrush)
    elif kind == "minimize":
        painter.drawLine(5, 15, 19, 15)
    elif kind == "maximize":
        painter.drawRoundedRect(QRectF(6, 6, 12, 12), 1, 1)
    elif kind == "close":
        painter.drawLine(6, 6, 18, 18)
        painter.drawLine(18, 6, 6, 18)
    painter.end()
    pixmap.setDevicePixelRatio(2)
    return QIcon(pixmap)


def paint_welcome(painter, rect):
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    gradient = QLinearGradient(0, 0, rect.width(), rect.height())
    gradient.setColorAt(0, QColor("#faf9fd"))
    gradient.setColorAt(.62, QColor("#f0ebfa"))
    gradient.setColorAt(1, QColor("#d9cef0"))
    painter.fillRect(rect, gradient)
    painter.save()
    painter.translate(rect.width() * .67, rect.height() * .16)
    scale = min(rect.width() / 1180, rect.height() / 650)
    painter.scale(scale, scale)
    painter.setPen(QPen(QColor("#c0afdd"), 1))
    for offset in range(-150, 280, 35):
        painter.drawLine(offset, 420, offset + 390, 0)
    box = QRectF(30, 35, 270, 270)
    clip = QPainterPath()
    clip.addRoundedRect(box, 32, 32)
    painter.save()
    painter.setClipPath(clip)
    image = _brand_image()
    if not image.isNull():
        painter.drawPixmap(box, image, QRectF(image.rect()))
    painter.restore()
    painter.setPen(QPen(QColor("#b7a5d5"), 1))
    painter.setBrush(Qt.NoBrush)
    painter.drawRoundedRect(box, 32, 32)
    painter.restore()
