import usb.core
import usb.util
from PIL import Image, ImageDraw, ImageFont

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

    width = 560
    height = 280

    image = Image.new("1", (width, height), 1)
    draw = ImageDraw.Draw(image)

#    font_large = ImageFont.load_default(size=48)
#    font_small = ImageFont.load_default(size=28)

    font_path = "/System/Library/Fonts/Supplemental/Arial.ttf"
    font_large = ImageFont.truetype(font_path, size=48)
    font_small = ImageFont.truetype(font_path, size=28)

    draw.rounded_rectangle(
        (0, 0, width - 1, height - 1),
        radius=20,
        outline=0,
        width=3
    )

    draw.text(
        (30, 30),
        "KAROSHI",
        font=font_large,
        fill=0
    )

    draw.text(
        (30, 120),
        "Åäö fungerar också! ÅÄÖ åäö",
        font=font_small,
        fill=0
    )

    draw.text(
        (30, 170),
        "Python + USB + TSPL",
        font=font_small,
        fill=0
    )

    image.save("preview.png")

    payload = (
        b"SIZE 4,6\r\n"
        b"GAP 3 mm,0 mm\r\n"
        b"DIRECTION 1\r\n"
        b"CLS\r\n"
        + f"BITMAP 120,120,{width // 8},{height},0,".encode()
        + image.tobytes()
        + b"\r\nPRINT 1,1\r\n"
    ) 

    sent = endpoint.write(payload, timeout=5000)

    print(f"Sent {sent} bytes to printer")

except usb.core.USBError as error:
    print(f"USB error: {error}")

finally:
    usb.util.dispose_resources(printer)
