"""Raster tests; skipped when optional runtime libraries cannot be installed."""
import importlib.util
import unittest

from vretti_printer.model import Label, Element

HAS_PILLOW = importlib.util.find_spec("PIL") is not None
HAS_QR = importlib.util.find_spec("qrcode") is not None
HAS_BARCODE = importlib.util.find_spec("barcode") is not None


@unittest.skipUnless(HAS_PILLOW, "Pillow is not installed")
class RenderTests(unittest.TestCase):
    def test_text_swedish_characters(self):
        from vretti_printer.render import render_label
        image = render_label(Label(elements=[Element("text", value="ÅÄÖ åäö")]))
        self.assertEqual(image.mode, "1")
        self.assertEqual(image.size, Label().size)
        self.assertEqual(image.getextrema(), (0, 255))

    @unittest.skipUnless(HAS_QR, "qrcode is not installed")
    def test_qr(self):
        from vretti_printer.render import render_element
        result = render_element(Element("qr", width=240, height=240, value="https://example.com"))
        self.assertEqual(result.size, (240, 240))
        self.assertEqual(result.convert("L").getextrema(), (0, 255))

    @unittest.skipUnless(HAS_BARCODE, "python-barcode is not installed")
    def test_barcode(self):
        from vretti_printer.render import render_element
        result = render_element(Element("barcode", value="12345678"))
        self.assertEqual(result.convert("L").getextrema(), (0, 255))

    def test_pillow_bits_match_tspl_payload(self):
        from PIL import Image
        from vretti_printer.tspl import bitmap_job
        label = Label(width_mm=10.125, height_mm=10)
        image = Image.new('1', label.size, 1)
        image.putpixel((0, 0), 0)
        image.putpixel((80, 1), 0)
        job = bitmap_job(label, image)
        payload = job.split(b'BITMAP 0,0,11,80,0,', 1)[1][:-len(b'\r\nPRINT 1,1\r\n')]
        self.assertEqual(payload, b'\x7f' + b'\xff' * 10 + b'\xff' * 10 + b'\x7f' + b'\xff' * (11 * 78))
