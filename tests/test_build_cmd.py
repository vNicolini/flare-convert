import os
from pathlib import Path
from unittest.mock import patch

import pytest

from converter import (
    TextureRole,
    ConversionJob,
    _build_cmd,
)


def _make_job(**kwargs):
    defaults = {
        "input_path": Path("input.exr"),
        "output_path": Path("output.tx"),
        "role": TextureRole.COLOR,
        "src_colorspace": "lin_sRGB",
        "dst_colorspace": "ACEScg",
        "threads": 4,
        "ocio": "",
    }
    defaults.update(kwargs)
    return ConversionJob(**defaults)


@pytest.fixture()
def mock_maketx():
    with patch("converter.resolve_maketx", return_value="rmanmaketx"):
        yield


# ===========================================================================
# Basic command structure (always present)
# ===========================================================================


def test_build_cmd_includes_verbose_flag(mock_maketx):
    cmd = _build_cmd(_make_job())
    assert "-v" in cmd


def test_build_cmd_includes_unpremult_flag(mock_maketx):
    cmd = _build_cmd(_make_job())
    assert "--unpremult" in cmd


def test_build_cmd_includes_oiio_flag(mock_maketx):
    cmd = _build_cmd(_make_job())
    assert "--oiio" in cmd


def test_build_cmd_includes_format_exr(mock_maketx):
    cmd = _build_cmd(_make_job())
    assert "--format" in cmd
    exr_idx = cmd.index("--format")
    assert cmd[exr_idx + 1] == "exr"


def test_build_cmd_includes_fixnan(mock_maketx):
    cmd = _build_cmd(_make_job())
    assert "--fixnan" in cmd
    fixnan_idx = cmd.index("--fixnan")
    assert cmd[fixnan_idx + 1] == "box3"


def test_build_cmd_includes_constant_color_detect(mock_maketx):
    cmd = _build_cmd(_make_job())
    assert "--constant-color-detect" in cmd


def test_build_cmd_includes_monochrome_detect(mock_maketx):
    """COLOR role includes --monochrome-detect."""
    job = _make_job(role=TextureRole.COLOR)
    cmd = _build_cmd(job)
    assert "--monochrome-detect" in cmd


def test_build_cmd_includes_opaque_detect(mock_maketx):
    cmd = _build_cmd(_make_job())
    assert "--opaque-detect" in cmd


def test_build_cmd_includes_threads(mock_maketx):
    cmd = _build_cmd(_make_job())
    assert "--threads" in cmd
    threads_idx = cmd.index("--threads")
    assert cmd[threads_idx + 1] == "4"


def test_build_cmd_uses_custom_thread_count(mock_maketx):
    job = _make_job(threads=8)
    cmd = _build_cmd(job)
    threads_idx = cmd.index("--threads")
    assert cmd[threads_idx + 1] == "8"


# ===========================================================================
# COLOR role: color convert
# ===========================================================================


def test_build_cmd_color_include_color_convert(mock_maketx):
    job = _make_job(role=TextureRole.COLOR, src_colorspace="sRGB", dst_colorspace="ACEScg")
    cmd = _build_cmd(job)
    assert "--colorconvert" in cmd
    idx = cmd.index("--colorconvert")
    assert cmd[idx + 1] == "sRGB"
    assert cmd[idx + 2] == "ACEScg"


# ===========================================================================
# DATA role: no color convert, optional --colorconfig
# ===========================================================================


def test_build_cmd_data_does_not_include_color_convert(mock_maketx):
    job = _make_job(role=TextureRole.DATA)
    cmd = _build_cmd(job)
    assert "--colorconvert" not in cmd


def test_build_cmd_data_include_colorconfig_with_ocio(mock_maketx):
    job = _make_job(role=TextureRole.DATA, ocio="/path/to/config.ocio")
    cmd = _build_cmd(job)
    assert "--colorconfig" in cmd
    idx = cmd.index("--colorconfig")
    assert cmd[idx + 1] == "/path/to/config.ocio"


def test_build_cmd_data_no_colorconfig_without_ocio(mock_maketx):
    """When ocio is blank and OCIO env var is unset, no --colorconfig."""
    job = _make_job(role=TextureRole.DATA, ocio="")
    with patch.dict(os.environ, {}, clear=True):
        cmd = _build_cmd(job)
    assert "--colorconfig" not in cmd


# ===========================================================================
# PASSTHRU role: no color convert, optional --colorconfig
# ===========================================================================


def test_build_cmd_passthru_does_not_include_color_convert(mock_maketx):
    job = _make_job(role=TextureRole.PASSTHRU)
    cmd = _build_cmd(job)
    assert "--colorconvert" not in cmd


def test_build_cmd_passthru_includes_colorconfig_with_ocio(mock_maketx):
    job = _make_job(role=TextureRole.PASSTHRU, ocio="/path/config.ocio")
    cmd = _build_cmd(job)
    assert "--colorconfig" in cmd


# ===========================================================================
# HDRI role: envlatl, float depth, no monochrome-det
# ===========================================================================


def test_build_cmd_hdri_includes_envlat(mock_maketx):
    job = _make_job(role=TextureRole.HDRI)
    cmd = _build_cmd(job)
    assert "--envlatl" in cmd


def test_build_cmd_hdri_depth_float(mock_maketx):
    job = _make_job(role=TextureRole.HDRI)
    cmd = _build_cmd(job)
    assert "-d" in cmd
    float_idx = cmd.index("-d")
    assert cmd[float_idx + 1] == "float"


def test_build_cmd_hdri_nchannels_three(mock_maketx):
    job = _make_job(role=TextureRole.HDRI)
    cmd = _build_cmd(job)
    assert "--nchannels" in cmd
    nch_idx = cmd.index("--nchannels")
    assert cmd[nch_idx + 1] == "3"


def test_build_cmd_hdri_excludes_monochrome_detect(mock_maketx):
    job = _make_job(role=TextureRole.HDRI)
    cmd = _build_cmd(job)
    # HDRI should NOT have --monochrome-detect (removed for HDR env maps)
    assert "--monochrome-detect" not in cmd


# ===========================================================================
# LINEAR role: color convert like COLOR
# ===========================================================================


def test_build_cmd_linear_includes_color_convert(mock_maketx):
    job = _make_job(role=TextureRole.LINEAR, src_colorspace="ACEScg", dst_colorspace="lin_sRGB")
    cmd = _build_cmd(job)
    assert "--colorconvert" in cmd


# ===========================================================================
# Input/output paths in command
# ===========================================================================


def test_build_cmd_includes_input_path(mock_maketx):
    job = _make_job(input_path=Path("textures/diffuse.exr"))
    cmd = _build_cmd(job)
    assert "textures/diffuse.exr" in cmd or "textures\\diffuse.exr" in cmd


def test_build_cmd_includes_output_flag(mock_maketx):
    job = _make_job(output_path=Path("tx/output.tx"))
    cmd = _build_cmd(job)
    idx = cmd.index("-o")
    # Use normalised comparison to handle Windows back- vs forward-slash
    assert cmd[idx + 1].replace("\\", "/") == "tx/output.tx"


# ===========================================================================
# Fallback binary name when resolve_maketx returns None/empty
# ===========================================================================


def test_build_cmd_falls_back_to_maketx_when_no_binary():
    with patch("converter.resolve_maketx", return_value=None):
        cmd = _build_cmd(_make_job())

    assert cmd[0] == "maketx"
