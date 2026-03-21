"""
tex_converter/texture_classifier.py

Infers a TextureRole from a texture filename by inspecting the last
meaningful token before any UDIM / frame number suffix.

Examples
--------
Urgot_DiffBody.1001.tif       → COLOR
Urgot_SSSBodyRadius01.1001.tif → COLOR
Urgot_NormalBody.1001.tif     → DATA
Urgot_RoughnessBody.1001.tif  → DATA
sky_HDRI.1001.exr              → HDRI
Urgot_EmitBody.1001.tif       → COLOR
"""

from __future__ import annotations

import re
from pathlib import Path

from converter import TextureRole


# ---------------------------------------------------------------------------
# Keyword → role table  (checked in order; first match wins)
# ---------------------------------------------------------------------------

_RULES: list[tuple[re.Pattern, TextureRole]] = [
    # HDRI / environment
    (re.compile(r"hdri|hdr|env|light|dome|skydome|ibl", re.I), TextureRole.HDRI),

    # Data / non-color
    (re.compile(
        r"norm|nrm|nml|bump|disp|displace|height|"
        r"rough|rgh|metal|mtl|metallic|"
        r"ao|ambient|occlusion|cavity|"
        r"mask|msk|id|alpha|opacity|translucency|"
        r"spec|specular|gloss|glossiness|"
        r"thickness|curvature|flow|fuzz|aniso|"
        r"transmission|ior|"
        r"rgbmix",
        re.I,
    ), TextureRole.DATA),

    # Color / albedo
    (re.compile(
        r"diff|diffuse|albedo|alb|color|col|colour|"
        r"base|basecolor|basecol|"
        r"sss|scatter|radius|"
        r"emit|emissive|emission|incandescence|"
        r"tint|sheen|coat",
        re.I,
    ), TextureRole.COLOR),
]


# ---------------------------------------------------------------------------
# Token extraction
# ---------------------------------------------------------------------------

# UDIM tiles: 1001–1099  /  frame numbers: 3-5 digit sequences
_NUMERIC = re.compile(r"^10[0-9]{2}$|^\d{3,5}$")


def _meaningful_tokens(stem: str) -> list[str]:
    """
    Split stem on [_. -], drop numeric/UDIM tokens, return remaining tokens
    in reverse order (last token first — most specific).

    'Urgot_DiffBody.1001'  →  ['DiffBody', 'Urgot']
    'sky_env_light.0042'   →  ['light', 'env', 'sky']
    """
    raw = re.split(r"[_.\- ]+", stem)
    tokens = [t for t in raw if t and not _NUMERIC.match(t)]
    return list(reversed(tokens))


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def group_key(path: Path) -> str:
    """
    Return the logical group name for a texture file — the base name with
    UDIM tiles and frame numbers stripped.

    'Urgot_DiffBody.1001.tif'      → 'Urgot_DiffBody'
    'Urgot_NormalBody.1002.exr'    → 'Urgot_NormalBody'
    'sky_HDRI_light.0042.exr'      → 'sky_HDRI_light'
    'diffuse.tif'                  → 'diffuse'
    """
    # Remove all numeric-only dot-separated tokens from the stem
    parts = path.stem.split(".")
    kept  = [p for p in parts if not _NUMERIC.match(p)]
    return ".".join(kept) if kept else path.stem


def classify(path: Path) -> TextureRole | None:
    """
    Return the inferred TextureRole for *path*, or None if unrecognised.
    None signals "use global default" — same as no override.
    """
    tokens = _meaningful_tokens(path.stem)
    if not tokens:
        return None

    for token in tokens:
        for pattern, role in _RULES:
            if pattern.search(token):
                return role

    return None


def classify_many(paths: list[Path]) -> dict[Path, TextureRole | None]:
    return {p: classify(p) for p in paths}