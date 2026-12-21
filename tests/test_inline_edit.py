"""Verify direct canvas entry, toolbar actions and explicit print-button behavior."""
import os
import time
from unittest import SkipTest
from unittest.mock import patch

try:
    import pytest
    import PySide6
    import PIL
except ModuleNotFoundError as exc:
    raise SkipTest('Editor tests require pytest, PySide6 and Pillow') from exc

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPlainTextEdit, QToolButton

from vretti_printer.app import MainWindow
from vretti_printer.model import Label
from vretti_printer.render import render_label


@pytest.fixture(scope='module')
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(qapp):
    with patch('vretti_printer.usb_transport.detect', return_value=False), patch('vretti_printer.usb_transport.send') as send:
        window = MainWindow()
        window.test_send = send
        window.show()
        qapp.processEvents()
        yield window
        if window.inline_editor is not None:
            window.inline_editor.cancel()
        if window.worker is not None:
            window.worker.wait(1000)
            qapp.processEvents()
        window.dirty = False
        window.close()
        window.deleteLater()
        qapp.processEvents()


def action(window, title):
    return next(action for action in window.toolbar.actions() if action.text() == title)


@pytest.mark.parametrize('kind,title,value', [('text', 'Text', 'Hello label'), ('qr', 'QR Code', 'https://example.com/qr'), ('barcode', 'Barcode', 'VRETTI420B')])
def test_toolbar_adds_focused_object_without_dialog(window, qapp, kind, title, value):
    with patch('vretti_printer.app.ElementDialog') as dialog:
        action(window, title).trigger()
    dialog.assert_not_called()
    editor = window.inline_editor
    assert editor is not None
    assert editor.input.hasFocus()
    assert window.label.elements[0].kind == kind
    QTest.keyClicks(editor.input, value)
    assert window.label.elements[0].value == value
    modifier = Qt.KeyboardModifier.ControlModifier if kind == 'text' else Qt.KeyboardModifier.NoModifier
    QTest.keyClick(editor.input, Qt.Key.Key_Return, modifier)
    qapp.processEvents()
    assert window.inline_editor is None
    assert len(window.label.elements) == 1
    assert render_label(window.label).getextrema() == (0, 255)
    window.test_send.assert_not_called()


def test_multiline_unicode_text_and_json_roundtrip(window, tmp_path):
    window.add('text')
    editor = window.inline_editor
    editor.input.setPlainText('ÅÄÖ åäö\nSecond line')
    assert window.label.elements[0].value == 'ÅÄÖ åäö\nSecond line'
    assert editor.finish()
    window.path = tmp_path / 'typed.json'
    assert window.save()
    assert Label.load(window.path) == window.label


def test_clicking_elsewhere_finishes_inline_entry(window, qapp):
    window.add('qr')
    window.inline_editor.input.setText('Ready')
    QTest.mouseClick(window.view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, window.view.mapFromScene(700, 900))
    qapp.processEvents()
    assert window.inline_editor is None
    assert window.label.elements[0].value == 'Ready'


@pytest.mark.parametrize('kind', ['text', 'qr', 'barcode'])
def test_escape_or_empty_entry_removes_new_object(window, qapp, kind):
    window.add(kind)
    QTest.keyClick(window.inline_editor.input, Qt.Key.Key_Escape)
    qapp.processEvents()
    assert not window.label.elements
    assert window.inline_editor is None
    window.add(kind)
    assert window.finish_inline_edit()
    assert not window.label.elements


def test_invalid_code_blocks_print_and_keeps_editor(window, qapp):
    window.add('barcode')
    editor = window.inline_editor
    editor.input.setText('A' * 200)
    assert not editor.valid
    with patch('vretti_printer.app.QInputDialog.getInt') as prompt:
        window.print_action.trigger()
    prompt.assert_not_called()
    window.test_send.assert_not_called()
    assert window.inline_editor is editor
    editor.input.setText('12345678')
    assert editor.valid
    assert editor.finish()


@pytest.mark.parametrize('name', ['Postnord', 'DHL', 'Bring', 'DSV', 'Instabox'])
def test_carrier_menu_creates_movable_resizable_heading(window, name):
    carrier = action(window, 'Carrier heading')
    menu = carrier.menu()
    chosen = next(a for a in menu.actions() if a.text() == name)
    chosen.trigger()
    heading, = window.label.elements
    assert heading.kind == 'text' and heading.value == name
    assert heading.font_size == 64
    item, = window.scene.selectedItems()
    assert all(handle.isVisible() for handle in item.handles.values())
    assert window.toolbar.widgetForAction(carrier).popupMode() == QToolButton.ToolButtonPopupMode.InstantPopup
    window.test_send.assert_not_called()


def test_print_button_sends_one_copy_without_prompt_and_locks_while_sending(window, qapp):
    window.add_heading('Postnord')
    with patch('vretti_printer.app.QInputDialog.getInt') as prompt:
        window.print_action.trigger()
        assert not window.print_action.isEnabled()
        assert not window.print_copies_action.isEnabled()
        window.print_label(copies=1)
        worker = window.worker
        assert worker.wait(1000)
        deadline = time.monotonic() + 1
        while window.worker is not None and time.monotonic() < deadline:
            qapp.processEvents()
    prompt.assert_not_called()
    window.test_send.assert_called_once()
    assert window.test_send.call_args.args[0].endswith(b'PRINT 1,1\r\n')
    assert window.print_action.isEnabled()
    assert window.print_copies_action.isEnabled()


def test_print_button_finishes_content_before_printing(window, qapp):
    window.add('text')
    window.inline_editor.input.setPlainText('Print this')
    window.print_action.trigger()
    assert window.inline_editor is None
    window.worker.wait(1000)
    qapp.processEvents()
    window.test_send.assert_called_once()
    assert window.label.elements[0].value == 'Print this'


def test_toolbar_uses_icons(window):
    assert window.toolbar.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly
    for title in ('Text', 'Image', 'QR Code', 'Barcode', 'Carrier heading', 'Print'):
        assert not action(window, title).icon().isNull()


def test_unsupported_barcode_characters_can_be_corrected(window):
    window.add('barcode')
    editor = window.inline_editor
    editor.input.setText('ÅÄÖ')
    assert not editor.valid
    assert not editor.finish()
    editor.input.setText('123456')
    assert editor.valid
    assert editor.finish()
    assert window.label.elements[0].value == '123456'


def test_backspace_during_typing_does_not_delete_object(window, qapp):
    window.add('text')
    editor = window.inline_editor
    QTest.keyClicks(editor.input, 'Hello')
    QTest.keyClick(editor.input, Qt.Key.Key_Backspace)
    qapp.processEvents()
    assert len(window.label.elements) == 1
    assert window.label.elements[0].value == 'Hell'
    assert editor.finish()


def test_carrier_button_opens_menu(window, qapp):
    from PySide6.QtCore import QTimer
    menu = action(window, 'Carrier heading').menu()
    shown = []
    menu.aboutToShow.connect(lambda: shown.append(True))
    QTimer.singleShot(20, menu.close)
    QTest.mouseClick(window.toolbar.widgetForAction(action(window, 'Carrier heading')), Qt.MouseButton.LeftButton)
    qapp.processEvents()
    assert shown
