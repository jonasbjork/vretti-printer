"""Tests that require no printer, GUI or third-party packages."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from contextlib import contextmanager

from vretti_printer.model import Label, Element
from vretti_printer.tspl import bitmap_job
from vretti_printer import usb_transport


class Raster:
    mode = "1"

    def __init__(self, size):
        self.size = size
        self.width, self.height = size

    def tobytes(self):
        return bytes(((self.width + 7) // 8) * self.height)


class CoreTests(unittest.TestCase):
    def test_default_size(self):
        self.assertEqual(Label().size, (813, 1219))

    def test_document_round_trip(self):
        label = Label(elements=[Element("text", value="ÅÄÖ åäö")])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "label.json"
            label.save(path)
            self.assertEqual(Label.load(path), label)

    def test_bad_dimensions(self):
        for width in (0, 105, float("nan")):
            with self.assertRaises(ValueError):
                Label(width_mm=width).validate()

    def test_duplicate_ids(self):
        element = Element("text")
        with self.assertRaises(ValueError):
            Label(elements=[element, element]).validate()

    def test_tspl_binary_payload_and_padding(self):
        label = Label(width_mm=10.125, height_mm=10)
        image = Raster(label.size)
        job = bitmap_job(label, image, 2)
        prefix = b"SIZE 10.125 mm,10 mm\r\nGAP 3 mm,0 mm\r\nDIRECTION 1\r\nCLS\r\nBITMAP 0,0,11,80,0,"
        self.assertTrue(job.startswith(prefix))
        self.assertEqual(job[len(prefix):-len(b"\r\nPRINT 2,1\r\n")], (b"\x00" * 10 + b"\x7f") * 80)
        self.assertTrue(job.endswith(b"\r\nPRINT 2,1\r\n"))

    def test_invalid_copies(self):
        label = Label()
        with self.assertRaises(ValueError):
            bitmap_job(label, Raster(label.size), 0)

    def test_transport_writes_once(self):
        endpoint = Mock()
        endpoint.write.return_value = 3

        @contextmanager
        def fake_endpoint(device):
            yield endpoint

        with patch.object(usb_transport, "_find_device", return_value=object()), patch.object(usb_transport, "_endpoint", fake_endpoint):
            usb_transport.send(b"abc")
        endpoint.write.assert_called_once_with(b"abc", timeout=5000)

    def test_incomplete_transfer_is_not_retried(self):
        endpoint = Mock()
        endpoint.write.return_value = 2

        @contextmanager
        def fake_endpoint(device):
            yield endpoint

        with patch.object(usb_transport, "_find_device", return_value=object()), patch.object(usb_transport, "_endpoint", fake_endpoint):
            with self.assertRaises(usb_transport.PrinterError):
                usb_transport.send(b"abc")
        endpoint.write.assert_called_once()

    def test_missing_printer(self):
        with patch.object(usb_transport, "_find_device", return_value=None):
            self.assertFalse(usb_transport.detect())
            with self.assertRaises(usb_transport.PrinterError):
                usb_transport.send(b"abc")


if __name__ == "__main__":
    unittest.main()
