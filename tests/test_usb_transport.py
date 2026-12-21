"""Exercise USB interface selection and cleanup without accessing hardware."""
from types import SimpleNamespace
from unittest.mock import Mock, patch

from unittest import SkipTest

try:
    import pytest
    import usb.core
except ModuleNotFoundError as exc:
    raise SkipTest("USB transport tests require pytest and PyUSB") from exc
from vretti_printer import usb_transport


def device_with_endpoints():
    endpoints = [
        SimpleNamespace(bEndpointAddress=0x81, bmAttributes=2),
        SimpleNamespace(bEndpointAddress=0x02, bmAttributes=3),
        Mock(bEndpointAddress=0x03, bmAttributes=2),
    ]
    interface = Mock(bInterfaceClass=7, bAlternateSetting=0, bInterfaceNumber=2)
    interface.__iter__ = Mock(return_value=iter(endpoints))
    device = Mock()
    device.get_active_configuration.return_value = [
        SimpleNamespace(bInterfaceClass=3, bAlternateSetting=0), interface,
    ]
    return device, endpoints[-1]


@pytest.mark.parametrize('outcome', ['success', 'busy', 'timeout', 'partial'])
def test_interface_lifecycle(outcome):
    device, endpoint = device_with_endpoints()
    endpoint.write.return_value = 2 if outcome == 'partial' else 3
    if outcome == 'timeout':
        endpoint.write.side_effect = usb.core.USBError('Timed out')
    with (
        patch.object(usb_transport, '_find_device', return_value=device),
        patch('usb.util.claim_interface') as claim,
        patch('usb.util.release_interface') as release,
        patch('usb.util.dispose_resources') as dispose,
    ):
        if outcome == 'busy':
            claim.side_effect = usb.core.USBError('Busy')
        if outcome == 'success':
            usb_transport.send(b'abc')
        else:
            with pytest.raises(usb_transport.PrinterError):
                usb_transport.send(b'abc')
        claim.assert_called_once_with(device, 2)
        dispose.assert_called_once_with(device)
        if outcome == 'busy':
            release.assert_not_called()
            endpoint.write.assert_not_called()
        else:
            release.assert_called_once_with(device, 2)
            endpoint.write.assert_called_once_with(b'abc', timeout=5000)


def test_detection_does_not_claim_or_write():
    device, endpoint = device_with_endpoints()
    with patch.object(usb_transport, '_find_device', return_value=device):
        assert usb_transport.detect()
    device.get_active_configuration.assert_not_called()
    endpoint.write.assert_not_called()
