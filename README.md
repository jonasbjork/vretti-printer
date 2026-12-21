# Vretti Printer

A native macOS label designer for the Vretti 420B thermal label printer over USB. Designed for 4 × 6 inch shipping labels and independent of the vendor's macOS driver.

![Vretti Printer label editor showing text, QR code, barcode and calibration image](docs/images/vretti-printer.png)

## Status

First alpha: **0.1.0a1** (Git tag `v0.1.0-alpha.1`), distributed as a Python package for macOS. A standalone `.app` is not included. Direct USB printing, Swedish characters, QR scanning and image dragging from Tradera have been confirmed on a Vretti 420B. Code 128 scan readability is still unverified. See [release notes](docs/releases/0.1.0a1.md) and [known limitations](#known-limitations).

## Features

- USB detection for the identified printer
- Editable label dimensions and gap
- Drag-to-position text, images, QR codes and Code 128 barcodes
- Drop images directly from Finder or a browser onto the label
- Icon toolbar with direct text, QR code and barcode entry
- Corner handles for interactive resizing
- Carrier headings: Postnord, DHL, Bring, DSV and Instabox
- One-click single-copy printing; multiple copies available from the Printer menu
- Double-click or press Return to edit an element's properties
- Portable versioned JSON documents with embedded images
- Monochrome print preview and PNG export
- Direct TSPL bitmap printing, with a choice of 1–99 copies

## Install the alpha

Requirements: macOS 14 or later, Python 3.14, libusb, and a Vretti 420B connected by USB. Hardware validation was performed on Apple silicon; Intel Macs have not been independently hardware-tested. Initial installation needs internet access to download Python dependencies.

1. Install Python and libusb with Homebrew:

   ```sh
   brew install python@3.14 libusb
   ```

2. Download `vretti_printer-0.1.0a1-py3-none-any.whl` from [GitHub Releases](https://github.com/jonasbjork/vretti-printer/releases).

3. Create an isolated environment and install the downloaded wheel (adjust the download path if needed):

   ```sh
   python3.14 -m venv ~/.venvs/vretti-printer
   source ~/.venvs/vretti-printer/bin/activate
   python -m pip install ~/Downloads/vretti_printer-0.1.0a1-py3-none-any.whl
   vretti-printer
   ```

On later launches:

```sh
source ~/.venvs/vretti-printer/bin/activate
vretti-printer
```

### Install from source instead

Download the source archive from the same release and extract it, or clone the tagged source:

```sh
git clone https://github.com/jonasbjork/vretti-printer.git
cd vretti-printer
git checkout v0.1.0-alpha.1
python3.14 -m venv .venv314
source .venv314/bin/activate
python -m pip install .
vretti-printer
```

The app prints directly through libusb and does not require the vendor's printer driver.

## First label

1. Connect the printer by USB and load 4 × 6 inch gap labels.
2. Launch the application and check the printer status. Use **Printer → Check USB connection** after connecting or reconnecting.
3. Click the **Text** icon and type, for example `ÅÄÖ åäö — Vretti 420B`, directly into the box on the label.
4. Click outside the box to finish, drag the object into position, and drag a corner to resize it.
5. Add an optional QR code, image or Code 128 barcode. The QR and Barcode icons focus a content field on the label immediately.
6. Use the truck icon to add a carrier heading. Click **Preview** to check the monochrome raster.
7. Save the document, then click the **Print** icon once to print one copy immediately.
8. Check physical size, orientation, polarity and whether the barcode can be scanned before printing additional copies.

Detection means the USB device was found, not that it is available for printing. If the interface is busy, close other software using the printer. The program does not detach drivers, reset the printer or automatically retry failed print jobs.

## Drag images onto a label

Drag an image file from Finder, or drag an image such as a shipping QR code from your browser onto the white label. The image is added at the drop position and selected immediately. Its proportions are preserved; large images fit within the label. Drag it to reposition it, or select it and drag a corner handle to resize it. Double-click to enter exact dimensions.

Dropped images are embedded as PNG data in the JSON document. Saving and reopening the label does not require the original file or website. QR images retain their source pixel dimensions when they fit; check Preview before printing.

Browser drops support image data, embedded data URLs, and HTTP/HTTPS image addresses (including an image source in dragged HTML). Downloads run in the background. The app does not share the browser's login session. If a site supplies a protected or browser-only image address, save the image first and drag the saved file into the app. Import one image per drop, up to 20 MB and 20 megapixels. Jonas has confirmed that dragging an image directly from Tradera works.

## Editing with the toolbar

The toolbar uses icon buttons with tooltips. **Text** adds a box on the label with keyboard focus, so you can type immediately. Use Return for a new line; Ctrl+Return or Command+Return finishes editing. **QR Code** and **Barcode** add an object and focus its content field; Return finishes. Clicking elsewhere also finishes valid input. Escape cancels a newly added object. Invalid code content stays in the editor until corrected or cancelled.

Select an object to reveal four corner handles. Drag a handle to resize while keeping the opposite corner fixed. Images, QR codes and text preserve their proportions; text font size scales with the box. Barcode width and height can change independently. A drag that makes a generated code too small retains its last valid size. Handles appear only in the editor, never in preview, PNG export or printing.

The truck button offers **Postnord**, **DHL**, **Bring**, **DSV** and **Instabox**. Choosing a carrier adds its name as a text heading that can be moved, resized or edited like other text.

The **Print** button and Command+P send one copy immediately. For more than one copy, use **Printer → Print copies…**. Buttons are disabled while a job is being sent. No print is triggered by editing or opening a document.

## Repository layout

- `src/vretti_printer/`: label editor, rendering, TSPL encoding and USB transport
- `tests/`: offline model, protocol, transport and rendering tests
- `tools/`: original standalone USB experiments; `print_test.py` and `print_bitmap.py` send a print job immediately when run
- `docs/hardware.md`: hardware observations and assumptions

## Development

From the cloned source directory:

```sh
python3.14 -m venv .venv314
source .venv314/bin/activate
python -m pip install -e '.[dev]'
QT_QPA_PLATFORM=offscreen python -m pytest -q
```

CI runs the offline tests on macOS, builds wheel/source distributions and smoke-tests each in a fresh virtual environment. Tests mock USB and do not send print jobs. See [the release procedure](docs/releasing.md) for package validation.

Run the offline core tests even without third-party dependencies:

```sh
PYTHONPATH=src python3.14 -m unittest discover -s tests -v
```

A prepared label is available at `labels/hardware-test.json`, with a [single-label hardware test procedure](docs/hardware-test.md). Printing requires explicit approval.

See [PROJECT.md](PROJECT.md) for scope and roadmap and [hardware notes](docs/hardware.md) for observed and assumed printer behavior.

## Known limitations

- USB only; no Bluetooth, AirPrint, CUPS integration, or Windows support.
- The first integrated physical print succeeded. USB transmission status alone is not an acknowledgment of a completed physical print.
- QR scanning and Swedish characters are confirmed on the physical label; the calibration frame looks correct visually. Exact physical scale, Code 128 scanning and software size limits still need validation.
- Code 128 uses bars without human-readable text. Add a separate text element if needed.
- Text is rendered with Arial when available. Formatting is currently limited to content, size and position.
- No undo/redo, alignment guides, rotation, template variables, native macOS app bundle or notarization yet.

## License and support

Released under the [MIT License](LICENSE).

If you find the project useful, you can [buy Jonas a coffee](https://buymeacoffee.com/jonasbjork).
