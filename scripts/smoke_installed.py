"""Check the installed distribution offline, with all printer access mocked."""
import os
from importlib.metadata import metadata, version
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QApplication
from vretti_printer import __file__ as package_file
from vretti_printer.app import MainWindow
from vretti_printer.model import Label
from vretti_printer.render import render_label
from vretti_printer.tspl import bitmap_job

# Run this script using a clean virtual environment, outside the source checkout.
checkout = Path(__file__).resolve().parents[1]
assert not Path(package_file).resolve().is_relative_to(checkout), package_file
assert version('vretti-printer') == '0.1.0a1'
assert metadata('vretti-printer')['License-Expression'] == 'MIT'
assert set(metadata('vretti-printer')['Requires-Python'].split(',')) == {'>=3.14', '<3.15'}
app = QApplication([])
with patch('vretti_printer.usb_transport.detect', return_value=False), patch('vretti_printer.usb_transport.send') as send:
    window = MainWindow()
    window.show()
    app.processEvents()
    window.add_heading('DHL')
    window.add('qr')
    window.inline_editor.input.setText('VRETTI-INSTALLED-PACKAGE-TEST')
    assert window.finish_inline_edit()
    window.add('text')
    window.inline_editor.input.setPlainText('ÅÄÖ åäö')
    assert window.finish_inline_edit()
    raster = render_label(window.label)
    assert raster.size == Label().size and raster.mode == '1'
    assert bitmap_job(window.label, raster).endswith(b'PRINT 1,1\r\n')
    send.assert_not_called()
    window.dirty = False
    window.close()
print(f'Installed package smoke test passed: {package_file}')
