"""Direct USB transport for the identified 4BARCODE printer."""
from contextlib import contextmanager
from ctypes.util import find_library
from pathlib import Path

VID = 0x2D84
PID = 0x71A9
TIMEOUT_MS = 5000


class PrinterError(RuntimeError):
    pass


def _find_device():
    import usb.core
    import usb.backend.libusb1

    paths = (
        "/opt/homebrew/lib/libusb-1.0.dylib",
        "/usr/local/lib/libusb-1.0.dylib",
    )
    library = next((p for p in paths if Path(p).exists()), None)
    backend = usb.backend.libusb1.get_backend(
        find_library=lambda name: library or find_library(name)
    )
    if backend is None:
        raise PrinterError("libusb not available. Install it with: brew install libusb")
    return usb.core.find(idVendor=VID, idProduct=PID, backend=backend)


def detect():
    """Detect without claiming an interface or sending data."""
    return _find_device() is not None


@contextmanager
def _endpoint(device):
    import usb.util

    interface = None
    claimed = False
    try:
        try:
            config = device.get_active_configuration()
        except Exception as exc:
            import usb.core
            if not isinstance(exc, usb.core.USBError) or exc.strerror != "Configuration not set":
                raise
            device.set_configuration()
            config = device.get_active_configuration()
        for candidate in config:
            if candidate.bInterfaceClass != 7 or candidate.bAlternateSetting != 0:
                continue
            endpoint = usb.util.find_descriptor(
                candidate,
                custom_match=lambda ep: (
                    usb.util.endpoint_direction(ep.bEndpointAddress) == usb.util.ENDPOINT_OUT
                    and usb.util.endpoint_type(ep.bmAttributes) == usb.util.ENDPOINT_TYPE_BULK
                ),
            )
            if endpoint is not None:
                interface = candidate.bInterfaceNumber
                usb.util.claim_interface(device, interface)
                claimed = True
                yield endpoint
                return
        raise PrinterError("No USB printer-class bulk OUT endpoint found")
    finally:
        try:
            if claimed:
                usb.util.release_interface(device, interface)
        finally:
            usb.util.dispose_resources(device)


def send(job: bytes):
    """Send once. A failed transfer is never automatically retried."""
    try:
        device = _find_device()
        if device is None:
            raise PrinterError("Vretti 420B not found. Check the USB connection.")
        with _endpoint(device) as endpoint:
            sent = endpoint.write(job, timeout=TIMEOUT_MS)
            if sent != len(job):
                raise PrinterError(f"Incomplete USB transfer ({sent}/{len(job)} bytes)")
    except PrinterError:
        raise
    except Exception as exc:
        raise PrinterError(f"USB transfer failed: {exc}") from exc
