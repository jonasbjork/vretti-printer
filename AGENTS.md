# Project instructions

- Discuss work with Jonas in Swedish. Keep all project code, identifiers, comments, documentation, UI strings, error messages, tests and commit messages in English.
- Target macOS and the Vretti 420B (USB only). Do not add Bluetooth or depend on a vendor printer driver.
- Preserve separation between label data, raster rendering, TSPL encoding, USB transport and UI.
- Prefer reproducible offline unit tests; do not send data to a physical printer unless the user explicitly requests a print.
- Document unverified hardware assumptions. Never claim a hardware test passed unless it actually did.

- Use Python 3.14 and the repository's `.venv314`; keep the existing Python 3.15 `.venv` intact.
- Work in `/Users/jonas/git/vretti-printer`. The Documents copy is the original MVP reference, not the active checkout.
- Preserve the original `tools/` hardware experiments. Some scripts print immediately on execution; review them as source unless a print is explicitly approved.
- Hardware baseline: Vretti 420B / 4BARCODE 4B-2054L, USB VID `0x2d84`, PID `0x71a9`, TSPL, default media 101.6 × 152.4 mm.
- Run `.venv314/bin/python -m pytest` for offline validation. Mock USB in automated tests.
- Keep physical print approval separate from USB detection and preview. Never automatically retry a failed or partial job.

- Alpha releases use Python 3.14 package distributions. Follow `docs/releasing.md`; keep private labels in `.local/` and never include them in Git or release artifacts.
