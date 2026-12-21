# Hardware and protocol notes

## Observed in prior standalone tests

The marketed model is Vretti 420B. USB identification reported:

```text
VID: 0x2d84
PID: 0x71a9
MFG:4BARCODE;CMD:CEZD;MDL:4B-2054L;CLS:PRINTER;
```

Direct TSPL printing through PyUSB/libusb succeeded using the active configuration, USB printer-class interface (class 7, alternate setting 0), and a bulk OUT endpoint with a 5000 ms write timeout.

The earlier text test used SIZE 4,6; GAP 3 mm,0 mm; DIRECTION 1; CLS; TEXT; PRINT 1,1. Commands were separated by CRLF. A subsequent bitmap test used a 560 × 280 one-bit Pillow image, BITMAP with a width in bytes, mode 0, and raw image bytes. Rendering with macOS Arial supported Swedish characters without relying on printer-resident font encodings.

These observations are from earlier experiments, not tests performed by the integrated application.

## Initial implementation assumptions

- 8 dots/mm (approximately 203 dpi).
- 4 × 6 inch label: 813 × 1219 dots using rounded conversion.
- 3 mm default inter-label gap.
- White is bit 1, black is bit 0, with rows packed MSB-first. The encoder sets any unused right-edge padding bits white.
- TSPL bitmap overlay mode 0; print direction 1.
- Software label width limit 104 mm and height limit 300 mm. These are conservative starting editor limits, not verified hardware specifications.
- A single bulk endpoint write per job. A successful write means the job was transferred, not necessarily physically printed.

Validate polarity, rounding, edge padding, maximum printable width, the gap command and print orientation using a single physical label before production use.

## Troubleshooting

- If the printer is absent, reconnect USB and check its identity.
- If libusb cannot be loaded, install it with Homebrew.
- If the device is detected but printing fails, check whether another application or driver has claimed its interface.
- Never automatically retry a partially transmitted job; it may already have reached the printer.

## Integration review — 2026-12-21

Compared with the preserved `tools/print_bitmap.py`, the application retains CRLF commands, bitmap mode 0, Pillow bit polarity, direction 1, the 3 mm gap and a 5000 ms single bulk write. It uses explicit `SIZE 101.6 mm,152.4 mm` rather than `SIZE 4,6`, starts the bitmap at `(0, 0)` rather than `(120, 120)`, and sends the full label raster with white padding to a byte boundary. A first integrated physical print using these settings was confirmed successful by Jonas; exact scale and edge behavior still require measurement.

Transport selects the active configuration and a class 7 / alternate 0 interface with bulk OUT, as in the original experiment. It additionally releases a claimed interface explicitly and rejects incomplete writes without retrying. If no configuration is set, it attempts to set the default configuration; this fallback has not been hardware-tested. It does not detach drivers or reset the device.

The native application detected the connected printer without sending a print job. After explicit approval, one copy was sent through the GUI and Jonas confirmed that the physical print worked. Jonas confirmed QR scanning and correct ÅÄÖ output; the frame looks correct visually. Exact calibration measurements remain open. Code 128 was not scan-tested because no compatible reader/app was available. Detection runs at startup and through the Check USB connection menu action; continuous hotplug monitoring is not implemented.
