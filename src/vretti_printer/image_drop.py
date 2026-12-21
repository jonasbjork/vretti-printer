"""Import dragged images without coupling network access to rendering or USB."""
import base64
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from urllib.parse import unquote_to_bytes

from PySide6.QtCore import QBuffer, QIODevice, QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QGraphicsView

from .render import prepare_image

MAX_IMAGE_BYTES = 20 * 1024 * 1024
DOWNLOAD_TIMEOUT_MS = 20_000
IMAGE_MIME_TYPES = ('image/png', 'image/jpeg', 'image/webp', 'image/tiff', 'image/bmp', 'image/gif')
IMPORT_ERROR = 'Could not import the image. Try saving it from the browser and dragging the saved file onto the label.'


class ImageHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.source = None

    def handle_starttag(self, tag, attrs):
        if tag.lower() == 'img' and self.source is None:
            self.source = dict(attrs).get('src')


def can_import(mime):
    """Inspect formats during a drag without decoding images or fetching URLs."""
    return (
        mime.hasImage()
        or any(mime.hasFormat(kind) for kind in IMAGE_MIME_TYPES)
        or mime.hasUrls()
        or (mime.hasHtml() and '<img' in mime.html().lower())
        or mime.text().strip().startswith(('https://', 'http://', 'data:image/'))
    )


def image_source(mime):
    """Copy the image bytes or URL while the drop's MIME object is still alive."""
    for kind in IMAGE_MIME_TYPES:
        if mime.hasFormat(kind):
            return bytes(mime.data(kind))
    if mime.hasImage():
        image = mime.imageData()
        if isinstance(image, QPixmap):
            image = image.toImage()
        if isinstance(image, QImage) and not image.isNull():
            if image.width() * image.height() > 20_000_000:
                raise ValueError('Image exceeds the 20 megapixel import limit')
            buffer = QBuffer()
            buffer.open(QIODevice.OpenModeFlag.WriteOnly)
            if not image.save(buffer, 'PNG'):
                raise ValueError(IMPORT_ERROR)
            return bytes(buffer.data())
    urls = mime.urls()
    if len(urls) > 1:
        raise ValueError('Drop one image at a time')
    if urls and urls[0].isLocalFile():
        return QUrl(urls[0])
    if mime.hasHtml():
        html = ImageHTML()
        html.feed(mime.html())
        if html.source:
            url = QUrl(html.source)
            if url.isRelative() and urls:
                url = urls[0].resolved(url)
            # HTML may also contain a link to the page. Prefer the actual image.
            if url.scheme() in ('http', 'https', 'data'):
                return url
            raise ValueError(IMPORT_ERROR)
    if urls:
        return QUrl(urls[0])
    return QUrl(mime.text().strip())


def image_bytes(source):
    """Read an embedded image or explicitly dropped local file, with a size cap."""
    if isinstance(source, bytes):
        data = source
    elif source.isLocalFile():
        with Path(source.toLocalFile()).open('rb') as file:
            data = file.read(MAX_IMAGE_BYTES + 1)
    elif source.scheme() == 'data':
        header, separator, content = source.toString(QUrl.ComponentFormattingOption.FullyEncoded).partition(',')
        if not separator or not header.lower().startswith('data:image/'):
            raise ValueError(IMPORT_ERROR)
        if len(content) > MAX_IMAGE_BYTES * 4:
            raise ValueError('Image exceeds the 20 MB import limit')
        encoded = unquote_to_bytes(content)
        data = base64.b64decode(encoded, validate=True) if header.lower().endswith(';base64') else encoded
    else:
        raise ValueError(IMPORT_ERROR)
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError('Image exceeds the 20 MB import limit')
    return data


class ImageImporter(QObject):
    ready = Signal(object, object)
    failed = Signal(str)
    downloading = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.network = QNetworkAccessManager(self)

    def load(self, mime, context):
        try:
            source = image_source(mime)
            if isinstance(source, QUrl) and source.scheme() in ('http', 'https'):
                self._download(source, context)
            else:
                self._decode(image_bytes(source), context)
        except Exception as exc:
            self.failed.emit(f'{IMPORT_ERROR}\n\n{exc}')

    def _decode(self, data, context):
        value, size = prepare_image(BytesIO(data))
        self.ready.emit((value, size), context)

    def _download(self, url, context):
        request = QNetworkRequest(url)
        request.setTransferTimeout(DOWNLOAD_TIMEOUT_MS)
        request.setMaximumRedirectsAllowed(5)
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                             QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy)
        reply = self.network.get(request)
        reply.setReadBufferSize(MAX_IMAGE_BYTES + 1)
        data = bytearray()
        failure = []
        timer = QTimer(reply)
        timer.setSingleShot(True)

        def abort(message):
            if not failure:
                failure.append(message)
                reply.abort()

        def read():
            data.extend(bytes(reply.read(MAX_IMAGE_BYTES + 1 - len(data))))
            if len(data) > MAX_IMAGE_BYTES:
                abort('Image exceeds the 20 MB import limit')

        def finished():
            timer.stop()
            try:
                if reply.error() != QNetworkReply.NetworkError.NoError or failure:
                    raise ValueError(failure[0] if failure else 'Image download failed; the site may require a browser login.')
                read()
                if failure:
                    raise ValueError(failure[0])
                self._decode(bytes(data), context)
            except Exception as exc:
                self.failed.emit(f'{IMPORT_ERROR}\n\n{exc}')
            finally:
                reply.deleteLater()

        timer.timeout.connect(lambda: abort('Image download timed out'))
        reply.readyRead.connect(read)
        reply.finished.connect(finished)
        timer.start(DOWNLOAD_TIMEOUT_MS)
        self.downloading.emit()


class ImageDropView(QGraphicsView):
    imageDropped = Signal(object, object)

    def __init__(self, scene, parent=None):
        super().__init__(scene, parent)
        self.setAcceptDrops(True)
        self.setToolTip('Drag an image from your browser or Finder onto the label')

    def dragEnterEvent(self, event):
        if can_import(event.mimeData()):
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        point = self.mapToScene(event.position().toPoint())
        if self.sceneRect().contains(point) and can_import(event.mimeData()):
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
        else:
            event.ignore()

    def dropEvent(self, event):
        point = self.mapToScene(event.position().toPoint())
        if self.sceneRect().contains(point) and can_import(event.mimeData()):
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            self.imageDropped.emit(event.mimeData(), point)
        else:
            event.ignore()
