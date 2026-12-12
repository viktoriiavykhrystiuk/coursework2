"""
Перегляд зображення з масштабуванням і переміщенням.
  * коліщатко миші -- збільшити / зменшити (відносно курсора)
  * перетягування лівою кнопкою -- рух по зображенню
  * подвійний клік -- вписати у вікно
Два перегляди можна "зв'язати" (link) -- тоді вони рухаються і масштабуються разом.
"""
import cv2
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPainter, QPixmap
from PySide6.QtWidgets import (QFrame, QGraphicsPixmapItem, QGraphicsScene,
                               QGraphicsView, QLabel)

MIN_ZOOM, MAX_ZOOM = 0.02, 40.0


def bgr_to_pixmap(img_bgr):
    """Перетворює зображення OpenCV (BGR) у QPixmap."""
    rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
    h, w = rgb.shape[:2]
    qimg = QImage(rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()
    return QPixmap.fromImage(qimg)


class ImageView(QGraphicsView):
    zoomChanged = Signal(float)

    def __init__(self, placeholder="", parent=None):
        super().__init__(parent)
        self.setObjectName("imageView")
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._item = QGraphicsPixmapItem()
        self._item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self._scene.addItem(self._item)

        self._has_image = False
        self._fit_mode = True      # True -- зображення завжди вписане у вікно
        self._linked = []          # пов'язані перегляди
        self._syncing = False

        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setAcceptDrops(False)   # файли, перетягнуті на картинку, обробляє вікно

        self._placeholder = QLabel(placeholder, self.viewport())
        self._placeholder.setObjectName("placeholder")
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder.setWordWrap(True)

        self.horizontalScrollBar().valueChanged.connect(self._changed)
        self.verticalScrollBar().valueChanged.connect(self._changed)

    # ---------- публічні методи ----------

    def set_image(self, img_bgr):
        """Показує зображення OpenCV (BGR); None -- очистити."""
        if img_bgr is None:
            self._item.setPixmap(QPixmap())
            self._has_image = False
            self._placeholder.show()
            return
        first = not self._has_image
        self._item.setPixmap(bgr_to_pixmap(img_bgr))
        self._scene.setSceneRect(self._item.boundingRect())
        self._has_image = True
        self._placeholder.hide()
        if self._fit_mode or first:
            self.fit()

    def has_image(self):
        return self._has_image

    def fit(self):
        """Вписати зображення у вікно."""
        if not self._has_image:
            return
        self._fit_mode = True
        self.fitInView(self._item, Qt.AspectRatioMode.KeepAspectRatio)
        self._changed()

    def actual_size(self):
        """Масштаб 1:1 (один піксель зображення = один піксель екрана)."""
        if not self._has_image:
            return
        self._fit_mode = False
        self.resetTransform()
        self._changed()

    def zoom_by(self, factor):
        if not self._has_image:
            return
        current = self.transform().m11()
        factor = max(MIN_ZOOM / current, min(factor, MAX_ZOOM / current))
        self._fit_mode = False
        self.scale(factor, factor)
        self._changed()

    def zoom_level(self):
        return self.transform().m11()

    def link(self, other):
        """Двостороння синхронізація масштабу й положення з іншим переглядом."""
        self._linked.append(other)
        other._linked.append(self)

    # ---------- події ----------

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta == 0:
            return super().wheelEvent(event)
        self.zoom_by(1.0015 ** delta)    # один "клац" коліщатка ~ x1.2

    def mouseDoubleClickEvent(self, event):
        self.fit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._placeholder.setGeometry(self.viewport().rect())
        if self._fit_mode:
            self.fit()

    # ---------- синхронізація ----------

    def _changed(self, *_):
        if self._syncing:
            return
        self.zoomChanged.emit(self.zoom_level())
        for view in self._linked:
            view._follow(self)

    def _follow(self, source):
        if not self._has_image:
            return
        self._syncing = True
        try:
            if source._fit_mode:
                self._fit_mode = True
                self.fitInView(self._item, Qt.AspectRatioMode.KeepAspectRatio)
            else:
                self._fit_mode = False
                self.setTransform(source.transform())
                self.horizontalScrollBar().setValue(source.horizontalScrollBar().value())
                self.verticalScrollBar().setValue(source.verticalScrollBar().value())
        finally:
            self._syncing = False
