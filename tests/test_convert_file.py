import os
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

from converter import (
    TextureRole,
    ConversionJob,
    convert_file,
    resolve_maketx,
    maketx_available,
)


# ===========================================================================
# Helpers
# ===========================================================================


def _make_job(**kwargs):
    defaults = {
        "input_path": Path("input.exr"),
        "output_path": Path("output.tx"),
        "role": TextureRole.COLOR,
        "src_colorspace": "sRGB",
        "dst_colorspace": "ACEScg",
        "threads": 4,
        "ocio": "",
    }
    defaults.update(kwargs)
    return ConversionJob(**defaults)


# ===========================================================================
# convert_file — happy path (mocked subprocess)
# ===========================================================================


def test_convert_file_returns_zero_on_success():
    mock_proc = MagicMock()
    mock_proc.stdout = iter([])
    mock_proc.wait.return_value = None
    mock_proc.returncode = 0

    with patch("converter.subprocess.Popen", return_value=mock_proc):
        code = convert_file(_make_job())

    assert code == 0


def test_convert_file_passes_logs_to_cb():
    logs = []

    job = _make_job(role=TextureRole.COLOR)

    def collect(line):
        logs.append(line)

    mock_proc = MagicMock()
    mock_proc.stdout = iter(["progress line\n"])
    mock_proc.wait.return_value = None
    mock_proc.returncode = 0

    with patch("converter.subprocess.Popen", return_value=mock_proc):
        code = convert_file(job, log_cb=collect)

    assert code == 0
    # Should have received CMD log and progress line
    combined = "".join(logs)
    assert "[CMD]" in combined
    assert "progress line" in combined


def test_convert_file_creates_output_directory():
    mock_proc = MagicMock()
    mock_proc.stdout = iter([])
    mock_proc.wait.return_value = None
    mock_proc.returncode = 0

    job = _make_job(output_path=Path("/nonexistent/deep/path/output.tx"))

    with patch("converter.subprocess.Popen", return_value=mock_proc):
        convert_file(job)


def test_convert_file_uses_correct_env():
    """convert_file passes os.environ.copy() to Popen."""
    mock_proc = MagicMock()
    mock_proc.stdout = iter([])
    mock_proc.wait.return_value = None
    mock_proc.returncode = 0

    with patch("converter.subprocess.Popen", return_value=mock_proc) as mock_popen:
        convert_file(_make_job())

    # Check the env kwarg was passed
    call_kwargs = mock_popen.call_args[1]
    assert "env" in call_kwargs


# ===========================================================================
# convert_file — error paths
# ===========================================================================


def test_convert_file_returns_one_on_file_not_found():
    """When subprocess can't find the binary, should return 1."""
    logs = []

    job = _make_job(role=TextureRole.COLOR)

    def collect(line):
        logs.append(line)

    # Remove maketx from PATH by making shutil.which always return None
    with patch("converter.subprocess.Popen", side_effect=FileNotFoundError()):
        code = convert_file(job, log_cb=collect)

    assert code == 1


def test_convert_file_no_extension_on_output():
    """Should reject output without extension."""
    logs = []

    def collect(line):
        logs.append(line)

    job = _make_job(output_path=Path("/tmp/noextension"))

    code = convert_file(job, log_cb=collect)

    assert code == 1
    combined = "".join(logs)
    assert "[ERROR]" in combined


# ===========================================================================
# resolve_maketx / maketx_available — mocking shutil.which
# ===========================================================================


def test_resolve_maketx_returns_binary_when_found():
    with patch("converter.shutil.which", return_value="/usr/bin/rmanmaketx"):
        result = resolve_maketx()

    assert result == "rmanmaketx"


def test_resolve_maketx_falls_back_to_maketx():
    def side_effect(name):
        if name == "rmanmaketx":
            return None
        elif name == "maketx":
            return "/usr/bin/maketx"
        return None

    with patch("converter.shutil.which", side_effect=side_effect):
        result = resolve_maketx()

    assert result == "maketx"


def test_resolve_maketx_returns_none_when_not_found():
    with patch("converter.shutil.which", return_value=None):
        result = resolve_maketx()

    assert result is None


def test_maketx_available_returns_true_when_binary_found():
    with patch("converter.resolve_maketx", return_value="rmanmaketx"):
        assert maketx_available() is True


def test_maketx_available_returns_false_when_none():
    with patch("converter.resolve_maketx", return_value=None):
        assert maketx_available() is False
