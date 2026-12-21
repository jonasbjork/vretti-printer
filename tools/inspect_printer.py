import usb.core
import usb.util

printer = usb.core.find(
    idVendor=0x2d84,
    idProduct=0x71a9
)

if printer is None:
    raise SystemExit("Printer not found")

print(printer)
