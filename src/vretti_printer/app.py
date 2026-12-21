"""PySide6 label editor. All printer access is explicit and USB-only."""
import sys
from dataclasses import replace
from pathlib import Path

from PIL.ImageQt import ImageQt
from PySide6.QtCore import QSize, Qt, QTimer, QThread, Signal
from PySide6.QtGui import QAction, QColor, QKeySequence, QPixmap, QPen, QBrush
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
    QFormLayout, QGraphicsItem, QGraphicsScene,
    QInputDialog, QLabel, QMainWindow, QMessageBox, QPushButton,
    QMenu, QSpinBox, QStyle, QTextEdit, QToolBar, QToolButton, QVBoxLayout, QWidget,
)

from .model import Element, Label, MAX_WIDTH_MM, MAX_HEIGHT_MM
from .render import image_value, render_element, render_label
from .image_drop import ImageDropView, ImageImporter
from .editor_items import LabelItem
from .inline_edit import ElementEditor
from .toolbar_icons import toolbar_icon
from .tspl import bitmap_job
from . import usb_transport


class ElementDialog(QDialog):
    def __init__(self, element, parent):
        super().__init__(parent)
        self.element = element
        self.setWindowTitle(f"{element.kind.capitalize()} properties")
        self.form = QFormLayout(self)
        self.fields = {}
        for name, title, low, high in (
            ("x", "X (dots)", 0, 2400),
            ("y", "Y (dots)", 0, 2400),
            ("width", "Width (dots)", 1, 2400),
            ("height", "Height (dots)", 1, 2400),
        ):
            field = QSpinBox()
            field.setRange(low, high)
            field.setValue(getattr(element, name))
            self.fields[name] = field
            self.form.addRow(title, field)
        if element.kind == "text":
            field = QSpinBox()
            field.setRange(1, 600)
            field.setValue(element.font_size)
            self.fields["font_size"] = field
            self.form.addRow("Font size (dots)", field)
        self.content = QTextEdit()
        self.content.setPlainText(element.value if element.kind != "image" else "")
        if element.kind != "image":
            self.form.addRow("Content", self.content)
        else:
            change = QPushButton("Replace image…")
            change.clicked.connect(self.replace_image)
            self.form.addRow(change)
        self.image_data = element.value
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.form.addRow(buttons)

    def replace_image(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose an image", "", "Images (*.png *.jpg *.jpeg *.webp *.bmp *.tiff)")
        if path:
            try:
                self.image_data = image_value(path)
            except Exception as exc:
                QMessageBox.warning(self, "Image error", str(exc))

    def result_element(self):
        return replace(
            self.element,
            **{name: field.value() for name, field in self.fields.items()},
            value=self.image_data if self.element.kind == "image" else self.content.toPlainText(),
        )

    def accept(self):
        try:
            render_element(self.result_element())
        except Exception as exc:
            QMessageBox.warning(self, "Invalid element", str(exc))
            return
        super().accept()


class PrintThread(QThread):
    succeeded = Signal()
    failed = Signal(str)

    def __init__(self, job, parent):
        super().__init__(parent)
        self.job = job

    def run(self):
        try:
            usb_transport.send(self.job)
        except Exception as exc:
            self.failed.emit(str(exc))
        else:
            self.succeeded.emit()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.label = Label()
        self.path = None
        self.dirty = False
        self.worker = None
        self.inline_editor = None
        self.resize(1000, 850)
        self.scene = QGraphicsScene(self)
        self.scene.setBackgroundBrush(QColor("white"))
        self.view = ImageDropView(self.scene, self)
        self.image_importer = ImageImporter(self)
        self.view.imageDropped.connect(self.drop_image)
        self.image_importer.ready.connect(self.image_imported)
        self.image_importer.failed.connect(self.image_import_failed)
        self.image_importer.downloading.connect(
            lambda: self.statusBar().showMessage("Downloading image…")
        )
        self.view.setBackgroundBrush(QColor("#e4e6ea"))
        self.view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setCentralWidget(self.view)
        self.status = QLabel("Checking USB printer…")
        self.statusBar().addPermanentWidget(self.status)
        self.build_actions()
        self.refresh()
        self.update_title()
        QTimer.singleShot(0, self.check_printer)

    def action(self, text, slot, shortcut=None):
        action = QAction(text, self)
        action.triggered.connect(slot)
        if shortcut:
            action.setShortcut(shortcut)
        return action

    def finish_inline_edit(self):
        return self.inline_editor is None or self.inline_editor.finish()

    def build_actions(self):
        file_menu = self.menuBar().addMenu("File")
        edit_menu = self.menuBar().addMenu("Edit")
        printer_menu = self.menuBar().addMenu("Printer")
        bar = QToolBar("Label tools")
        bar.setMovable(False)
        bar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        bar.setIconSize(QSize(28, 28))
        self.toolbar = bar
        self.addToolBar(bar)

        for title, slot, key in (
            ("New", self.new, QKeySequence.StandardKey.New),
            ("Open…", self.open, QKeySequence.StandardKey.Open),
            ("Save", self.save, QKeySequence.StandardKey.Save),
            ("Save As…", self.save_as, QKeySequence.StandardKey.SaveAs),
            ("Export PNG…", self.export_png, None),
        ):
            a = self.action(title, slot, key)
            icons = {"New": QStyle.StandardPixmap.SP_FileIcon,
                     "Open…": QStyle.StandardPixmap.SP_DirOpenIcon,
                     "Save": QStyle.StandardPixmap.SP_DialogSaveButton}
            if title in icons:
                a.setIcon(self.style().standardIcon(icons[title]))
            file_menu.addAction(a)
            if title in ("New", "Open…", "Save"):
                bar.addAction(a)
        bar.addSeparator()
        for title, kind in (("Text", "text"), ("Image", "image"), ("QR Code", "qr"), ("Barcode", "barcode")):
            a = self.action(title, lambda checked=False, k=kind: self.add(k))
            a.setIcon(toolbar_icon(kind))
            a.setToolTip(f"Add {title.lower()}")
            edit_menu.addAction(a)
            bar.addAction(a)
        carrier = self.action("Carrier heading", lambda: None)
        carrier.setIcon(toolbar_icon("carrier"))
        carrier.setToolTip("Add carrier heading")
        carrier_menu = QMenu(self)
        for name in ("Postnord", "DHL", "Bring", "DSV", "Instabox"):
            carrier_menu.addAction(self.action(name, lambda checked=False, n=name: self.add_heading(n)))
        carrier.setMenu(carrier_menu)
        bar.addAction(carrier)
        bar.widgetForAction(carrier).setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        for title, slot, key in (
            ("Edit selected…", self.edit_selected, "Return"),
            ("Delete selected", self.delete_selected, "Backspace"),
            ("Label size…", self.label_size, None),
            ("Fit label", self.fit, None),
        ):
            a = self.action(title, slot, key)
            if title == "Label size…":
                a.setIcon(toolbar_icon("size"))
            elif title == "Fit label":
                a.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_TitleBarMaxButton))
            edit_menu.addAction(a)
            if title in ("Label size…", "Fit label"):
                bar.addAction(a)
        bar.addSeparator()
        printer_menu.addAction(self.action("Check USB connection", self.check_printer))
        preview = self.action("Preview", self.preview)
        preview.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogContentsView))
        printer_menu.addAction(preview)
        bar.addAction(preview)
        self.print_action = self.action("Print", lambda: self.print_label(copies=1), QKeySequence.StandardKey.Print)
        self.print_action.setIcon(toolbar_icon("print"))
        self.print_action.setToolTip("Print one copy")
        printer_menu.addAction(self.print_action)
        bar.addAction(self.print_action)
        self.print_copies_action = self.action("Print copies…", lambda: self.print_label())
        printer_menu.addAction(self.print_copies_action)

    def update_title(self):
        name = self.path.name if self.path else "Untitled"
        self.setWindowTitle(f"{name}{' *' if self.dirty else ''} — Vretti Printer")

    def mark_dirty(self):
        self.dirty = True
        self.update_title()

    def refresh(self, selected_id=None, fit=True):
        self.scene.clear()
        w, h = self.label.size
        self.scene.setSceneRect(0, 0, w, h)
        page = self.scene.addRect(0, 0, w, h, QPen(Qt.PenStyle.NoPen), QBrush(QColor("white")))
        page.setFlag(QGraphicsItem.GraphicsItemFlag.ItemClipsChildrenToShape)
        for e in self.label.elements:
            item = LabelItem(e, self)
            item.setParentItem(page)
            if e.id == selected_id:
                item.setSelected(True)
        if fit:
            QTimer.singleShot(0, self.fit)

    def fit(self):
        self.view.fitInView(self.scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "scene"):
            self.fit()

    def add(self, kind):
        if not self.finish_inline_edit():
            return
        if kind != "image":
            values = {"text": "", "qr": "QR code", "barcode": "12345678"}
            element = Element(kind, value=values[kind],
                              width=240 if kind == "qr" else 400,
                              height=240 if kind == "qr" else 120 if kind == "barcode" else 80)
            self.label.elements.append(element)
            self.mark_dirty()
            self.refresh(element.id, fit=False)
            item = self.scene.selectedItems()[0]
            self.inline_editor = ElementEditor(item)
            self.inline_editor.setFocus()
            self.inline_editor.input.setFocus()
            return
        if kind == "image":
            path, _ = QFileDialog.getOpenFileName(self, "Choose an image", "", "Images (*.png *.jpg *.jpeg *.webp *.bmp *.tiff)")
            if not path:
                return
            try:
                element = Element(kind, width=320, height=240, value=image_value(path))
            except Exception as exc:
                QMessageBox.warning(self, "Image error", str(exc))
                return
        dialog = ElementDialog(element, self)
        if dialog.exec():
            result = dialog.result_element()
            self.label.elements.append(result)
            self.mark_dirty()
            self.refresh(result.id, fit=False)

    def add_heading(self, name):
        if not self.finish_inline_edit():
            return
        element = Element("text", value=name, font_size=64,
                          width=max(1, self.label.size[0] - 80), height=96)
        self.label.elements.append(element)
        self.mark_dirty()
        self.refresh(element.id, fit=False)

    def drop_image(self, mime, point):
        if not self.finish_inline_edit():
            return
        # A download may finish after the user opens a different document.
        self.image_importer.load(mime, (self.label, point))

    def image_imported(self, image, context):
        label, point = context
        if label is not self.label:
            self.statusBar().showMessage("Image import discarded because the document changed", 5000)
            return
        if not self.finish_inline_edit():
            return
        value, (width, height) = image
        page_width, page_height = label.size
        scale = min(1, page_width / width, page_height / height)
        width, height = max(1, int(width * scale)), max(1, int(height * scale))
        element = Element(
            "image", value=value, width=width, height=height,
            x=round(max(0, min(page_width - width, point.x()))),
            y=round(max(0, min(page_height - height, point.y()))),
        )
        label.elements.append(element)
        self.mark_dirty()
        self.refresh(element.id, fit=False)
        self.statusBar().showMessage("Image added — drag to position or drag a corner to resize", 5000)

    def image_import_failed(self, message):
        self.statusBar().showMessage("Image import failed", 5000)
        QMessageBox.warning(self, "Cannot import image", message)

    def edit(self, element):
        if not self.finish_inline_edit() or element not in self.label.elements:
            return
        dialog = ElementDialog(element, self)
        if dialog.exec():
            result = dialog.result_element()
            idx = self.label.elements.index(element)
            self.label.elements[idx] = result
            self.mark_dirty()
            self.refresh(result.id, fit=False)

    def edit_selected(self):
        items = self.scene.selectedItems()
        if items:
            self.edit(items[0].element)

    def delete_selected(self):
        if not self.finish_inline_edit():
            return
        ids = {item.element.id for item in self.scene.selectedItems()}
        if ids:
            self.label.elements = [e for e in self.label.elements if e.id not in ids]
            self.mark_dirty()
            self.refresh(fit=False)

    def label_size(self):
        if not self.finish_inline_edit():
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Label size")
        form = QFormLayout(dialog)
        fields = {}
        for name, title, low, high in (
            ("width_mm", "Width (mm)", 10, MAX_WIDTH_MM),
            ("height_mm", "Height (mm)", 10, MAX_HEIGHT_MM),
            ("gap_mm", "Gap (mm)", 0, 20),
        ):
            field = QDoubleSpinBox()
            field.setRange(low, high)
            field.setDecimals(2)
            field.setValue(getattr(self.label, name))
            form.addRow(title, field)
            fields[name] = field
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec():
            for name, field in fields.items():
                setattr(self.label, name, field.value())
            self.mark_dirty()
            self.refresh()

    def may_discard(self):
        if not self.finish_inline_edit():
            return False
        if not self.dirty:
            return True
        result = QMessageBox.question(
            self, "Unsaved changes", "Save your changes?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
        )
        if result == QMessageBox.StandardButton.Save:
            return self.save()
        return result == QMessageBox.StandardButton.Discard

    def new(self):
        if self.may_discard():
            self.label, self.path, self.dirty = Label(), None, False
            self.refresh()
            self.update_title()

    def open(self):
        if not self.may_discard():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Open label", "", "Label documents (*.json)")
        if path:
            try:
                label = Label.load(path)
                render_label(label)
                self.label, self.path, self.dirty = label, Path(path), False
                self.refresh()
                self.update_title()
            except Exception as exc:
                QMessageBox.warning(self, "Cannot open label", str(exc))

    def save(self):
        if not self.finish_inline_edit():
            return False
        if self.path is None:
            return self.save_as()
        try:
            self.label.save(self.path)
            self.dirty = False
            self.update_title()
            return True
        except Exception as exc:
            QMessageBox.warning(self, "Cannot save label", str(exc))
            return False

    def save_as(self):
        if not self.finish_inline_edit():
            return False
        path, _ = QFileDialog.getSaveFileName(self, "Save label", str(self.path or "label.json"), "Label documents (*.json)")
        if not path:
            return False
        old_path = self.path
        self.path = Path(path)
        if not self.path.suffix:
            self.path = self.path.with_suffix(".json")
        if self.save():
            return True
        self.path = old_path
        return False

    def export_png(self):
        if not self.finish_inline_edit():
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export print raster", "label.png", "PNG image (*.png)")
        if path:
            try:
                render_label(self.label).save(path if path.lower().endswith(".png") else path + ".png")
            except Exception as exc:
                QMessageBox.warning(self, "Export failed", str(exc))

    def preview(self):
        if not self.finish_inline_edit():
            return
        try:
            image = render_label(self.label).convert("RGB")
            pix = QPixmap.fromImage(ImageQt(image))
        except Exception as exc:
            QMessageBox.warning(self, "Preview failed", str(exc))
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Print preview")
        layout = QVBoxLayout(dialog)
        label = QLabel()
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setPixmap(pix.scaled(560, 660, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation))
        layout.addWidget(label)
        layout.addWidget(QLabel(f"{self.label.width_mm:g} × {self.label.height_mm:g} mm · {image.width} × {image.height} dots"))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        dialog.exec()

    def check_printer(self):
        try:
            found = usb_transport.detect()
            self.status.setText("Vretti 420B detected via USB" if found else "Printer not connected")
        except Exception as exc:
            self.status.setText("USB unavailable")
            self.status.setToolTip(str(exc))

    def print_label(self, *, copies=None):
        if self.worker is not None:
            return
        if not self.finish_inline_edit():
            return
        if not self.label.elements:
            QMessageBox.warning(self, "Empty label", "Add at least one element before printing.")
            return
        if copies is None:
            copies, ok = QInputDialog.getInt(self, "Print label", "Copies:", 1, 1, 99)
            if not ok:
                return
        try:
            job = bitmap_job(self.label, render_label(self.label), copies)
        except Exception as exc:
            QMessageBox.warning(self, "Invalid label", str(exc))
            return
        self.print_action.setEnabled(False)
        self.print_copies_action.setEnabled(False)
        self.status.setText("Sending print job…")
        self.worker = PrintThread(job, self)
        self.worker.succeeded.connect(lambda: self.status.setText("Print job sent to USB printer"))
        self.worker.failed.connect(self.print_failed)
        self.worker.finished.connect(self.print_finished)
        self.worker.start()

    def print_failed(self, message):
        self.status.setText("Print job failed")
        QMessageBox.warning(self, "Printing failed", message)

    def print_finished(self):
        self.worker.deleteLater()
        self.worker = None
        self.print_action.setEnabled(True)
        self.print_copies_action.setEnabled(True)

    def closeEvent(self, event):
        if self.worker is not None:
            QMessageBox.information(self, "Print in progress", "Wait for the USB transfer to finish.")
            event.ignore()
        elif self.may_discard():
            event.accept()
        else:
            event.ignore()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Vretti Printer")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
