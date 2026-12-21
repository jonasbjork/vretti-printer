"""Exercise resizing through viewport events without printer access."""
import base64
from dataclasses import replace
from io import BytesIO
import os
from unittest import SkipTest
from unittest.mock import patch

try:
    import pytest
    import PySide6
    import PIL
except ModuleNotFoundError as exc:
    raise SkipTest('Resize tests require pytest, PySide6 and Pillow') from exc

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PIL import Image
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QGraphicsItem

from vretti_printer.app import MainWindow
from vretti_printer.editor_items import CORNERS, LabelItem, resized_element
from vretti_printer.model import Element, Label
from vretti_printer.render import render_element, render_label


@pytest.fixture(scope='module')
def qapp():
    return QApplication.instance() or QApplication([])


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


def make_element(kind='image'):
    value = 'Resize ÅÄÖ' if kind == 'text' else 'VRETTI420B'
    if kind == 'image':
        image = Image.new('RGBA', (240, 120), 'black')
        data = BytesIO()
        image.save(data, 'PNG')
        value = base64.b64encode(data.getvalue()).decode('ascii')
    return Element(kind, x=200, y=250, width=240, height=120, value=value, font_size=32)


def add_item(window, qapp, element):
    window.label.elements.append(element)
    window.refresh(element.id)
    qapp.processEvents()
    return next(item for item in window.scene.items() if isinstance(item, LabelItem))


def anchor(element, corner):
    sx, sy = CORNERS[corner]
    return element.x + (element.width if sx < 0 else 0), element.y + (element.height if sy < 0 else 0)


@pytest.mark.parametrize('kind', ['image', 'qr', 'text', 'barcode'])
@pytest.mark.parametrize('corner', CORNERS)
def test_corner_geometry_preserves_opposite_anchor(kind, corner):
    original = make_element(kind)
    sx, sy = CORNERS[corner]
    x, y = anchor(original, corner)
    point = QPointF(x + sx * original.width * 1.5, y + sy * original.height * 1.5)
    result = resized_element(original, corner, point, Label().size)
    assert (result.width, result.height) == (360, 180)
    assert anchor(result, corner) == (x, y)
    assert result.font_size == (48 if kind == 'text' else 32)
    assert original.width == 240
    result.validate()
    render_element(result)


@pytest.mark.parametrize('corner', CORNERS)
def test_real_handle_drag_updates_document_and_selection(window, qapp, corner):
    original = make_element()
    before = replace(original)
    item = add_item(window, qapp, original)
    handle = item.handles[corner]
    sx, sy = CORNERS[corner]
    start = window.view.mapFromScene(handle.scenePos())
    target = window.view.mapFromScene(handle.scenePos() + QPointF(sx * 100, sy * 50))
    viewport = window.view.viewport()
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    QTest.mouseMove(viewport, target, 1)
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, target)
    qapp.processEvents()
    assert abs(original.width - 340) <= 3
    assert abs(original.height - 170) <= 2
    assert anchor(original, corner) == anchor(before, corner)
    assert window.dirty
    assert item.isSelected()
    assert all(handle.isVisible() for handle in item.handles.values())
    assert item.pixmap().size().width() == original.width
    assert item.pixmap().size().height() == original.height


def test_handle_size_stays_constant_and_hides_on_deselection(window, qapp):
    item = add_item(window, qapp, make_element())
    handle = item.handles['bottom-right']
    assert handle.flags() & QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations
    before = handle.deviceTransform(window.view.viewportTransform()).mapRect(handle.rect()).size()
    window.view.scale(1.7, 1.7)
    after = handle.deviceTransform(window.view.viewportTransform()).mapRect(handle.rect()).size()
    assert before == after
    item.setSelected(False)
    assert all(not handle.isVisible() for handle in item.handles.values())


@pytest.mark.parametrize('corner', CORNERS)
def test_oversize_drag_stays_on_label(corner):
    original = make_element()
    sx, sy = CORNERS[corner]
    result = resized_element(original, corner, QPointF(sx * 10000, sy * 10000), Label().size)
    assert result.x >= 0 and result.y >= 0
    assert result.x + result.width <= Label().size[0]
    assert result.y + result.height <= Label().size[1]
    assert abs(result.width / result.height - 2) < 0.02
    assert anchor(result, corner) == anchor(original, corner)


@pytest.mark.parametrize('kind', ['qr', 'barcode'])
def test_too_small_code_retains_last_valid_state(window, qapp, kind):
    element = make_element(kind)
    item = add_item(window, qapp, element)
    old = replace(element)
    candidate = replace(element, width=8, height=8)
    item.apply_resize(candidate)
    assert element == old
    assert not window.dirty
    assert 'too' in window.statusBar().currentMessage().lower()


def test_text_font_limit_is_enforced():
    original = Element('text', x=40, y=40, width=200, height=200, font_size=500)
    result = resized_element(original, 'bottom-right', QPointF(800, 1200), Label().size)
    assert result.font_size == 600
    assert (result.width, result.height) == (240, 240)


def test_resize_persists_and_handles_are_not_printed(window, qapp, tmp_path):
    element = make_element()
    item = add_item(window, qapp, element)
    candidate = resized_element(element, 'bottom-right', QPointF(560, 430), window.label.size)
    item.apply_resize(candidate)
    path = tmp_path / 'resized.json'
    window.label.save(path)
    label = Label.load(path)
    assert label == window.label
    image = render_label(label)
    assert image.getpixel((element.x + element.width - 1, element.y + element.height - 1)) == 0
    assert image.getpixel((element.x + element.width, element.y + element.height)) == 255
    assert image.mode == '1'
    assert item.isSelected()
    item.setSelected(False)
    assert render_label(label).tobytes() == image.tobytes()


def test_move_and_edit_work_after_resize(window, qapp):
    element = make_element()
    item = add_item(window, qapp, element)
    item.apply_resize(replace(element, width=360, height=180))
    item.setPos(300, 400)
    assert (element.x, element.y, element.width, element.height) == (300, 400, 360, 180)
    with patch.object(window, 'edit') as edit:
        window.edit_selected()
    edit.assert_called_once_with(element)
