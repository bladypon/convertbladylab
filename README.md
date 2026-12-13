# Image ⇄ ICO Converter (Windows 11)

- <img width="612" height="731" alt="pic2" src="https://github.com/user-attachments/assets/354f4865-2282-47f0-a555-9fa3be2a625d" />

A lightweight desktop GUI utility written in Python with `tkinter` and `Pillow` for batch-converting images to and from Windows `.ico` files as well as common raster formats.

## Features

- **Bidirectional format support:**
  - **Input:** `JPG`, `JPEG`, `PNG`, `BMP`, `GIF`, `WEBP`, `TIF`, `TIFF`, `ICO`
  - **Output:** `ICO`, `PNG`, `JPG`, `BMP`, `GIF`, `WEBP`, `TIFF`
- **Multi-resolution `.ico` generation:** Automatically fits images into a transparent `256×256` square canvas without distortion and exports selected icon sizes (`16×16`, `24×24`, `32×32`, `48×48`, `64×64`, `128×128`, `256×256`).
- **Raster resizing and export options:**
  - Keep original dimensions, set custom width/height in pixels (with optional aspect ratio lock), or scale by percentage (`1%`–`1000%`).
  - Set custom `DPI` for `PNG`, `JPEG`, `TIFF`, and `BMP` outputs.
  - Configure `JPG` and `WEBP` quality (`1`–`100`), automatically compositing transparent pixels onto a solid white background when saving as `JPEG`.
- **Safe file naming:** Appends `_1`, `_2`, etc. when an output file with the same name already exists so existing files are never overwritten.
- **Non-blocking batch processing:** Runs conversions in a background thread with a progress bar and live log output.
- **HiDPI awareness:** Enables per-process DPI awareness on Windows so UI text and controls render sharply.

## Requirements

- **OS:** Windows 11 (or Windows with `tkinter` / `ttk` support)
- **Python:** Python 3.9+
- **Dependencies:** `Pillow`

Install the required library:

```bash
pip install pillow
```

Install the required dependencies:

```bash
pip install -r requirements.txt
```

Run the application:

```bash
python convertbladylab.py
```

## Licencja
Projekt udostępniany na licencji MIT.



