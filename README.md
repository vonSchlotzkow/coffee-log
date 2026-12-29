# CoffeeLog

Cross-platform personal coffee tasting journal built with [Flet](https://flet.dev) (Python).

Records coffees and distinct home or café tasting occasions with preparation context, categorized flavour descriptors (from the bundled v1 `FlavourWheel.yaml`), a 1–5 rating, free-text impressions, an optional single photo stored locally, and a user-selected place label (no GPS permissions required).

## Setup

Requires Python 3.10+ and [`uv`](https://docs.astral.sh/uv/) (or `pip`).

```bash
uv sync
```

## Run (Desktop Development Loop)

```bash
uv run flet run src/coffeelog/main.py
```

Data is stored locally in the app data directory (`coffeelog.db` and `photos/`). Set `FLET_APP_STORAGE_DATA` to override the storage location during development.

## Run Tests

```bash
uv run pytest
```

## Packaging (`flet build`)

Build standalone native packages with Flet:

```bash
# macOS / Linux / Windows desktop
uv run flet build macos
uv run flet build linux
uv run flet build windows

# Mobile (requires Xcode for iOS or Android SDK/Java for Android)
uv run flet build apk --permissions photo_library
uv run flet build ipa --permissions photo_library
```

Do not request `location` permission; place labels are entered or selected manually.

## Repository Notes

- `FlavourWheel.yaml` is the source taxonomy (9 categories x 6 descriptors, bundled into `src/coffeelog/assets/FlavourWheel.yaml` for packaged builds).
- `plot_flavourwheel.py` and `requirements.txt` remain standalone and are not pulled into the Flet app package.

## Flavour Wheel References

Flavour wheel in high resolution found at:
- [scanews](https://www.scanews.coffee/wp-content/uploads/2016/01/SCAA_FlavorWheel.01.18.15.jpg)
- [notbadcoffee](https://notbadcoffee.com/flavor-wheel-en/)
