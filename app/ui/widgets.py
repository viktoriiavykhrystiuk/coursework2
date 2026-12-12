"""Невеликі власні віджети: секція панелі, картка показника, слот зображення,
повзунок з підписом і стовпчикова діаграма."""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QSlider,
                               QVBoxLayout, QWidget)

from .image_view import bgr_to_pixmap


class Section(QFrame):
    """Картка бічної панелі із заголовком."""

    def __init__(self, title):
        super().__init__()
        self.setObjectName("section")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(12, 10, 12, 12)
        self.body.setSpacing(8)
        label = QLabel(title)
        label.setObjectName("sectionTitle")
        self.body.addWidget(label)


class StatCard(QFrame):
    """Картка з одним показником: назва, велике значення, підпис."""

    def __init__(self, title):
        super().__init__()
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(0)
        self._title = QLabel(title)
        self._title.setObjectName("cardTitle")
        self._value = QLabel("—")
        self._value.setObjectName("cardValue")
        self._sub = QLabel(" ")
        self._sub.setObjectName("cardSub")
        for w in (self._title, self._value, self._sub):
            lay.addWidget(w)

    def set(self, value, sub=" "):
        self._value.setText(value)
        self._sub.setText(sub or " ")


class ImageSlot(QFrame):
    """Мініатюра зображення з назвою файлу та кнопками "Вибрати" / "Прибрати"."""
    pickRequested = Signal()
    clearRequested = Signal()

    def __init__(self, title, hint):
        super().__init__()
        self.setObjectName("slot")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)

        self._thumb = QLabel("—")
        self._thumb.setObjectName("thumb")
        self._thumb.setFixedSize(58, 58)
        self._thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self._thumb)

        col = QVBoxLayout()
        col.setSpacing(2)
        t = QLabel(title)
        t.setObjectName("sectionTitle")
        self._name = QLabel(hint)
        self._name.setObjectName("hint")
        buttons = QHBoxLayout()
        self.btn_pick = QPushButton("Вибрати…")
        self.btn_pick.setObjectName("small")
        self.btn_clear = QPushButton("Прибрати")
        self.btn_clear.setObjectName("small")
        self.btn_clear.setEnabled(False)
        buttons.addWidget(self.btn_pick)
        buttons.addWidget(self.btn_clear)
        buttons.addStretch(1)
        col.addWidget(t)
        col.addWidget(self._name)
        col.addLayout(buttons)
        lay.addLayout(col, 1)

        self._hint = hint
        self.btn_pick.clicked.connect(self.pickRequested)
        self.btn_clear.clicked.connect(self.clearRequested)

    def set_image(self, img, name):
        pix = bgr_to_pixmap(img).scaled(
            self._thumb.size(), Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation)
        self._thumb.setPixmap(pix)
        h, w = img.shape[:2]
        elided = self._name.fontMetrics().elidedText(name, Qt.TextElideMode.ElideMiddle, 140)
        self._name.setText(f"{elided}\n{w}×{h}")
        self._name.setToolTip(name)
        self.btn_clear.setEnabled(True)

    def clear(self):
        self._thumb.clear()
        self._thumb.setText("—")
        self._name.setText(self._hint)
        self._name.setToolTip("")
        self.btn_clear.setEnabled(False)


class SliderRow(QWidget):
    """Повзунок з назвою зліва та поточним значенням справа."""
    valueChanged = Signal(float)

    def __init__(self, title, minimum, maximum, value, scale=1.0, fmt="{:g}", tooltip=""):
        super().__init__()
        self._scale, self._fmt = scale, fmt
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        top = QHBoxLayout()
        name = QLabel(title)
        self._value = QLabel()
        self._value.setObjectName("muted")
        top.addWidget(name)
        top.addStretch(1)
        top.addWidget(self._value)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(minimum, maximum)
        self.slider.setValue(value)
        lay.addLayout(top)
        lay.addWidget(self.slider)
        if tooltip:
            self.setToolTip(tooltip)
        self.slider.valueChanged.connect(self._on_change)
        self._on_change(value)

    def value(self):
        return self.slider.value() * self._scale

    def _on_change(self, _):
        self._value.setText(self._fmt.format(self.value()))
        self.valueChanged.emit(self.value())


class BarChart(QWidget):
    """Горизонтальна стовпчикова діаграма; найкраще значення виділено кольором."""

    def __init__(self, title, fmt="{:g}", better="max"):
        super().__init__()
        self._title, self._fmt, self._better = title, fmt, better
        self._labels, self._values = [], []
        self._c = None
        self.setMinimumHeight(190)

    def set_colors(self, theme):
        self._c = theme
        self.update()

    def set_data(self, labels, values):
        self._labels, self._values = list(labels), list(values)
        self.update()

    def paintEvent(self, event):
        if self._c is None:
            return
        c = self._c
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QColor(c["border"]))
        p.setBrush(QColor(c["panel"]))
        p.drawRoundedRect(r, 8, 8)

        inner = r.adjusted(14, 10, -14, -12)
        title_font = QFont(self.font())
        title_font.setBold(True)
        p.setFont(title_font)
        p.setPen(QColor(c["text"]))
        p.drawText(QRectF(inner.left(), inner.top(), inner.width(), 22),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._title)
        p.setFont(self.font())

        valid = [v for v in self._values if v is not None]
        if not valid:
            p.setPen(QColor(c["muted"]))
            p.drawText(inner, Qt.AlignmentFlag.AlignCenter, "Немає даних")
            return

        best = max(valid) if self._better == "max" else min(valid)
        top = inner.top() + 30
        n = len(self._values)
        row_h = min(30.0, (inner.bottom() - top) / n)
        label_w, value_w = 56.0, 70.0
        bar_w_max = max(10.0, inner.width() - label_w - value_w)
        top_value = max(valid) or 1

        for i, (label, v) in enumerate(zip(self._labels, self._values)):
            y = top + i * row_h
            p.setPen(QColor(c["muted"]))
            p.drawText(QRectF(inner.left(), y, label_w, row_h),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, label)
            bar_h = row_h * 0.62
            bar = QRectF(inner.left() + label_w, y + (row_h - bar_h) / 2,
                         max(2.0, bar_w_max * (v or 0) / top_value), bar_h)
            color = QColor(c["accent"])
            if v != best:
                color.setAlphaF(0.45)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(color)
            p.drawRoundedRect(bar, 3, 3)
            p.setPen(QColor(c["text"]))
            text = "—" if v is None else self._fmt.format(v)
            p.drawText(QRectF(bar.right() + 6, y, value_w, row_h),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)
