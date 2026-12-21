"""Small vector icons drawn using the current application text color."""
from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QBrush, QFont, QIcon, QPainter, QPalette, QPen, QPixmap, QPolygon
from PySide6.QtWidgets import QApplication


def toolbar_icon(kind):
    pixmap = QPixmap(64, 64)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    color = QApplication.palette().color(QPalette.ColorRole.ButtonText)
    painter.setPen(QPen(color, 2))
    if kind == 'text':
        painter.setFont(QFont('Arial', 21, QFont.Weight.Bold))
        painter.drawText(QRectF(1, 0, 30, 32), Qt.AlignmentFlag.AlignCenter, 'T')
    elif kind == 'qr':
        for x, y in ((4, 4), (20, 4), (4, 20)):
            painter.drawRect(x, y, 8, 8)
            painter.fillRect(x + 3, y + 3, 2, 2, color)
        for x, y in ((17, 17), (23, 18), (18, 24), (26, 26)):
            painter.fillRect(x, y, 4, 4, color)
    elif kind == 'barcode':
        for x, width in ((3, 2), (7, 1), (10, 3), (15, 2), (19, 1), (22, 3), (27, 2)):
            painter.fillRect(x, 5, width, 22, color)
    elif kind == 'print':
        painter.drawRect(8, 3, 16, 8)
        painter.drawRoundedRect(QRectF(3, 11, 26, 14), 3, 3)
        painter.setBrush(QApplication.palette().brush(QPalette.ColorRole.Window))
        painter.drawRect(8, 19, 16, 10)
        painter.drawLine(12, 23, 20, 23)
    elif kind == 'carrier':
        painter.drawRect(3, 8, 16, 14)
        painter.drawPolyline(QPolygon([QPoint(x, y) for x, y in ((19, 13), (25, 13), (29, 18), (29, 23), (19, 23))]))
        painter.setBrush(QBrush(color))
        painter.drawEllipse(6, 21, 5, 5)
        painter.drawEllipse(22, 21, 5, 5)
    elif kind == 'image':
        painter.drawRoundedRect(QRectF(3, 4, 26, 24), 2, 2)
        painter.drawEllipse(20, 8, 4, 4)
        painter.drawPolyline(QPolygon([QPoint(x, y) for x, y in ((4, 24), (12, 15), (18, 21), (22, 17), (28, 24))]))
    elif kind == 'size':
        painter.drawRect(4, 4, 24, 24)
        painter.drawLine(8, 23, 23, 8)
        painter.drawLine(8, 17, 8, 23)
        painter.drawLine(8, 23, 14, 23)
        painter.drawLine(17, 8, 23, 8)
        painter.drawLine(23, 8, 23, 14)
    painter.end()
    return QIcon(pixmap)
