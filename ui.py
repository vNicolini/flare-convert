"""
tex_converter/ui.py
PySide6 drag-and-drop texture converter UI.
Run inside a Rez context:  rez-env oiio maketx -- python ui.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import (
    Qt, QThread, QObject, Signal, QMimeData, QSize,
)
from PySide6.QtGui import (
    QColor, QDragEnterEvent, QDropEvent, QFont, QPalette,
    QIcon, QPixmap, QBrush,
)
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog,
    QFrame, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QSizePolicy,
    QSpinBox, QSplitter, QStatusBar, QToolButton,
    QVBoxLayout, QWidget,
)

from converter import ColorMode, ConversionJob, Tool, convert_file, output_path_for, tool_available

# QListWidgetItem data roles
PATH_ROLE  = Qt.UserRole
COLOR_ROLE = Qt.UserRole + 1   # stores ColorMode override (None = use global)

# ---------------------------------------------------------------------------
# Palette / theme
# ---------------------------------------------------------------------------

DARK_BG      = "#1a1b1e"
PANEL_BG     = "#222428"
BORDER       = "#35383f"
ACCENT       = "#e8a040"          # amber
ACCENT_DIM   = "#7a5020"
TEXT         = "#d4d0c8"
TEXT_DIM     = "#6b6860"
SUCCESS      = "#5aab6e"
ERROR        = "#c05050"
WARN         = "#c8943a"


STYLESHEET = f"""
QMainWindow, QWidget {{
    background-color: {DARK_BG};
    color: {TEXT};
    font-family: "JetBrains Mono", "Fira Mono", "Consolas", monospace;
    font-size: 12px;
}}

/* ---- Groups ---- */
QGroupBox {{
    border: 1px solid {BORDER};
    border-radius: 4px;
    margin-top: 18px;
    padding: 8px 6px 6px 6px;
    color: {TEXT_DIM};
    font-size: 11px;
    letter-spacing: 1px;
    text-transform: uppercase;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 6px;
    left: 10px;
}}

/* ---- Buttons ---- */
QPushButton {{
    background: {PANEL_BG};
    border: 1px solid {BORDER};
    border-radius: 3px;
    padding: 5px 14px;
    color: {TEXT};
}}
QPushButton:hover  {{ border-color: {ACCENT}; color: {ACCENT}; }}
QPushButton:pressed {{ background: {ACCENT_DIM}; }}
QPushButton:disabled {{ color: {TEXT_DIM}; border-color: {BORDER}; }}

QPushButton#convert_btn {{
    background: {ACCENT_DIM};
    border: 1px solid {ACCENT};
    color: {ACCENT};
    font-size: 13px;
    font-weight: bold;
    padding: 8px 28px;
    letter-spacing: 1px;
}}
QPushButton#convert_btn:hover  {{ background: {ACCENT}; color: {DARK_BG}; }}
QPushButton#convert_btn:disabled {{ background: {PANEL_BG}; border-color: {BORDER}; color: {TEXT_DIM}; }}

/* ---- Inputs ---- */
QLineEdit, QSpinBox, QComboBox {{
    background: {PANEL_BG};
    border: 1px solid {BORDER};
    border-radius: 3px;
    padding: 4px 6px;
    color: {TEXT};
    selection-background-color: {ACCENT_DIM};
}}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{
    border-color: {ACCENT};
}}
QComboBox::drop-down {{ border: none; width: 20px; }}
QComboBox QAbstractItemView {{
    background: {PANEL_BG};
    border: 1px solid {BORDER};
    selection-background-color: {ACCENT_DIM};
}}

