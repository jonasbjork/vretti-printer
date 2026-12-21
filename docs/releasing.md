# Releasing the Python alpha

## Scope

The alpha ships a wheel and source distribution for Python 3.14 on macOS. Standalone `.app` packaging, signing and notarization are separate future work.

## Prepare

1. Update `pyproject.toml`, CHANGELOG.md, the installed-package smoke test's expected version, and the release notes.
2. Confirm that shared test labels contain only synthetic data. Keep personal shipping labels in `.local/`, which is ignored by Git.
3. Run offline tests with `QT_QPA_PLATFORM=offscreen python -m pytest -q` and `python -m pip check`.
4. Check the native GUI, carrier menu, image import, direct entry and corner resizing. Automated checks must mock USB. Obtain explicit approval for each physical print test.
5. Document unverified hardware behavior in release notes.

## Build and validate

Use a separate build environment:

```sh
python3.14 -m venv .venv-build
.venv-build/bin/python -m pip install build twine
.venv-build/bin/python -m build
.venv-build/bin/python -m twine check dist/*
```

Use a clean `dist/` or a new output directory when changing the version, to avoid mixing release artifacts.

For each artifact, create a fresh virtual environment, install that artifact with its dependencies, and run `scripts/smoke_installed.py` from outside the checkout. The script verifies package metadata, GUI construction, rendering and TSPL construction with mocked USB. Run it using the fresh environment's Python, not the development Python.

Example for the first alpha, using absolute paths as needed:

```sh
python3.14 -m venv /tmp/vretti-wheel-smoke
/tmp/vretti-wheel-smoke/bin/python -m pip install dist/vretti_printer-0.1.0a1-py3-none-any.whl
```

Change directory outside the checkout, then run the smoke script by its absolute path. Repeat in another new environment with `dist/vretti_printer-0.1.0a1.tar.gz`. Inspect both archives to ensure no `.local/`, virtual environments or personal labels are included. CI performs equivalent installation checks and uploads distributions as build artifacts.

## Publish

1. Review the diff, stage intended project files, commit and create the annotated tag `v0.1.0-alpha.1` for package version `0.1.0a1`.
2. Push the reviewed commit and tag when publication is authorized, and wait for CI to pass.
3. Create a GitHub prerelease using `docs/releases/0.1.0a1.md` as its body and attach the validated wheel and source distribution.
4. Verify the release links and downloadable assets. Do not mark the alpha as a stable release or claim independent hardware checks that have not occurred.

No PyPI publication or release upload happens automatically in CI.
