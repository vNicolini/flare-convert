"""
tex_converter/ocio_parser.py

Detects which known OCIO config is loaded and returns the exact colorspace
names for each TextureRole. Falls back to heuristic role-based lookup for
unknown configs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

@dataclass
class OcioColorspaces:
    """Resolved colorspace names for a specific config."""
    config_name:  str
    color:        str   # sRGB-encoded textures  (Color role)
    linear:       str   # scene-linear           (Linear / HDRI role)
    data:         str   # raw / no-op            (Data role)
    target:       str   # conversion destination (all non-data roles)


@dataclass
class OcioConfig:
    path:         str
    colorspaces:  OcioColorspaces | None = None
    error:        str = ""


# ---------------------------------------------------------------------------
# Known configs — exact names, no guessing
# ---------------------------------------------------------------------------

# Keyed by substrings found in the config's name or description field
_KNOWN: list[tuple[str, OcioColorspaces]] = [
    (
        "opendrt",     # OpenDRT / cg-config.ocio — must be before "aces"
        OcioColorspaces(
            config_name = "OpenDRT",
            color   = "srgb_encoding",
            linear  = "linear",
            data    = "non-colour data",
            target  = "linear",
        ),
    ),
    (
        "cg-config",   # ACES 1.3 CG config (v2.0 / v2.1)
        OcioColorspaces(
            config_name = "ACES 1.3 CG",
            color   = "sRGB - Texture",
            linear  = "Linear Rec.709 (sRGB)",
            data    = "Raw",
            target  = "ACEScg",
        ),
    ),
    (
        "aces",        # generic ACES fallback
        OcioColorspaces(
            config_name = "ACES",
            color   = "sRGB - Texture",
            linear  = "Linear Rec.709 (sRGB)",
            data    = "Raw",
            target  = "ACEScg",
        ),
    ),
]


# ---------------------------------------------------------------------------
# Role-based fallback (OCIO standard roles)
# ---------------------------------------------------------------------------

def _roles_from_yaml(text: str) -> dict[str, str]:
    """
    Minimal role extraction without a full YAML parse.
    Reads the `roles:` block line by line — robust enough for all standard configs.
    """
    roles: dict[str, str] = {}
    in_roles = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("roles:"):
            in_roles = True
            continue
        if in_roles:
            if stripped and not line.startswith(" ") and not line.startswith("\t"):
                break  # left the roles block
            if ":" in stripped and not stripped.startswith("#"):
                k, _, v = stripped.partition(":")
                roles[k.strip()] = v.strip()
    return roles


def _colorspaces_from_roles(roles: dict[str, str], path: str) -> OcioColorspaces:
    return OcioColorspaces(
        config_name = Path(path).stem,
        color  = roles.get("texture_paint") or roles.get("color_picking") or "sRGB - Texture",
        linear = roles.get("scene_linear")  or roles.get("rendering")     or "linear",
        data   = roles.get("data")          or "Raw",
        target = roles.get("scene_linear")  or roles.get("rendering")     or "ACEScg",
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def parse_ocio_config(path: str) -> OcioConfig:
    cfg = OcioConfig(path=path)
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace").lower()
    except Exception as e:
        cfg.error = f"Cannot read config: {e}"
        return cfg

    # Include the filename itself in the search text so e.g. "cg-config.ocio"
    # can be matched even if the body doesn't contain the keyword
    search = Path(path).name.lower() + "\n" + text

    # 1. Match against known configs — ORDER MATTERS: most specific first
    for keyword, cs in _KNOWN:
        if keyword in search:
            cfg.colorspaces = cs
            return cfg

    # 2. Unknown config — extract from OCIO roles block
    try:
        text_orig = Path(path).read_text(encoding="utf-8", errors="replace")
        roles = _roles_from_yaml(text_orig)
        if roles:
            cfg.colorspaces = _colorspaces_from_roles(roles, path)
        else:
            cfg.error = "Could not detect config type or extract roles."
    except Exception as e:
        cfg.error = f"Role extraction failed: {e}"

    return cfg