"""Edit new text and code content directly on the label canvas."""
from dataclasses import replace

from PIL import Image, ImageDraw
from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QGraphicsProxyWidget, QLineEdit, QPlainTextEdit

from .render import font, render_element


class ElementEditor(QGraphicsProxyWidget):
    def __init__(self, item):
        super().__init__(item)
        self.item = item
        self.window = item.window
        self.original = replace(item.element)
        self.closing = False
        self.valid = True
        self.error = ''
        self.is_text = item.element.kind == 'text'
        self.input = QPlainTextEdit() if self.is_text else QLineEdit()
        self.input.setPlaceholderText('Type text…' if self.is_text else 'Enter QR code content…' if item.element.kind == 'qr' else 'Enter barcode content…')
        if self.is_text:
            self.input.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
            self.input.setFont(QFont('Arial'))
            text_font = self.input.font()
            text_font.setPixelSize(item.element.font_size)
            self.input.setFont(text_font)
            self.input.document().setDocumentMargin(0)
        else:
            text_font = self.input.font()
            text_font.setPixelSize(22)
            self.input.setFont(text_font)
        self.setWidget(self.input)
        self.setZValue(2)
        self.input.setStyleSheet('background: white; color: black; border: 2px solid #1677e8; padding: 3px;')
        self.update_geometry()
        self.input.textChanged.connect(self.update_value)
        self.input.installEventFilter(self)
        self.setToolTip('Ctrl+Return to finish; Escape to cancel' if self.is_text else 'Return to finish; Escape to cancel')
        self.item.editor = self
        self.item.update_handles()

    def update_geometry(self):
        element = self.item.element
        self.setPos(0, 0 if self.is_text else element.height + 8)
        # Keep code entry within the label even if the symbol touches its bottom.
        if not self.is_text and self.item.y() + self.y() + 42 > self.window.label.size[1]:
            self.setPos(0, max(0, element.height - 42))
        page_width = self.window.label.size[0]
        width = max(60, min(max(320, element.width), page_width - element.x)) if not self.is_text else element.width
        self.resize(width, max(80, element.height) if self.is_text else 42)

    def text(self):
        return self.input.toPlainText() if self.is_text else self.input.text()

    def update_value(self):
        if self.closing:
            return
        value = self.text()
        candidate = replace(self.item.element, value=value)
        self.valid = True
        self.error = ''
        if value:
            try:
                if self.is_text:
                    box = ImageDraw.Draw(Image.new('L', (1, 1))).multiline_textbbox(
                        (0, 0), value, font=font(candidate.font_size), spacing=4)
                    candidate.width = min(2400, self.window.label.size[0] - candidate.x,
                                          max(self.original.width, box[2] + 8))
                    candidate.height = min(2400, self.window.label.size[1] - candidate.y,
                                           max(self.original.height, box[3] + 8))
                render_element(candidate)
                self.item.apply_resize(candidate)
                self.update_geometry()
            except Exception as exc:
                self.valid = False
                self.error = str(exc)
        self.input.setStyleSheet('background: white; color: black; border: 2px solid ' + ('#1677e8' if self.valid else '#c83232') + '; padding: 3px;')
        if not self.valid:
            self.window.statusBar().showMessage(self.error, 5000)

    def finish(self):
        if self.closing:
            return True
        if not self.text().strip():
            self.cancel()
            return True
        if not self.valid:
            self.window.statusBar().showMessage(self.error, 5000)
            self.input.setFocus()
            return False
        self.close_editor()
        return True

    def close_editor(self):
        self.closing = True
        self.window.inline_editor = None
        self.item.editor = None
        self.hide()
        self.item.update_handles()
        self.deleteLater()

    def cancel(self):
        if self.closing:
            return
        self.close_editor()
        self.window.label.elements.remove(self.item.element)
        self.window.mark_dirty()
        self.window.refresh()

    def eventFilter(self, watched, event):
        if not self.closing and event.type() == QEvent.Type.ShortcutOverride:
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Escape,
                              Qt.Key.Key_Backspace, Qt.Key.Key_Delete):
                event.accept()
                return True
        if not self.closing and event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_Escape:
                self.cancel()
                return True
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                if not self.is_text or event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier):
                    self.finish()
                    return True
        if not self.closing and event.type() == QEvent.Type.FocusOut:
            QTimer.singleShot(0, self, self.finish)
        return super().eventFilter(watched, event)
