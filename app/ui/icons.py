"""
Прості лінійні іконки для панелі інструментів.
Малюються кодом (QPainter), тому не потребують файлів і підлаштовуються
під колір теми: при перемиканні темна/світла іконки перемальовуються.
"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

_SIZE = 48          # малюємо з запасом, щоб іконки були чіткими на екранах з масштабом
_GRID = 24          # координати нижче задано на сітці 24x24


def make_icon(name, color):
    pm = QPixmap(_SIZE, _SIZE)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(_SIZE / _GRID, _SIZE / _GRID)
    pen = QPen(QColor(color), 1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    if name == "image":                     # рамка з горами і сонцем
        p.drawRoundedRect(QRectF(3, 4.5, 18, 15), 2.5, 2.5)
        path = QPainterPath(QPointF(3.5, 17))
        for x, y in ((9, 11.5), (13.5, 16), (16.5, 13), (20.5, 17)):
            path.lineTo(x, y)
        p.drawPath(path)
        p.drawEllipse(QPointF(15.5, 9), 1.6, 1.6)

    elif name == "images":                  # дві рамки одна за одною
        p.drawRoundedRect(QRectF(3, 8, 14, 12), 2, 2)
        back = QPainterPath(QPointF(7, 8))
        back.lineTo(7, 6)
        back.quadTo(7, 4, 9, 4)
        back.lineTo(19, 4)
        back.quadTo(21, 4, 21, 6)
        back.lineTo(21, 14)
        back.quadTo(21, 16, 19, 16)
        back.lineTo(17, 16)
        p.drawPath(back)
        path = QPainterPath(QPointF(3.5, 17.5))
        for x, y in ((8, 13), (12, 17), (16.5, 13.5)):
            path.lineTo(x, y)
        p.drawPath(path)

    elif name == "play":                    # трикутник "запуск"
        path = QPainterPath(QPointF(8, 5.5))
        path.lineTo(18.5, 12)
        path.lineTo(8, 18.5)
        path.closeSubpath()
        p.setBrush(QColor(color))
        p.drawPath(path)

    elif name == "compare":                 # стовпчикова діаграма
        p.drawLine(QPointF(3.5, 20), QPointF(20.5, 20))
        thick = QPen(pen)
        thick.setWidthF(3)
        p.setPen(thick)
        p.drawLine(QPointF(7, 17), QPointF(7, 12))
        p.drawLine(QPointF(12, 17), QPointF(12, 5.5))
        p.drawLine(QPointF(17, 17), QPointF(17, 9))

    elif name == "save":                    # стрілка вниз у лоток
        p.drawLine(QPointF(12, 4), QPointF(12, 14.5))
        arrow = QPainterPath(QPointF(7.5, 10.5))
        arrow.lineTo(12, 15)
        arrow.lineTo(16.5, 10.5)
        p.drawPath(arrow)
        tray = QPainterPath(QPointF(4, 15))
        tray.lineTo(4, 18)
        tray.quadTo(4, 20, 6, 20)
        tray.lineTo(18, 20)
        tray.quadTo(20, 20, 20, 18)
        tray.lineTo(20, 15)
        p.drawPath(tray)

    p.end()
    return QIcon(pm)
