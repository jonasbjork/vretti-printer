"""Offline image drop and download tests; never contact a printer or website."""
import base64
from io import BytesIO
import os
from unittest.mock import patch

from unittest import SkipTest

try:
    import pytest
    import PySide6
    import PIL
except ModuleNotFoundError as exc:
    raise SkipTest("Image drop tests require pytest, PySide6 and Pillow") from exc

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PIL import Image
from PySide6.QtCore import QByteArray, QMimeData, QObject, QPointF, QTimer, QUrl, Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent, QImage
from PySide6.QtNetwork import QNetworkReply
from PySide6.QtWidgets import QApplication

from vretti_printer.app import MainWindow
from vretti_printer.image_drop import ImageImporter, can_import, image_bytes, image_source
from vretti_printer.model import Label
from vretti_printer.render import render_label


@pytest.fixture(scope='module')
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def png():
    image = Image.new('RGBA', (120, 80), 'white')
    image.putpixel((10, 10), (0, 0, 0, 255))
    buffer = BytesIO()
    image.save(buffer, 'PNG')
    return buffer.getvalue()


@pytest.fixture
def window(qapp):
    with patch('vretti_printer.usb_transport.detect', return_value=False), patch('vretti_printer.usb_transport.send') as send:
        window = MainWindow()
        window.show()
        qapp.processEvents()
        yield window
        send.assert_not_called()
        window.dirty = False
        window.close()
        window.deleteLater()
        qapp.processEvents()


@pytest.mark.parametrize('kind', ['png', 'qimage', 'file', 'html-data', 'data-url'])
def test_image_sources_embed_original_pixels(qapp, tmp_path, png, kind):
    mime = QMimeData()
    data_url = 'data:image/png;base64,' + base64.b64encode(png).decode('ascii')
    if kind == 'png':
        mime.setData('image/png', QByteArray(png))
    elif kind == 'qimage':
        mime.setImageData(QImage.fromData(png))
    elif kind == 'file':
        path = tmp_path / 'QR code.png'
        path.write_bytes(png)
        mime.setUrls([QUrl.fromLocalFile(str(path))])
    elif kind == 'html-data':
        mime.setUrls([QUrl('https://example.com/shipping')])
        mime.setHtml(f'<a href="https://example.com/shipping"><img src="{data_url}"></a>')
    else:
        mime.setText(data_url)
    assert can_import(mime)
    data = image_bytes(image_source(mime))
    with Image.open(BytesIO(data)) as decoded, Image.open(BytesIO(png)) as original:
        assert decoded.convert('RGBA').tobytes() == original.tobytes()


def test_browser_image_url_wins_over_page_link():
    mime = QMimeData()
    mime.setUrls([QUrl('https://example.com/shipping/order')])
    mime.setHtml('<a href="/shipping/order"><img src="/codes/qr?order=123&amp;size=400"></a>')
    assert image_source(mime).toString() == 'https://example.com/codes/qr?order=123&size=400'


def test_blob_url_requires_browser_image_data(qapp):
    mime = QMimeData()
    mime.setHtml('<img src="blob:https://example.com/qr">')
    importer = ImageImporter()
    errors = []
    importer.failed.connect(errors.append)
    importer.load(mime, None)
    assert len(errors) == 1
    assert 'saving it from the browser' in errors[0]


def test_invalid_image_does_not_change_document(window):
    mime = QMimeData()
    mime.setData('image/png', b'not an image')
    with patch('vretti_printer.app.QMessageBox.warning') as warning:
        window.drop_image(mime, QPointF(100, 100))
    warning.assert_called_once()
    assert not window.label.elements
    assert not window.dirty


