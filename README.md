# flare-convert

TX/TEX texture converter for OpenColorIO-powered workflows.

Designed to convert various image formats into RenderMan 27+ OpenEXR textures (.tx files) or standard OpenEXR textures (`.exr`) using OCIO color management via `maketx`/`rmanmaketx` binaries.

## Overview

The flare-convert project provides a GUI tool for converting source images to high‑quality, production‑ready texture formats. It integrates with Rez environments and OpenColorIO to support professional VFX and CGI workflows.

### What it does:
- Converts input textures (EXR, PNG, JPEG, etc.) to OpenEXR (`.exr`) or RenderMan `.tx` files via `maketx`/`rmanmaketx`
- Applies color transformations using OCIO config (.ocio) files
- Preserves texture metadata like alpha channels, mipmaps, and data windows
- Runs within Rez packages for reproducible environments

## Quick Start

### Prerequisites:
- Rez available with OpenImageIO / RenderMan software package installed:
  ```bash
  rez-env openimageio_software -- python main.py
  ```
- OCIO config file (.ocio) set in environment: `export OCIO=/path/to/config.ocio`

### Launch:
Open the converter UI with your Rez context activated:
```bash
rez env openimageio_software -- python main.py
rez env openimageio_software opendrt_ocio -- python main.py
rez env openimageio_software aces_ocio -- python main.py
```

The GUI will show environment warnings if prerequisites aren't met, but you can still use the tool.

## Features

### Core Functionality:
- **File Conversion** — Batch convert images to `.exr` (default) or RenderMan `.tx`
- **Color Management** — Apply OCIO transforms for ACES2065‑1, Rec.709, sRGB, etc.
- **Texture Roles** — Support Color, Linear, HDRI, Data, and Pass-through textures
- **OCIO Config Override** — Per-file config path via `.ocio` dropdown

### UI Features:
- Drag‑and‑drop file selection
- Conversion queue with progress display
- Console output showing maketx execution
- Environment sanity checks (Rez context, OCIO, maketx availability)

## Technical Details

### Architecture:
- Built on Qt6/PySide6 for cross‑platform UI
- Uses OpenImageIO’s `maketx` / RenderMan 27+ `rmanmaketx` binaries
- Modular design with ConverterJob dataclass defining conversion parameters

### Texture Roles:
```
Color    — gamma-encoded textures (sRGB, REC.709)
Linear   — scene‑linear textures (ACEScg, linear_srgb) 
HDRI     — lat‑long environment maps
DATA     — normals/roughness/masks (no color transform)
PASSTHRU — already in target space (just mipmap)
```

### Build Command Options:
- `--threads` — Parallel compilation threads
- `--format exr` — Output EXR format (RenderMan uses `.tx`)  
- `--colorconvert src dst` — Apply OCIO color transform
- `--colorconfig /path/to/.ocio` — Override global OCIO config per job

## Configuration

### Environment Variables:
- `REZ_USED_RESOLVE` — Validated when inside Rez context
- `OCIO` — Default .ocio path (can be overridden per file)

### Output Paths:\nDefault structure: `input/` → `TX/subfolder/input.tx`
Override with `--output-dir`, and disable subfolders with `--no-parent-subdir`

## GUI Usage

1. **Launch** – Run as described above
2. **Drop Files** — Drag images onto the main window
3. **Set Options**:
   - Texture role dropdown (affects processing flags)
   - Role‑specific settings (HDRI gets `--envlatl`, DATA uses OCIO)
4. **Config Override** — Click `.ocio` to load alternative config
5. **Convert** — Queue files and watch progress in the console log
6. **Output** — Check converted files in `TX/` or selected output directory

## Files Included

| File | Purpose |
|------|---------|
| `main.py` | Entry point GUI application with environment validation |
| `converter.py` | Core conversion logic — wraps maketx/rmanmaketx commands |
| `ui.py` | UI components and layout defined in Qt Designer (".py") version |

## License and Support

MIT License. Designed for VFX pipelines but usable in any context requiring texture conversion with OCIO.
