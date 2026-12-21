"""Interactive label objects and corner resize handles, independent of printing."""
from dataclasses import replace

from PIL.ImageQt import ImageQt
from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QPen, QPixmap
from PySide6.QtWidgets import QGraphicsItem, QGraphicsPixmapItem, QGraphicsRectItem

from .render import render_element

CORNERS = {'top-left': (-1, -1), 'top-right': (1, -1),
           'bottom-left': (-1, 1), 'bottom-right': (1, 1)}
MIN_SIZE = 8
HANDLE_SIZE = 10


def resized_element(original, corner, point, page_size):
    """Keep the opposite corner fixed and constrain size to label/editor limits."""
    sx, sy = CORNERS[corner]
    page_width, page_height = page_size
    anchor_x = original.x + (original.width if sx < 0 else 0)
    anchor_y = original.y + (original.height if sy < 0 else 0)
    anchor_x = max(0, min(page_width, anchor_x))
    anchor_y = max(0, min(page_height, anchor_y))
    max_width = min(2400, anchor_x if sx < 0 else page_width - anchor_x)
    max_height = min(2400, anchor_y if sy < 0 else page_height - anchor_y)
    if max_width < 1 or max_height < 1:
        return replace(original)
    width = sx * (point.x() - anchor_x)
    height = sy * (point.y() - anchor_y)
    font_size = original.font_size
    if original.kind in ('image', 'qr', 'text'):
        # Project onto the original diagonal so either axis can drive scaling.
        scale = (width * original.width + height * original.height) / (original.width ** 2 + original.height ** 2)
        minimum = max(min(MIN_SIZE, max_width) / original.width,
                      min(MIN_SIZE, max_height) / original.height)
        maximum = min(max_width / original.width, max_height / original.height)
        if original.kind == 'text':
            maximum = min(maximum, 600 / original.font_size)
        scale = min(maximum, max(minimum, scale))
        width = max(1, min(max_width, round(original.width * scale)))
        height = max(1, min(max_height, round(original.height * scale)))
        if original.kind == 'text':
            font_size = max(1, min(600, round(original.font_size * scale)))
    else:
        width = round(max(min(MIN_SIZE, max_width), min(max_width, width)))
        height = round(max(min(MIN_SIZE, max_height), min(max_height, height)))
    return replace(original, width=width, height=height, font_size=font_size,
                   x=anchor_x - width if sx < 0 else anchor_x,
                   y=anchor_y - height if sy < 0 else anchor_y)


class ResizeHandle(QGraphicsRectItem):
    def __init__(self, owner, corner):
        half = HANDLE_SIZE / 2
        super().__init__(-half, -half, HANDLE_SIZE, HANDLE_SIZE, owner)
        self.owner = owner
        self.corner = corner
        self.original = None
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
        self.setBrush(QBrush(QColor('white')))
        pen = QPen(QColor('#1677e8'), 1.5)
        pen.setCosmetic(True)
        self.setPen(pen)
        sx, sy = CORNERS[corner]
        self.setCursor(Qt.CursorShape.SizeFDiagCursor if sx == sy else Qt.CursorShape.SizeBDiagCursor)
        self.setToolTip('Drag to resize')
        self.setZValue(1)
        self.hide()

    def mousePressEvent(self, event):
        self.original = replace(self.owner.element)
        self.press_point = QPointF(event.scenePos())
        event.accept()

    def resize_to(self, scene_point):
        if self.original is None:
            return
        sx, sy = CORNERS[self.corner]
        start = QPointF(self.original.x + (self.original.width if sx > 0 else 0),
                        self.original.y + (self.original.height if sy > 0 else 0))
        point = start + scene_point - self.press_point
        candidate = resized_element(self.original, self.corner, point, self.owner.window.label.size)
        self.owner.apply_resize(candidate)

    def mouseMoveEvent(self, event):
        self.resize_to(event.scenePos())
        event.accept()

    def mouseReleaseEvent(self, event):
        self.resize_to(event.scenePos())
        self.original = None
        event.accept()

    def mouseDoubleClickEvent(self, event):
        event.accept()


class LabelItem(QGraphicsPixmapItem):
    def __init__(self, element, window):
        super().__init__(QPixmap.fromImage(ImageQt(render_element(element))))
        self.element = element
        self.window = window
        self.editor = None
        self.handles = {corner: ResizeHandle(self, corner) for corner in CORNERS}
        self.setShapeMode(QGraphicsPixmapItem.ShapeMode.BoundingRectShape)
        self.setPos(element.x, element.y)
        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable |
            QGraphicsItem.GraphicsItemFlag.ItemIsSelectable |
            QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )
        self.update_handles()

    def update_handles(self):
        for corner, handle in self.handles.items():
            sx, sy = CORNERS[corner]
            handle.setPos(self.element.width if sx > 0 else 0,
                          self.element.height if sy > 0 else 0)
            handle.setVisible(self.isSelected() and self.editor is None)

    def apply_resize(self, candidate):
        if candidate == self.element:
            return
        try:
            pixmap = QPixmap.fromImage(ImageQt(render_element(candidate)))
        except ValueError as exc:
            # Keep the last valid barcode/QR size during an overly small drag.
            self.window.statusBar().showMessage(str(exc), 3000)
            return
        for name in ('x', 'y', 'width', 'height', 'font_size', 'value'):
            setattr(self.element, name, getattr(candidate, name))
        self.setPixmap(pixmap)
        self.setPos(candidate.x, candidate.y)
        self.update_handles()
        self.window.mark_dirty()
        self.window.statusBar().showMessage(f'{candidate.width} × {candidate.height} dots', 3000)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange:
            w, h = self.window.label.size
            value.setX(round(max(0, min(w - 1, value.x()))))
            value.setY(round(max(0, min(h - 1, value.y()))))
        elif change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            x, y = round(value.x()), round(value.y())
            if (x, y) != (self.element.x, self.element.y):
                self.element.x, self.element.y = x, y
                self.window.mark_dirty()
        elif change == QGraphicsItem.GraphicsItemChange.ItemSelectedHasChanged:
            self.update_handles()
        return super().itemChange(change, value)

    def paint(self, painter, option, widget=None):
        super().paint(painter, option, widget)
        if self.isSelected():
            painter.save()
            pen = QPen(QColor('#1677e8'), 1)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(self.boundingRect())
            painter.restore()

    def mouseDoubleClickEvent(self, event):
        element = self.element
        QTimer.singleShot(0, lambda: self.window.edit(element))
        event.accept()
