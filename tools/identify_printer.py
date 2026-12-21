import usb.core
import usb.util

printer = usb.core.find(
    idVendor=0x2d84,
    idProduct=0x71a9
)

if printer is None:
    raise SystemExit("Printer not found")

try:
    response = printer.ctrl_transfer(
        0xA1,  # Request type
        0x00,  # GET_DEVICE_ID
        0x00,  # Configuration index
        0x00,  # Interface and alternate setting
        1024,  # Maximum response length
        timeout=2000
    )

    data = bytes(response)
    length = int.from_bytes(data[:2], "big")

    print(data[2:length].decode(
        "ascii", errors="replace"
    ))

except usb.core.USBError as error:
    print(f"USB error: {error}")

finally:
    usb.util.dispose_resources(printer)
