# Single-label hardware test

## Prepared artifacts

- Document: `labels/hardware-test.json`
- Raster: `labels/hardware-test.png`
- Media: 101.6 × 152.4 mm (4 × 6 inches), gap 3 mm
- Raster dimensions: 813 × 1219 dots, 102 bytes per row including white padding
- One-copy TSPL job: 124,430 bytes
- Content: Unicode text, embedded calibration image, QR code and Code 128 barcode

## Before printing

1. Connect the Vretti 420B via USB, load the specified media, and check that it is ready.
2. Launch `.venv314/bin/vretti-printer` from the repository.
3. Open `labels/hardware-test.json` and inspect Preview. USB detection alone does not confirm that the interface can be claimed.
4. Obtain Jonas's explicit approval to send this specific label once. No test script or document loading action sends a print job.

## Approved print

1. Close Preview and click Print once. The Print toolbar button sends exactly one copy immediately. The separate Printer > Print copies… action allows a copy count when needed.
2. Wait for the transfer result. Record the exact error if one appears. A sent job is not confirmation of a completed physical print.
3. Do not retry a timeout or partial transfer automatically. Check the printer and ask before any additional print.

## Inspect with Jonas

- Exactly one label is produced, with upright content and no unwanted extra feed.
- Black text appears on white, without an inverted background.
- `ÅÄÖ åäö` is legible and matches the preview.
- The calibration image's outer frame measures approximately 50 × 20 mm. Record measured dimensions.
- The QR code scans as `VRETTI-420B-TEST`.
- Code 128 scans as `VRETTI420B`.
- No content is clipped or shifted unexpectedly. Record the direction and approximate amount of any offset.

## Result

One copy was explicitly approved and sent from the native GUI on 2026-12-21. The application reported "Print job sent to USB printer". Jonas confirmed that the physical print worked. Jonas confirmed QR scanning and correct ÅÄÖ rendering, and reports that the frame looks correct. Exact frame dimensions have not been measured. Code 128 scanning was not attempted because no compatible reader/app is available; no retry or additional copy was sent. Record the date, number of labels, printer status, measured frame size, orientation, polarity and scan results in PROJECT.md after the test. Do not mark the physical print milestone complete based on a USB write result alone.
