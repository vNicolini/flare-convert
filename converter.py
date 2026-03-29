"""
tex_converter/converter.py
Core conversion logic — wraps maketx (standard OIIO / Arnold / RenderMan 27+).
Designed to run inside a Rez context where the binary is on PATH.

RenderMan 27+ ships `rmanmaketx` and `rmanoiiotool` — both are OIIO-compatible,
so the old txmake / .tex workflow is no longer needed.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Callable


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class TextureRole(str, Enum):
    """Semantic intent — drives maketx flags independently of colorspace names."""
    COLOR    = "Color"        # gamma-encoded texture (sRGB, etc.)
    LINEAR   = "Linear"       # scene-linear (ACEScg, lin_srgb, …)
    HDRI     = "HDRI"         # lat-long environment map
    DATA     = "Data"         # normals, roughness, masks — no color transform
    PASSTHRU = "Pass-through" # already in target space, just mip-map


@dataclass
class ConversionJob:
    input_path:     Path
    output_path:    Path
    role:           TextureRole
    src_colorspace: str       # resolved from OCIO config
    dst_colorspace: str       # resolved from OCIO config
    threads:        int = 4
    ocio:           str = ""  # path to .ocio; empty → use $OCIO


# ---------------------------------------------------------------------------
# Binary resolution
# ---------------------------------------------------------------------------

# Preference order: RenderMan 27+ ships rmanmaketx; plain maketx for Arnold/OIIO
_MAKETX_CANDIDATES = ["rmanmaketx", "maketx"]


def resolve_maketx() -> str | None:
    """Return the first maketx-compatible binary found on PATH, or None."""
    for name in _MAKETX_CANDIDATES:
        if shutil.which(name):
            return name
    return None


def maketx_available() -> bool:
    return resolve_maketx() is not None


# ---------------------------------------------------------------------------
# Command builder
# ---------------------------------------------------------------------------

def _build_cmd(job: ConversionJob) -> list[str]:
    binary = resolve_maketx() or "maketx"
    cmd = [
        binary, "-v", "-u",
        "--threads", str(job.threads),
        "--format", "exr",
        "--fixnan", "box3",
        "--constant-color-detect",
        "--monochrome-detect",
        "--opaque-detect",
        "--unpremult",
        "--oiio",
    ]

    if job.role == TextureRole.HDRI:
        cmd += ["--envlatl", "-d", "float", "--nchannels", "3"]
        cmd.remove("--monochrome-detect")

    if job.role in (TextureRole.DATA, TextureRole.PASSTHRU):
        ocio = job.ocio or os.environ.get("OCIO", "")
        if ocio:
            cmd += ["--colorconfig", ocio]
    else:
        if job.src_colorspace and job.dst_colorspace:
            cmd += ["--colorconvert", job.src_colorspace, job.dst_colorspace]

    cmd += [str(job.input_path), "-o", str(job.output_path)]
    return cmd


# ---------------------------------------------------------------------------
# Output path helper
# ---------------------------------------------------------------------------

def output_path_for(input_path: Path, out_dir: str | None = None, keep_parent: bool = True) -> Path:
    if out_dir is None:
        base = input_path.parent.parent / "TX"
    else:
        p = Path(out_dir)
        if p.is_absolute():
            base = p
        else:
            # Resolve relative to input's parent without touching the filesystem
            base = Path(os.path.normpath(input_path.parent / p))
    if keep_parent:
        return base / input_path.parent.name / (input_path.stem + ".tx")
    return base / (input_path.stem + ".tx")


# ---------------------------------------------------------------------------
# Single-file conversion (blocking — run in a worker thread)
# ---------------------------------------------------------------------------

def convert_file(
    job: ConversionJob,
    log_cb: Callable[[str], None] | None = None,
) -> int:
    cmd = _build_cmd(job)
    if log_cb:
        log_cb(f"[CMD] {' '.join(cmd)}\n")

    if not job.output_path.suffix:
        if log_cb:
            log_cb(f"[ERROR] Output path has no extension — aborting to protect directory: {job.output_path}\n")
        return 1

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
        if log_cb:
            log_cb(f"[ERROR] Executable not found: {cmd[0]}\n")
        return 1