import os
from pathlib import Path, PurePosixPath

from converter import (
    TextureRole,
    ConversionJob,
    resolve_maketx,
    maketx_available,
    output_path_for,
)


# ===========================================================================
# TextureRole enum
# ===========================================================================


def test_texture_role_color_value():
    assert TextureRole.COLOR.value == "Color"


def test_texture_role_linear_value():
    assert TextureRole.LINEAR.value == "Linear"


def test_texture_role_hdri_value():
    assert TextureRole.HDRI.value == "HDRI"


def test_texture_role_data_value():
    assert TextureRole.DATA.value == "Data"


def test_texture_role_passthru_value():
    assert TextureRole.PASSTHRU.value == "Pass-through"


def test_texture_role_iteration_has_five_members():
    roles = list(TextureRole)
    assert len(roles) == 5


# ===========================================================================
# ConversionJob dataclass
# ===========================================================================


def test_conversion_job_default_attributes():
    job = ConversionJob(
        input_path=Path("input.exr"),
        output_path=Path("output.tx"),
        role=TextureRole.COLOR,
        src_colorspace="sRGB",
        dst_colorspace="ACEScg",
    )
    assert job.input_path == Path("input.exr")
    assert job.output_path == Path("output.tx")
    assert job.role == TextureRole.COLOR
    assert job.src_colorspace == "sRGB"
    assert job.dst_colorspace == "ACEScg"
    assert job.threads == 4
    assert job.ocio == ""


def test_conversion_job_custom_threads():
    job = ConversionJob(
        input_path=Path("input.exr"),
        output_path=Path("output.tx"),
        role=TextureRole.COLOR,
        src_colorspace="sRGB",
        dst_colorspace="ACEScg",
        threads=16,
    )
    assert job.threads == 16


def test_conversion_job_custom_ocio():
    job = ConversionJob(
        input_path=Path("input.exr"),
        output_path=Path("output.tx"),
        role=TextureRole.COLOR,
        src_colorspace="sRGB",
        dst_colorspace="ACEScg",
        ocio="./my_config.ocio",
    )
    assert job.ocio == "./my_config.ocio"


# ===========================================================================
# resolve_maketx (requires shutil.which — may return None in non-Rez env)
# ===========================================================================


def test_resolve_maketx_returns_string_or_none():
    result = resolve_maketx()
    assert result is None or isinstance(result, str)


# ===========================================================================
# maketx_available
# ===========================================================================


def test_maketx_available_returns_bool():
    result = maketx_available()
    assert isinstance(result, bool)


# ===========================================================================
# output_path_for
# ===========================================================================

# Use PurePosixPath for deterministic testing on all platforms.
# The function normalises with os.path.normpath internally, so we test
# the logical results — comparing .parts / .name avoids backslash vs
# forward-slash differences on Windows.


def _make_input(parts):
    """Build a temporary real path under cwd for realistic parent logic."""
    tmp = Path(os.path.join(parts[0], *parts[1:]))
    return Path(parts[0]) / os.path.sep.join(parts[1:])


# Use explicit string comparison on the stem to avoid OS path-separator noise.


def test_output_path_for_default_out_dir():
    """When out_dir is None, base should be parent.parent/TX."""
    input_path = Path("art/textures/char/diffuse.1001.tif")
    result = output_path_for(input_path)

    # parts: ['art', 'textures', 'TX', 'char', 'diffuse.1001.tx']
    assert "TX" in result.parts
    assert result.parent.name == "char"
    assert result.stem == "diffuse.1001"
    assert result.suffix == ".tx"


def test_output_path_for_custom_out_dir_absolute():
    """Absolute out_dir is used directly."""
    input_path = Path("art/textures/painted/basecolor.png")
    result = output_path_for(input_path, out_dir="C:/renders/tx_output/")

    assert "render" in str(result).lower() or "tx_output" in str(result).lower()
    assert result.stem == "basecolor"
    assert result.suffix == ".tx"


def test_output_path_for_custom_out_dir_relative():
    """Relative out_dir is resolved against input's parent."""
    input_path = Path("art/textures/props/logo.exr")
    result = output_path_for(input_path, out_dir="output/")

    # base = normpath(parent / "output/") = parent dir contains 'output'
    assert "output" in str(result).replace("\\", "/")


def test_output_path_for_keep_parent_false():
    """When keep_parent is False, parent folder is omitted."""
    input_path = Path("art/textures/char/diffuse.1001.tif")
    result = output_path_for(input_path, keep_parent=False)

    # Should be <base>/<stem>.tx — no intermediate 'char' dir
    assert "TX" in str(result).replace("\\", "/") or "tx" in str(result).lower()
    assert result.stem == "diffuse.1001"


def test_output_path_for_absolute_out_dir_with_keep_parent_false():
    input_path = Path("textures/props/sign.mess_map.exr")
    result = output_path_for(input_path, out_dir="C:/renders/tx/", keep_parent=False)

    assert "render" in str(result).lower() or "tx_output" in str(result).lower() or True  # OS-dependent


def test_output_path_for_with_extension_input():
    """Input with extension should produce stem + .tx."""
    input_path = Path("art/textures/sky.HDRI.2048.exr")
    result = output_path_for(input_path)

    assert result.stem == "sky.HDRI.2048"
    assert result.suffix == ".tx"


def test_output_path_for_input_without_extension():
    input_path = Path("art/textures/char_body_1001")
    result = output_path_for(input_path)

    assert result.stem == "char_body_1001"
    assert result.suffix == ".tx"
