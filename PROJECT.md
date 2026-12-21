# Project: Vretti Printer

## Goal and alpha scope

A macOS label designer that prints directly to the Vretti 420B over USB, without proprietary printer software or Bluetooth.

The first release candidate is **0.1.0a1**, Git tag **v0.1.0-alpha.1**, under the MIT license. It is installed as a Python 3.14 package. Standalone app bundling, signing and notarization are future work.

## Hardware baseline

- Vretti 420B; USB identity 4BARCODE 4B-2054L
- VID `0x2d84`, PID `0x71a9`
- TSPL bitmap jobs, printer-class interface, bulk OUT endpoint
- Default media: 101.6 × 152.4 mm, gap 3 mm
- Initial dot conversion: 8 dots/mm

## Architecture

| Layer | Module | Responsibility |
| --- | --- | --- |
| Document | model.py | Label dimensions, elements, validation and versioned JSON |
| Rendering | render.py | Pillow raster, Unicode text, images, QR codes and Code 128 |
| Protocol | tspl.py | Binary TSPL bitmap jobs and white byte-alignment padding |
| Transport | usb_transport.py | USB discovery, claim, single write, release and disposal |
| Image import | image_drop.py | Drag payloads, local/embedded images and asynchronous HTTP downloads |
| Canvas objects | editor_items.py | Selection, movement, resize handles and live item rasters |
| Direct editing | inline_edit.py | Text and code entry on the canvas |
| Desktop | app.py, toolbar_icons.py | Document workflow, icon toolbar, carrier headings, preview and explicit printing |

Rendering and TSPL encoding do not depend on USB. The transport does not know about label design. Selection decorations never enter print or PNG output.

## Completed

- [x] Integrate the original MVP into the active Git repository
- [x] Preserve original standalone hardware experiments in `tools/`
- [x] Portable JSON documents with embedded PNG images
- [x] Unicode text, images, QR codes and Code 128 rendering
- [x] Preview, PNG export and direct USB printing
- [x] Browser/Finder image drops; Tradera workflow confirmed by Jonas
- [x] Four corner resize handles with opposite-corner anchoring
- [x] Proportional image/QR/text scaling and independent barcode dimensions
- [x] Icon toolbar and direct text/code entry with keyboard focus
- [x] Carrier headings: Postnord, DHL, Bring, DSV and Instabox
- [x] One-click single-copy printing and separate multiple-copy action
- [x] Automated offline tests with mocked USB
- [x] First physical print, Swedish characters and QR scanning confirmed by Jonas
- [x] Native text editing and corner dragging checked visually
- [x] Carrier menu and heading insertion confirmed by Jonas

## Verification record

The original standalone text and 560 × 280 bitmap experiments proved the USB/TSPL baseline. The integrated application then sent one explicitly approved single-label job. Jonas confirmed that the print worked, the QR code scans, ÅÄÖ is correct and the calibration frame looks correct visually. Exact frame measurements and Code 128 scan results have not been independently recorded.

The owner confirmed Tradera image dragging and the native carrier menu. Automated tests cover model validation, raster bit order/padding, USB interface lifecycle and transfer failures, image MIME variants/download failures, resizing, direct entry, keyboard shortcuts and print-button behavior. No physical print is performed by tests.

Shared label fixtures contain synthetic data. Personal labels and snapshots are kept in `.local/`, which is ignored by Git. The README screenshot supplied by Jonas is stored in `docs/images/vretti-printer.png`.

## Alpha release preparation

- [x] MIT license selected by Jonas
- [x] Alpha version and Python 3.14 package metadata
- [x] Portable wheel/source installation instructions
- [x] Changelog and alpha release notes
- [x] macOS CI for tests, build, metadata and fresh-install smoke tests
- [x] Build and validate final wheel and source distribution
- [x] Verify fresh wheel/source installations outside the checkout
The local release checks passed: 86 offline tests, wheel/source builds, Twine metadata checks, archive inspection and two fresh-install smoke tests. GitHub [Actions](https://github.com/jonasbjork/vretti-printer/actions) records remote CI results, and [Releases](https://github.com/jonasbjork/vretti-printer/releases) records publication status.

## Remaining validation

- [ ] Measure the printed calibration frame precisely
- [ ] Verify physical Code 128 scanning with a compatible reader
- [ ] Independently verify Intel Mac hardware behavior
- [ ] Validate maximum printable width and media limits

## Next milestones

- [ ] Undo/redo and duplication
- [ ] Snapping and alignment
- [ ] Font selection and rotation
- [ ] Label templates
- [ ] Continuous USB hotplug monitoring
- [ ] Standalone macOS app bundle, signing and notarization

## Language

Collaboration with Jonas is in Swedish. Source code, documentation, UI strings, tests and commit messages are in English.
