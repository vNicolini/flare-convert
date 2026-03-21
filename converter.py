"""
tex_converter/converter.py
Core conversion logic — wraps maketx (Arnold/OIIO) and txmake (RenderMan).
Designed to run inside a Rez context where these tools are on PATH.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable


# ---------------------------------------------------------------------------
# Enums / data
# ---------------------------------------------------------------------------

class Tool(str, Enum):
    MAKETX  = "maketx"   # Arnold / OIIO  → .tx
    TXMAKE  = "txmake"   # RenderMan      → .tex


class ColorMode(str, Enum):
    SRGB_TEXTURE = "sRGB Texture"
    SRGB_LINEAR  = "sRGB Linear"
    ACES         = "ACEScg (no convert)"
    HDRI         = "HDRI (lat-long)"
    SCALAR       = "Scalar / Data"


# Map (Tool, ColorMode) → CLI argument list builder
# Each builder receives a ConversionJob and returns the full argv list.
_COLORSPACE = {
    ColorMode.SRGB_TEXTURE: ("srgb_texture", "ACEScg"),
    ColorMode.SRGB_LINEAR:  ("lin_srgb",     "ACEScg"),
    ColorMode.ACES:         (None,            None),
    ColorMode.HDRI:         ("lin_srgb",      "ACEScg"),
    ColorMode.SCALAR:       ("data",          None),
}

# txmake colorspace labels (old-style ACES config names)
_TXMAKE_OCIO = {
    ColorMode.SRGB_TEXTURE: ("Utility - sRGB - Texture", "ACES - ACEScg"),
    ColorMode.SRGB_LINEAR:  ("Utility - Linear - sRGB",  "ACES - ACEScg"),
    ColorMode.ACES:         (None,                        None),
    ColorMode.HDRI:         ("Utility - Linear - sRGB",  "ACES - ACEScg"),
    ColorMode.SCALAR:       ("Utility - Raw",             "ACES - ACEScg"),
}


@dataclass
class ConversionJob:
    input_path:  Path
    output_path: Path
    tool:        Tool
    color_mode:  ColorMode
    threads:     int  = 4
    ocio:        str  = ""   # path or env var value; empty → use $OCIO


# ---------------------------------------------------------------------------
# Command builders
# ---------------------------------------------------------------------------

def _build_maketx(job: ConversionJob) -> list[str]:
    src, tgt = _COLORSPACE[job.color_mode]
    cmd = [
        "maketx", "-v", "-u",
        "--threads", str(job.threads),
        "--format", "exr",
        "--fixnan", "box3",
        "--constant-color-detect",
        "--monochrome-detect",
        "--opaque-detect",
        "--unpremult",
        "--oiio",
    ]

    if job.color_mode == ColorMode.HDRI:
        cmd += ["--envlatl", "-d", "float", "--nchannels", "3"]
        # remove --monochrome-detect (not meaningful for HDRIs)
        cmd.remove("--monochrome-detect")

    if src and tgt:
        cmd += ["--colorconvert", src, tgt]
    else:
        # ACES / scalar pass-through: reference OCIO config so metadata is written
        ocio = job.ocio or os.environ.get("OCIO", "")
        if ocio:
            cmd += ["--colorconfig", ocio]

    cmd += [str(job.input_path), "-o", str(job.output_path)]
    return cmd


def _build_txmake(job: ConversionJob) -> list[str]:
    txmake_bin = shutil.which("txmake") or "txmake"
    ocio = job.ocio or os.environ.get("OCIO", "")
    src, tgt = _TXMAKE_OCIO[job.color_mode]

    cmd = [
        txmake_bin,
        "-verbose",
        f"-t:{job.threads}",
        "-format", "pixar",
    ]

    if job.color_mode == ColorMode.HDRI:
        cmd += ["-envlatl", "-float"]
    elif job.color_mode == ColorMode.SCALAR:
        cmd += ["-float"]
    else:
        cmd += ["-mode", "periodic"]

    if ocio:
        cmd += ["-ocioconfig", ocio]

    if src and tgt:
        cmd += ["-ocioconvert", src, tgt]

    out = str(job.output_path)
    cmd += [str(job.input_path), out]
    return cmd


_BUILDERS = {
    Tool.MAKETX: _build_maketx,
    Tool.TXMAKE: _build_txmake,
}


# ---------------------------------------------------------------------------
# Output path helper
# ---------------------------------------------------------------------------

def output_path_for(input_path: Path, tool: Tool, out_dir: Path | None = None) -> Path:
    ext  = ".tx" if tool == Tool.MAKETX else ".tex"
    stem = input_path.stem
    base = out_dir if out_dir else input_path.parent.parent / "TX"
    return base / (stem + ext)


# ---------------------------------------------------------------------------
# Single-file conversion (blocking — run in a worker thread)
# ---------------------------------------------------------------------------

def convert_file(
    job: ConversionJob,
    log_cb: Callable[[str], None] | None = None,
) -> int:
    """
    Run the conversion for *job*.
    Streams stdout/stderr line-by-line to log_cb.
    Returns the process returncode.
    """
    cmd = _BUILDERS[job.tool](job)
    if log_cb:
        log_cb(f"[CMD] {' '.join(cmd)}\n")

    job.output_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            env=os.environ.copy(),
        )
        for line in proc.stdout:
            if log_cb:
                log_cb(line)
        proc.wait()
        return proc.returncode
    except FileNotFoundError:
        msg = f"[ERROR] Executable not found: {cmd[0]}\n"
        if log_cb:
            log_cb(msg)
        return 1


# ---------------------------------------------------------------------------
# Tool availability check
# ---------------------------------------------------------------------------

def tool_available(tool: Tool | str) -> bool:
    name = tool.value if isinstance(tool, Tool) else tool
    return shutil.which(name) is not None