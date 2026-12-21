import usb.core
import usb.util

VID = 0x2d84
PID = 0x71a9

printer = usb.core.find(
    idVendor=VID,
    idProduct=PID
)

if printer is None:
    raise SystemExit("Printer not found")

try:
    config = printer.get_active_configuration()

    interface = usb.util.find_descriptor(
        config,
        bInterfaceClass=7,
        bAlternateSetting=0
    )

    if interface is None:
        raise SystemExit("Printer interface not found")

    endpoint = usb.util.find_descriptor(
        interface,
        custom_match=lambda ep: (
            usb.util.endpoint_direction(
                ep.bEndpointAddress
            ) == usb.util.ENDPOINT_OUT
            and usb.util.endpoint_type(
                ep.bmAttributes
            ) == usb.util.ENDPOINT_TYPE_BULK
        )
    )

    if endpoint is None:
        raise SystemExit("USB output endpoint not found")

    usb.util.claim_interface(
        printer, interface.bInterfaceNumber
    )

    print(f"Interface: {interface.bInterfaceNumber}")
    print(f"Endpoint:  0x{endpoint.bEndpointAddress:02x}")

    commands = [
        "SIZE 4,6",
        "GAP 3 mm,0 mm",
        "DIRECTION 1",
        "CLS",
        'TEXT 120,120,"3",0,2,2,"HELLO JONAS!"',
        'TEXT 120,200,"3",0,1,1,"Direct USB printing"',
        'TEXT 120,240,"3",0,1,1,"No printer driver!"',
        "PRINT 1,1"
    ]

    payload = ("\r\n".join(commands) + "\r\n").encode("ascii")

    sent = endpoint.write(payload, timeout=5000)

    print(f"Sent {sent} bytes to printer")

except usb.core.USBError as error:
    print(f"USB error: {error}")

finally:
    usb.util.dispose_resources(printer)