def test_view_drop_maps_position_and_document_survives_source_removal(window, tmp_path, png):
    path = tmp_path / 'qr.png'
    path.write_bytes(png)
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(path))])
    point = window.view.mapFromScene(QPointF(120, 200))
    enter = QDragEnterEvent(point, Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    move = QDragMoveEvent(point, Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    drop = QDropEvent(QPointF(point), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    for event in (enter, move, drop):
        QApplication.sendEvent(window.view.viewport(), event)
        assert event.isAccepted()
    element, = window.label.elements
    assert abs(element.x - 120) <= 1 and abs(element.y - 200) <= 1
    assert (element.width, element.height) == (120, 80)
    assert window.dirty
    assert window.scene.selectedItems()[0].element is element
    path.unlink()
    saved = tmp_path / 'label.json'
    window.label.save(saved)
    reopened = Label.load(saved)
    assert reopened == window.label
    assert render_label(reopened).getpixel((element.x + 10, element.y + 10)) == 0


def test_drop_outside_label_is_ignored(window, png):
    mime = QMimeData()
    mime.setData('image/png', png)
    point = window.view.mapFromScene(QPointF(-20, -20))
    drop = QDropEvent(QPointF(point), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    window.view.dropEvent(drop)
    assert not drop.isAccepted()
    assert not window.label.elements


def test_large_image_fits_label_and_preserves_aspect(window, png):
    window.image_imported((base64.b64encode(png).decode('ascii'), (1600, 800)), (window.label, QPointF(800, 1200)))
    element, = window.label.elements
    assert element.width == window.label.size[0]
    assert abs(element.width / element.height - 2) < 0.01
    assert element.x + element.width <= window.label.size[0]
    assert element.y + element.height <= window.label.size[1]


def test_late_download_does_not_modify_new_document(window):
    original = window.label
    window.label = Label()
    window.image_imported(('unused', (120, 80)), (original, QPointF(40, 40)))
    assert not window.label.elements
    assert not original.elements
    assert not window.dirty


class FakeReply(QObject):
    readyRead = Signal()
    finished = Signal()

    def __init__(self):
        super().__init__()
        self.data = b''
        self.network_error = QNetworkReply.NetworkError.NoError
        self.aborted = False

    def setReadBufferSize(self, size):
        self.buffer_size = size

    def read(self, size):
        result, self.data = self.data[:size], self.data[size:]
        return result

    def error(self):
        return self.network_error

    def abort(self):
        self.aborted = True
        self.network_error = QNetworkReply.NetworkError.OperationCanceledError
        self.finished.emit()


@pytest.mark.parametrize('outcome', ['success', 'login-page', 'http-error', 'oversize', 'timeout'])
def test_async_url_import(qapp, png, outcome):
    importer = ImageImporter()
    reply = FakeReply()
    ready, errors = [], []
    importer.ready.connect(lambda image, context: ready.append((image, context)))
    importer.failed.connect(errors.append)
    mime = QMimeData()
    mime.setUrls([QUrl('https://example.com/qr?token=test')])
    with patch.object(importer.network, 'get', return_value=reply) as get:
        importer.load(mime, 'document-context')
    get.assert_called_once()
    assert not ready
    if outcome == 'timeout':
        reply.findChild(QTimer).timeout.emit()
    elif outcome == 'oversize':
        with patch('vretti_printer.image_drop.MAX_IMAGE_BYTES', 10):
            reply.data = b'x' * 11
            reply.readyRead.emit()
    else:
        reply.data = b'<html>Sign in</html>' if outcome == 'login-page' else png
        if outcome == 'http-error':
            reply.network_error = QNetworkReply.NetworkError.ContentAccessDenied
        reply.readyRead.emit()
        reply.finished.emit()
    if outcome == 'success':
        assert len(ready) == 1 and not errors
        assert ready[0][0][1] == (120, 80)
        assert ready[0][1] == 'document-context'
    else:
        assert len(errors) == 1 and not ready
        assert 'token=test' not in errors[0]
    assert reply.aborted == (outcome in ('oversize', 'timeout'))


def test_multiple_files_are_not_silently_discarded():
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile('/one.png'), QUrl.fromLocalFile('/two.png')])
    with pytest.raises(ValueError, match='one image at a time'):
        image_source(mime)