/* ---- File list ---- */
QListWidget {{
    background: {PANEL_BG};
    border: 1px solid {BORDER};
    border-radius: 4px;
    alternate-background-color: #1e2022;
}}
QListWidget::item {{ padding: 3px 6px; }}
QListWidget::item:selected {{ background: {ACCENT_DIM}; color: {ACCENT}; }}
QListWidget::item:hover {{ background: #2a2d32; }}

/* ---- Log ---- */
QPlainTextEdit {{
    background: #111214;
    border: 1px solid {BORDER};
    border-radius: 4px;
    color: #9ba89e;
    font-size: 11px;
}}

/* ---- Progress ---- */
QProgressBar {{
    background: {PANEL_BG};
    border: 1px solid {BORDER};
    border-radius: 3px;
    height: 6px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}

/* ---- Splitter ---- */
QSplitter::handle {{ background: {BORDER}; width: 1px; height: 1px; }}

/* ---- Status bar ---- */
QStatusBar {{ background: {PANEL_BG}; border-top: 1px solid {BORDER}; font-size: 11px; }}

/* ---- Checkbox ---- */
QCheckBox::indicator {{
    width: 13px; height: 13px;
    border: 1px solid {BORDER};
    border-radius: 2px;
    background: {PANEL_BG};
}}
QCheckBox::indicator:checked {{
    background: {ACCENT};
    border-color: {ACCENT};
}}

/* ---- Scrollbar ---- */
QScrollBar:vertical {{
    background: {PANEL_BG}; width: 8px; margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {BORDER}; border-radius: 4px; min-height: 20px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
"""


# ---------------------------------------------------------------------------
# Worker — runs conversions off the UI thread
# ---------------------------------------------------------------------------

class ConversionWorker(QObject):
    progress   = Signal(int)
    log        = Signal(str)          # always shown
    log_detail = Signal(str)          # subprocess output — shown only in verbose mode
    file_done  = Signal(int, bool)
    finished   = Signal()

    def __init__(self, jobs: list[ConversionJob]):
        super().__init__()
        self._jobs   = jobs
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        for i, job in enumerate(self._jobs):
            if self._cancel:
                self.log.emit("[CANCELLED]\n")
                break
            self.log.emit(f"[{i+1}/{len(self._jobs)}] {job.input_path.name}  →  {job.output_path.name}\n")
            rc = convert_file(job, log_cb=self.log_detail.emit)
            status = "✔ done" if rc == 0 else f"✘ failed (rc={rc})"
            self.log.emit(f"      {status}\n")
            self.file_done.emit(i, rc == 0)
            self.progress.emit(i + 1)
        self.finished.emit()


# ---------------------------------------------------------------------------
# Drag-and-drop file list
# ---------------------------------------------------------------------------

class DropListWidget(QListWidget):
    files_dropped = Signal(list)   # list[Path]

    SUPPORTED = {
        ".exr", ".hdr", ".tif", ".tiff",
        ".png", ".jpg", ".jpeg", ".tx", ".tex",
        ".psd", ".dpx", ".cin",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setAlternatingRowColors(True)
        self.setSelectionMode(QListWidget.ExtendedSelection)
        self._placeholder_shown = True
        self._update_placeholder()

    def _update_placeholder(self):
        if self.count() == 0:
            self.setStyleSheet(
                f"QListWidget {{ color: {TEXT_DIM}; }}"
            )
        else:
            self.setStyleSheet("")

    def dragEnterEvent(self, e: QDragEnterEvent):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e: QDropEvent):
        paths = []
        for url in e.mimeData().urls():
            p = Path(url.toLocalFile())
            if p.is_file() and p.suffix.lower() in self.SUPPORTED:
                paths.append(p)
            elif p.is_dir():
                for child in sorted(p.iterdir()):
                    if child.is_file() and child.suffix.lower() in self.SUPPORTED:
                        paths.append(child)
        if paths:
            self.files_dropped.emit(paths)
        e.acceptProposedAction()


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("TX / TEX Converter")
        self.setMinimumSize(900, 640)
        self._files: list[Path] = []
        self._worker_thread: QThread | None = None
        self._global_cm: ColorMode = next(iter(ColorMode))  # default to first entry

        self._build_ui()
        self._refresh_tool_status()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(12, 12, 12, 8)
        root_layout.setSpacing(8)

        # Header
        header = QLabel("TX / TEX  CONVERTER")
        header.setStyleSheet(
            f"color: {ACCENT}; font-size: 18px; font-weight: bold; "
            f"letter-spacing: 4px; padding-bottom: 4px;"
        )
        root_layout.addWidget(header)

        # Main splitter
        splitter = QSplitter(Qt.Horizontal)
        root_layout.addWidget(splitter, stretch=1)

        # ---- Left panel ----
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 6, 0)
        left_layout.setSpacing(8)
        splitter.addWidget(left)

        # File list
        file_grp = QGroupBox("Input Files")
        file_grp_layout = QVBoxLayout(file_grp)
        file_grp_layout.setSpacing(6)

        self._file_list = DropListWidget()
        self._file_list.files_dropped.connect(self._add_files)
        self._file_list.itemSelectionChanged.connect(self._on_selection_changed)
        self._file_list.setToolTip("Drag & drop texture files or folders here")
        file_grp_layout.addWidget(self._file_list)

        btn_row = QHBoxLayout()
        add_btn = QPushButton("Add Files…")
        add_btn.clicked.connect(self._browse_files)
        add_dir_btn = QPushButton("Add Folder…")
        add_dir_btn.clicked.connect(self._browse_dir)
        clr_btn = QPushButton("Clear")
        clr_btn.clicked.connect(self._clear_files)
        rem_btn = QPushButton("Remove Selected")
        rem_btn.clicked.connect(self._remove_selected)
        for b in (add_btn, add_dir_btn, rem_btn, clr_btn):
            btn_row.addWidget(b)
        file_grp_layout.addLayout(btn_row)

        # Drag hint
        hint = QLabel("  ↓ drop files or folders anywhere above")
        hint.setStyleSheet(f"color: {TEXT_DIM}; font-size: 10px;")
        file_grp_layout.addWidget(hint)

        left_layout.addWidget(file_grp, stretch=1)

        # ---- Right panel ----
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(6, 0, 0, 0)
        right_layout.setSpacing(8)
        splitter.addWidget(right)

        # Options
        opt_grp = QGroupBox("Conversion Options")
        opt_layout = QVBoxLayout(opt_grp)
        opt_layout.setSpacing(8)

        # Tool
        tool_row = QHBoxLayout()
        tool_row.addWidget(QLabel("Tool"))
        self._tool_combo = QComboBox()
        self._tool_combo.addItem("maketx  (Arnold / OIIO → .tx)", Tool.MAKETX)
        self._tool_combo.addItem("txmake  (RenderMan → .tex)",     Tool.TXMAKE)
        self._tool_combo.currentIndexChanged.connect(self._refresh_tool_status)
        tool_row.addWidget(self._tool_combo, stretch=1)
        self._tool_status = QLabel()
        self._tool_status.setFixedWidth(90)
        self._tool_status.setAlignment(Qt.AlignCenter)
        tool_row.addWidget(self._tool_status)
        opt_layout.addLayout(tool_row)

        # Color mode — doubles as per-selection override when items are selected
        cm_row = QHBoxLayout()
        self._cm_label = QLabel("Color Mode")
        cm_row.addWidget(self._cm_label)
        self._cm_combo = QComboBox()
        for cm in ColorMode:
            self._cm_combo.addItem(cm.value, cm)
        self._cm_combo.currentIndexChanged.connect(self._on_cm_changed)
        cm_row.addWidget(self._cm_combo, stretch=1)
        self._cm_hint = QLabel("global")
        self._cm_hint.setStyleSheet(f"color: {TEXT_DIM}; font-size: 10px;")
        self._cm_hint.setFixedWidth(70)
        cm_row.addWidget(self._cm_hint)
        opt_layout.addLayout(cm_row)

        # Threads
        thr_row = QHBoxLayout()
        thr_row.addWidget(QLabel("Threads"))
        self._threads_spin = QSpinBox()
        self._threads_spin.setRange(1, 32)
        self._threads_spin.setValue(4)
        thr_row.addWidget(self._threads_spin)
        thr_row.addStretch()
        opt_layout.addLayout(thr_row)

        # Output dir
        out_row = QHBoxLayout()
        out_row.addWidget(QLabel("Output Dir"))
        self._out_edit = QLineEdit()
        self._out_edit.setPlaceholderText("Same as input (default)")
        out_row.addWidget(self._out_edit, stretch=1)
        out_browse = QPushButton("…")
        out_browse.setFixedWidth(28)
        out_browse.clicked.connect(self._browse_out_dir)
        out_row.addWidget(out_browse)
        opt_layout.addLayout(out_row)

        # OCIO override
        ocio_row = QHBoxLayout()
        ocio_row.addWidget(QLabel("OCIO Config"))
        self._ocio_edit = QLineEdit()
        env_ocio = os.environ.get("OCIO", "")
        self._ocio_edit.setPlaceholderText(
            env_ocio if env_ocio else "$OCIO (not set)"
        )
        ocio_row.addWidget(self._ocio_edit, stretch=1)
        ocio_browse = QPushButton("…")
        ocio_browse.setFixedWidth(28)
        ocio_browse.clicked.connect(self._browse_ocio)
        ocio_row.addWidget(ocio_browse)
        opt_layout.addLayout(ocio_row)

        right_layout.addWidget(opt_grp)

        # Log
        log_grp = QGroupBox("Log")
        log_layout = QVBoxLayout(log_grp)
        self._log = QPlainTextEdit()
        self._log.setReadOnly(True)
        self._log.setMaximumBlockCount(8000)
        log_header = QHBoxLayout()
        self._verbose_chk = QCheckBox("Verbose (raw tool output)")
        self._verbose_chk.setChecked(False)
        log_header.addWidget(self._verbose_chk)
        log_header.addStretch()
        clr_log_btn = QPushButton("Clear")
        clr_log_btn.clicked.connect(self._log.clear)
        log_header.addWidget(clr_log_btn)
        log_layout.addLayout(log_header)
        log_layout.addWidget(self._log)
        right_layout.addWidget(log_grp, stretch=1)

        splitter.setSizes([440, 460])

        # ---- Bottom bar ----
        bottom = QHBoxLayout()
        root_layout.addLayout(bottom)

        self._progress = QProgressBar()
        self._progress.setVisible(False)
        bottom.addWidget(self._progress, stretch=1)

        self._convert_btn = QPushButton("CONVERT")
        self._convert_btn.setObjectName("convert_btn")
        self._convert_btn.setFixedHeight(36)
        self._convert_btn.clicked.connect(self._start_conversion)
        bottom.addWidget(self._convert_btn)

        self._cancel_btn = QPushButton("Cancel")
        self._cancel_btn.setVisible(False)
        self._cancel_btn.clicked.connect(self._cancel_conversion)
        bottom.addWidget(self._cancel_btn)

        # Status bar
        self._status = self.statusBar()
        self._status.showMessage("Ready")

    # ------------------------------------------------------------------
    # File management
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # Item label helper
    # ------------------------------------------------------------------

    def _current_tool(self) -> Tool:
        """Always returns a Tool enum regardless of what currentData() gives back."""
        d = self._tool_combo.currentData()
        if isinstance(d, Tool):
            return d
        return Tool(self._tool_combo.currentText().split()[0])

    def _current_cm(self) -> ColorMode:
        """Always returns a ColorMode enum regardless of what currentData() gives back."""
        d = self._cm_combo.currentData()
        if isinstance(d, ColorMode):
            return d
        # Fall back: match by .value against combo text
        text = self._cm_combo.currentText()
        for cm in ColorMode:
            if cm.value == text:
                return cm
        return next(iter(ColorMode))  # absolute last resort

    def _resolve_cm(self, item: QListWidgetItem) -> tuple[ColorMode | None, bool]:
        """Return (ColorMode, is_overridden). Handles enum or string stored by Qt."""
        raw = item.data(COLOR_ROLE)
        if raw is None:
            return self._global_cm, False
        if isinstance(raw, ColorMode):
            return raw, True
        # Qt stored it as string — look up by value
        for cm in ColorMode:
            if cm.value == raw or cm == raw:
                return cm, True
        return None, True

    def _item_label(self, item: QListWidgetItem) -> str:
        """Build the display string for a file list item."""
        p  = Path(item.data(PATH_ROLE))
        cm, overridden = self._resolve_cm(item)
        cm_str = cm.value if cm else "—"
        tag    = f"*{cm_str}" if overridden else cm_str
        # Fixed-width columns: filename (40) + colormode
        name_col = p.name.ljust(40)
        return f"{name_col}  {tag}"

    def _refresh_all_labels(self):
        """Called when global color mode changes — update every non-overridden item."""
        for i in range(self._file_list.count()):
            item = self._file_list.item(i)
            if item.data(COLOR_ROLE) is None:
                item.setText(self._item_label(item))

    def _add_files(self, paths: list[Path]):
        existing = {Path(self._file_list.item(i).data(PATH_ROLE))
                    for i in range(self._file_list.count())}
        added = 0
        for p in paths:
            if p not in existing:
                item = QListWidgetItem()
                item.setData(PATH_ROLE,  str(p))
                item.setData(COLOR_ROLE, None)
                item.setText(self._item_label(item))
                item.setToolTip(str(p))
                self._file_list.addItem(item)
                existing.add(p)
                added += 1
        self._status.showMessage(f"{self._file_list.count()} file(s) queued  (+{added} added)")

    def _browse_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Select Texture Files", "",
            "Textures (*.exr *.hdr *.tif *.tiff *.png *.jpg *.jpeg *.psd *.dpx);;All Files (*)"
        )
        if paths:
            self._add_files([Path(p) for p in paths])

    def _browse_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Select Folder")
        if d:
            exts = DropListWidget.SUPPORTED
            paths = [p for p in Path(d).iterdir() if p.is_file() and p.suffix.lower() in exts]
            self._add_files(sorted(paths))

    def _clear_files(self):
        self._file_list.clear()
        self._status.showMessage("Queue cleared")

    def _remove_selected(self):
        for item in self._file_list.selectedItems():
            self._file_list.takeItem(self._file_list.row(item))
        self._status.showMessage(f"{self._file_list.count()} file(s) queued")

    def _on_selection_changed(self):
        """Update Color Mode combo to reflect the current selection."""
        selected = self._file_list.selectedItems()
        self._cm_combo.blockSignals(True)
        if not selected:
            # Restore global value
            global_cm = self._global_cm
            idx = self._cm_combo.findText(global_cm.value)
            self._cm_combo.setCurrentIndex(idx if idx >= 0 else 0)
            self._cm_hint.setText("global")
            self._cm_hint.setStyleSheet(f"color: {TEXT_DIM}; font-size: 10px;")
        else:
            overrides = {item.data(COLOR_ROLE) for item in selected}
            if len(overrides) == 1:
                val = next(iter(overrides))
                # val is a string (.value) or None
                display = val if val else self._global_cm.value
                idx = self._cm_combo.findText(display)
                self._cm_combo.setCurrentIndex(idx if idx >= 0 else 0)
            else:
                self._cm_combo.setCurrentIndex(-1)   # mixed selection
            n = len(selected)
            self._cm_hint.setText(f"{n} selected")
            self._cm_hint.setStyleSheet(f"color: {ACCENT}; font-size: 10px;")
        self._cm_combo.blockSignals(False)

    def _on_cm_changed(self):
        """Color Mode combo changed — write override or update global."""
        selected = self._file_list.selectedItems()
        cm = self._current_cm()
        if not selected:
            # No selection → update the stored global and refresh unoverridden labels
            self._global_cm = cm
            self._refresh_all_labels()
        else:
            # Selection active → write as per-item override
            store = cm.value
            for item in selected:
                item.setData(COLOR_ROLE, store)
                item.setText(self._item_label(item))
                item.setForeground(QColor(ACCENT))

    def _refresh_all_labels(self):
        """Refresh labels of all non-overridden items after global color mode change."""
        for i in range(self._file_list.count()):
            item = self._file_list.item(i)
            if item.data(COLOR_ROLE) is None:
                item.setText(self._item_label(item))

    # ------------------------------------------------------------------
    # Tool availability badge
    # ------------------------------------------------------------------

    def _refresh_tool_status(self):
        tool: Tool = self._current_tool()
        ok = tool_available(tool)
        if ok:
            self._tool_status.setText("✔ found")
            self._tool_status.setStyleSheet(f"color: {SUCCESS}; font-size: 10px;")
        else:
            self._tool_status.setText("✘ not found")
            self._tool_status.setStyleSheet(f"color: {ERROR}; font-size: 10px;")

    # ------------------------------------------------------------------
    # Output / OCIO browsing
    # ------------------------------------------------------------------

    def _browse_out_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Output Directory")
        if d:
            self._out_edit.setText(d)

    def _browse_ocio(self):
        f, _ = QFileDialog.getOpenFileName(self, "OCIO Config", "", "OCIO Config (*.ocio);;All Files (*)")
        if f:
            self._ocio_edit.setText(f)

    # ------------------------------------------------------------------
    # Conversion
    # ------------------------------------------------------------------

    def _build_jobs(self) -> list[ConversionJob]:
        tool: Tool           = self._current_tool()
        global_color: ColorMode = self._current_cm()
        threads: int     = self._threads_spin.value()
        ocio: str        = self._ocio_edit.text().strip()
        out_dir_str: str = self._out_edit.text().strip()
        out_dir = Path(out_dir_str) if out_dir_str else None

        jobs = []
        for i in range(self._file_list.count()):
            item  = self._file_list.item(i)
            p     = Path(item.data(PATH_ROLE))
            color, _ = self._resolve_cm(item)
            color = color or global_color
            out   = output_path_for(p, tool, out_dir)
            jobs.append(ConversionJob(
                input_path=p, output_path=out,
                tool=tool, color_mode=color,
                threads=threads, ocio=ocio,
            ))
        return jobs

    def _start_conversion(self):
        if self._file_list.count() == 0:
            QMessageBox.warning(self, "No files", "Add at least one texture file.")
            return

        tool: Tool = self._current_tool()
        if not tool_available(tool):
            QMessageBox.critical(
                self, "Tool not found",
                f"'{tool.value}' was not found in PATH.\n"
                "Make sure you launched this script inside the correct Rez context."
            )
            return

        jobs = self._build_jobs()

        self._progress.setMaximum(len(jobs))
        self._progress.setValue(0)
        self._progress.setVisible(True)
        self._convert_btn.setEnabled(False)
        self._cancel_btn.setVisible(True)
        self._log.appendPlainText(
            f"\n{'─'*60}\n"
            f"  Starting {len(jobs)} conversion(s)\n"
            f"  Tool: {tool.value}   Mode: {self._cm_combo.currentText()}\n"
            f"{'─'*60}\n"
        )

        self._worker = ConversionWorker(jobs)
        self._worker_thread = QThread()
        self._worker.moveToThread(self._worker_thread)

        self._worker_thread.started.connect(self._worker.run)
        self._worker.log.connect(self._append_log)
        self._worker.log_detail.connect(self._append_log_detail)
        self._worker.progress.connect(self._progress.setValue)
        self._worker.file_done.connect(self._on_file_done)
        self._worker.finished.connect(self._on_finished)

        self._worker_thread.start()

    def _cancel_conversion(self):
        if hasattr(self, "_worker"):
            self._worker.cancel()
        self._cancel_btn.setVisible(False)

    def _append_log(self, text: str):
        from PySide6.QtGui import QTextCursor
        self._log.moveCursor(QTextCursor.MoveOperation.End)
        self._log.insertPlainText(text)
        self._log.ensureCursorVisible()

    def _append_log_detail(self, text: str):
        if self._verbose_chk.isChecked():
            self._append_log(text)

    def _on_file_done(self, index: int, success: bool):
        item = self._file_list.item(index)
        if item:
            if success:
                item.setForeground(QColor(SUCCESS))
                item.setText("✔ " + item.text().lstrip("✘✔ "))
            else:
                item.setForeground(QColor(ERROR))
                item.setText("✘ " + item.text().lstrip("✘✔ "))

    def _on_finished(self):
        self._convert_btn.setEnabled(True)
        self._cancel_btn.setVisible(False)
        total = self._file_list.count()
        ok = sum(
            1 for i in range(total)
            if self._file_list.item(i).text().startswith("✔")
        )
        self._status.showMessage(f"Done — {ok}/{total} succeeded")
        self._log.appendPlainText(f"\n{'─'*60}\n  Finished  {ok}/{total} OK\n{'─'*60}\n")
        if self._worker_thread:
            self._worker_thread.quit()
            self._worker_thread.wait()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLESHEET)
    app.setApplicationName("TX/TEX Converter")

    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()