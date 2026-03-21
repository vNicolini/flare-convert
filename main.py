"""
main.py — entry point for the TX/TEX converter.

Usage (inside a Rez context):
    rez env openimageio_software -- python main.py
    rez env openimageio_software prman -- python main.py
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path


# ---------------------------------------------------------------------------
# Rez / environment sanity checks before touching Qt
# ---------------------------------------------------------------------------

def _check_environment() -> list[str]:
    """Return a list of warning strings (empty = all good)."""
    warnings = []

    if not os.environ.get("REZ_USED_RESOLVE"):
        warnings.append(
            "REZ_USED_RESOLVE is not set — are you inside a Rez context?\n"
            "Launch with:  rez env openimageio_software -- python main.py"
        )

    if not shutil.which("maketx") and not shutil.which("txmake"):
        warnings.append(
            "Neither 'maketx' nor 'txmake' was found in PATH.\n"
            "Add the appropriate Rez package (openimageio_software, prman, …)."
        )

    if not os.environ.get("OCIO"):
        warnings.append(
            "$OCIO is not set. You can override it in the UI, "
            "but color-managed conversions may fail."
        )

    return warnings


# ---------------------------------------------------------------------------
# Bootstrap
# ---------------------------------------------------------------------------

def main() -> None:
    # Ensure the converter module next to this file is importable
    here = Path(__file__).parent.resolve()
    if str(here) not in sys.path:
        sys.path.insert(0, str(here))

    # Qt must be imported after sys.path is set
    from PySide6.QtWidgets import QApplication, QMessageBox
    import ui as ui_module

    app = QApplication(sys.argv)
    app.setStyleSheet(ui_module.STYLESHEET)
    app.setApplicationName("TX/TEX Converter")

    warnings = _check_environment()
    if warnings:
        msg = QMessageBox()
        msg.setWindowTitle("Environment warnings")
        msg.setIcon(QMessageBox.Warning)
        msg.setText("\n\n".join(warnings))
        msg.setInformativeText("The tool will still open — some features may not work.")
        msg.exec()

    win = ui_module.MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()