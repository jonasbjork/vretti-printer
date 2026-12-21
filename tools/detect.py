import usb.core

for device in usb.core.find(find_all=True):
    print(
        f"VID: {device.idVendor:04x} "
        f"PID: {device.idProduct:04x}"
    )

    try:
        print(f"  Manufacturer: {device.manufacturer}")
        print(f"  Product:      {device.product}")
    except (usb.core.USBError, ValueError):
        pass
