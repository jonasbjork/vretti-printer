# Changelog

## 0.1.0a1 — 2026-12-21

First public alpha for macOS, installed as a Python 3.14 package.

### Added

- Graphical label editing with custom dimensions, draggable objects and corner resize handles.
- Unicode text, embedded images, QR codes and Code 128 rendering.
- Image drops from Finder and browsers, including a confirmed Tradera workflow.
- Icon toolbar with direct text/code entry and carrier headings for Postnord, DHL, Bring, DSV and Instabox.
- Portable JSON label documents, monochrome preview and PNG export.
- Direct USB/TSPL bitmap printing for the Vretti 420B (`0x2d84:0x71a9`).
- Immediate single-copy Print button and a separate multiple-copy menu action.
- Offline tests, macOS CI, wheel/source distribution builds and installed-package smoke tests.
- MIT license and a funding link.

### Validation and limitations

- Physical USB printing, Swedish characters and QR scanning confirmed by the printer owner.
- Carrier menu, native text editing and corner dragging confirmed on macOS.
- Calibration frame looks correct visually; exact measurements are pending.
- Code 128 rendering is available, but physical scan readability has not been verified.
- No standalone macOS app bundle, signing, notarization, undo/redo, alignment guides or rotation.
- USB detection runs at startup or through the Check USB connection menu action; continuous hotplug monitoring is not implemented.
- A successful USB transfer does not confirm that a label physically printed. Failed or partial jobs are never automatically retried.
