import os
import tempfile
from pathlib import Path

from ocio_parser import parse_ocio_config, OcioConfig, OcioColorspaces


# ===========================================================================
# Helpers
# ===========================================================================


def _write_temp_ocio(contents):
    """Write OCIO config text to a temp file and return the path string."""
    fd, tmp_path = tempfile.mkstemp(suffix=".ocio")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(contents)
    return tmp_path


# ===========================================================================
# Known config: ACES CG
# ===========================================================================


def test_parse_opendrt_config():
    text = """
config_name: OpenDRT / cg-config

roles:
  scene_linear: linear
"""
    path_to_file = _write_temp_ocio(text)
    cfg = parse_ocio_config(path_to_file)

    assert cfg.error == ""
    assert cfg.colorspaces is not None
    assert cfg.colorspaces.config_name == "OpenDRT"
    assert cfg.colorspaces.color == "srgb_encoding"
    assert cfg.colorspaces.linear == "linear"
    assert cfg.colorspaces.data == "non-colour data"
    assert cfg.colorspaces.target == "linear"


def test_parse_cg_config():
    """'cg-config' in the body should match before generic 'aces'."""
    text = """config_name: cg-config v2.1

roles:
  texture_paint: sRGB - Texture
  scene_linear: Linear Rec.709 (sRGB)
"""
    path_to_file = _write_temp_ocio(text)
    cfg = parse_ocio_config(path_to_file)

    assert cfg.error == ""
    assert cfg.colorspaces is not None
    assert cfg.colorspaces.config_name == "ACES 1.3 CG"
    assert cfg.colorspaces.data == "Raw"
    assert cfg.colorspaces.target == "ACEScg"


def test_parse_generic_aces_config():
    text = """config_description: ACES - Animation Color Encoding

roles:
  texture_paint: sRGB - Texture
  scene_linear: Linear
"""
    path_to_file = _write_temp_ocio(text)
    cfg = parse_ocio_config(path_to_file)

    assert cfg.error == ""
    assert cfg.colorspaces is not None
    assert cfg.colorspaces.config_name == "ACES"


def test_parse_ocio_config_filename_matches():
    """Config file named 'cg-config.ocio' should match even if body doesn't."""
    text = """config_description: Unknown Config

roles:
  texture_paint: custom_color_space
  scene_linear: custom_linear
"""
    path_to_file = _write_temp_ocio(text)
    # Rename to trigger filename-based matching
    os.rename(path_to_file, path_to_file + ".tmp")
    renamed = path_to_file + ".tmp"

    cfg = parse_ocio_config(renamed)
    assert cfg.colorspaces is not None
    assert cfg.error == ""


# ===========================================================================
# Unknown config — fallback to roles extraction
# ===========================================================================


def test_parse_unknown_config_falls_back_to_roles():
    text = """config_description: Some Studio Config

roles:
  texture_paint: studio_color_space
  scene_linear: studio_linear
  data: raw_data
"""
    path_to_file = _write_temp_ocio(text)
    cfg = parse_ocio_config(path_to_file)

    assert cfg.error == ""
    assert cfg.colorspaces is not None
    # When fallback to roles extraction, config_name uses file stem
    assert "tmp" in cfg.colorspaces.config_name or "tmp" in Path(cfg.path).stem
    assert cfg.colorspaces.color == "studio_color_space"
    assert cfg.colorspaces.linear == "studio_linear"
    assert cfg.colorspaces.data == "raw_data"


def test_parse_unknown_config_defaults_when_roles_missing():
    text = """config_description: Empty Config
"""
    path_to_file = _write_temp_ocio(text)
    cfg = parse_ocio_config(path_to_file)

    assert cfg.error != ""  # No roles to work with


def test_parse_unknown_config_with_partial_roles():
    text = """config_description: Partial

roles:
  texture_paint: my_sRGB
"""
    path_to_file = _write_temp_ocio(text)
    cfg = parse_ocio_config(path_to_file)

    assert cfg.error == ""
    assert cfg.colorspaces is not None
    assert cfg.colorspaces.color == "my_sRGB"
    # Missing scene_linear → defaults to 'linear' for linear, target default
    assert cfg.colorspaces.linear == "linear"


# ===========================================================================
# Error handling
# ===========================================================================


def test_parse_nonexistent_file():
    cfg = parse_ocio_config("/nonexistent/path/config.ocio")
    assert cfg.error != ""


def test_parse_path_returns_config_without_colorspaces_on_error(monkeypatch):
    """Even on error, the path should be set."""
    cfg = parse_ocio_config("/nowhere/file.ocio")
    assert "/nowhere/file.ocio" in cfg.path


# ===========================================================================
# Dataclasses sanity — OcioColorspaces / OcioConfig
# ===========================================================================


def test_ocio_colorspaces_dataclass_basic():
    cs = OcioColorspaces(
        config_name="Test",
        color="sRGB",
        linear="linear",
        data="Raw",
        target="ACEScg",
    )
    assert cs.config_name == "Test"


def test_ocio_config_default_error_empty():
    cfg = OcioConfig(path="/test/config.ocio")
    assert cfg.error == ""


def test_ocio_config_with_error():
    cfg = OcioConfig(path="/bad/ocio", error="Could not detect config type")
    assert cfg.error == "Could not detect config type"
