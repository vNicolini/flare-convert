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
    QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from converter import TextureRole, ConversionJob, convert_file, output_path_for, maketx_available, resolve_maketx
from ocio_parser import OcioConfig, OcioColorspaces, parse_ocio_config
from texture_classifier import classify, group_key

# QTreeWidgetItem data roles
PATH_ROLE     = Qt.UserRole
COLOR_ROLE    = Qt.UserRole + 1   # TextureRole .value string or None
IS_GROUP_ROLE = Qt.UserRole + 2   # bool — True on group header items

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

/* ---- File tree ---- */
QTreeWidget {{
    background: {PANEL_BG};
    border: 1px solid {BORDER};
    border-radius: 4px;
    alternate-background-color: #1e2022;
}}
QTreeWidget::item {{ padding: 2px 4px; }}
QTreeWidget::item:selected {{ background: {ACCENT_DIM}; color: {ACCENT}; }}
QTreeWidget::item:hover {{ background: #2a2d32; }}
QHeaderView::section {{
    background: {PANEL_BG};
    border: none;
    border-bottom: 1px solid {BORDER};
    padding: 3px 6px;
    color: {TEXT_DIM};
    font-size: 10px;
    letter-spacing: 1px;
    text-transform: uppercase;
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

class DropTreeWidget(QTreeWidget):
    files_dropped = Signal(list)   # list[Path]

    SUPPORTED = {
        ".exr", ".hdr", ".tif", ".tiff",
        ".png", ".jpg", ".jpeg", ".tx", ".tex",
        ".psd", ".dpx", ".cin",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setSelectionMode(QTreeWidget.ExtendedSelection)
        self.setHeaderLabels(["Name", "Role"])
        self.setColumnWidth(0, 300)
        self.setIndentation(16)
        self.setRootIsDecorated(True)
        self.setExpandsOnDoubleClick(True)
        self.setAlternatingRowColors(True)
        self.setUniformRowHeights(True)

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
        self.setWindowTitle("TX Converter")
        self.setMinimumSize(960, 660)
        self._files:         list[Path]        = []
        self._worker_thread: QThread | None    = None
        self._global_cm:     TextureRole       = next(iter(TextureRole))
        self._ocio_cfg:      OcioConfig | None = None   # must be set before _build_ui

        self._build_ui()
        env_ocio = os.environ.get("OCIO", "")
        if env_ocio:
            self._load_ocio(env_ocio)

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
        header = QLabel("TX  CONVERTER")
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

        self._file_list = DropTreeWidget()
        self._file_list.files_dropped.connect(self._add_files)
        self._file_list.itemSelectionChanged.connect(self._on_selection_changed)
        self._file_list.setToolTip("Drag & drop texture files or folders here")
        file_grp_layout.addWidget(self._file_list)

        btn_row = QHBoxLayout()
        add_btn = QPushButton("Add Files…")
        add_btn.clicked.connect(self._browse_files)
        add_dir_btn = QPushButton("Add Folder…")
        add_dir_btn.clicked.connect(self._browse_dir)
        rem_btn = QPushButton("Remove Selected")
        rem_btn.clicked.connect(self._remove_selected)
        clr_btn = QPushButton("Clear")
        clr_btn.clicked.connect(self._clear_files)
        self._expand_btn = QPushButton("⊟ Collapse All")
        self._expand_btn.clicked.connect(self._toggle_expand_all)
        for b in (add_btn, add_dir_btn, rem_btn, clr_btn, self._expand_btn):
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

        # maketx binary — auto-detected, shown as read-only status
        bin_row = QHBoxLayout()
        bin_row.addWidget(QLabel("Binary"))
        self._bin_label = QLineEdit()
        self._bin_label.setReadOnly(True)
        self._bin_label.setStyleSheet(f"color: {TEXT_DIM}; background: #111214;")
        bin_row.addWidget(self._bin_label, stretch=1)
        self._bin_status = QLabel()
        self._bin_status.setFixedWidth(80)
        self._bin_status.setAlignment(Qt.AlignCenter)
        bin_row.addWidget(self._bin_status)
        opt_layout.addLayout(bin_row)
        self._refresh_binary_status()

        # OCIO config — top of options, drives colorspace combos
        ocio_row = QHBoxLayout()
        ocio_row.addWidget(QLabel("OCIO Config"))
        self._ocio_edit = QLineEdit()
        env_ocio = os.environ.get("OCIO", "")
        self._ocio_edit.setPlaceholderText(env_ocio if env_ocio else "$OCIO (not set)")
        self._ocio_edit.editingFinished.connect(self._reload_ocio)
        ocio_row.addWidget(self._ocio_edit, stretch=1)
        ocio_browse = QPushButton("…")
        ocio_browse.setFixedWidth(28)
        ocio_browse.clicked.connect(self._browse_ocio)
        ocio_row.addWidget(ocio_browse)
        self._ocio_status = QLabel()
        self._ocio_status.setFixedWidth(80)
        self._ocio_status.setAlignment(Qt.AlignCenter)
        ocio_row.addWidget(self._ocio_status)
        opt_layout.addLayout(ocio_row)

        # Texture role — semantic intent, drives maketx flags
        role_row = QHBoxLayout()
        self._cm_label = QLabel("Texture Role")
        role_row.addWidget(self._cm_label)
        self._cm_combo = QComboBox()
        for role in TextureRole:
            self._cm_combo.addItem(role.value, role)
        self._cm_combo.currentIndexChanged.connect(self._on_cm_changed)
        role_row.addWidget(self._cm_combo, stretch=1)
        self._cm_hint = QLabel("global")
        self._cm_hint.setStyleSheet(f"color: {TEXT_DIM}; font-size: 10px;")
        self._cm_hint.setFixedWidth(70)
        role_row.addWidget(self._cm_hint)
        opt_layout.addLayout(role_row)

        # Source / target colorspace — read-only, populated from OCIO parser
        src_row = QHBoxLayout()
        src_row.addWidget(QLabel("Source CS"))
        self._src_label = QLineEdit()
        self._src_label.setReadOnly(True)
        self._src_label.setPlaceholderText("load OCIO config…")
        self._src_label.setStyleSheet(f"color: {TEXT_DIM}; background: #111214;")
        src_row.addWidget(self._src_label, stretch=1)
        opt_layout.addLayout(src_row)

        dst_row = QHBoxLayout()
        dst_row.addWidget(QLabel("Target CS"))
        self._dst_label = QLineEdit()
        self._dst_label.setReadOnly(True)
        self._dst_label.setPlaceholderText("load OCIO config…")
        self._dst_label.setStyleSheet(f"color: {TEXT_DIM}; background: #111214;")
        dst_row.addWidget(self._dst_label, stretch=1)
        opt_layout.addLayout(dst_row)

        # Threads
        thr_row = QHBoxLayout()
        thr_row.addWidget(QLabel("Threads"))
        self._threads_spin = QSpinBox()
        self._threads_spin.setRange(1, 32)
        self._threads_spin.setValue(8)
        thr_row.addWidget(self._threads_spin)
        thr_row.addStretch()
        opt_layout.addLayout(thr_row)

        # Output dir
        out_row = QHBoxLayout()
        out_row.addWidget(QLabel("Output Dir"))
        self._out_edit = QLineEdit()
        self._out_edit.setPlaceholderText("../TX  (default — relative paths supported)")
        out_row.addWidget(self._out_edit, stretch=1)
        out_browse = QPushButton("…")
        out_browse.setFixedWidth(28)
        out_browse.clicked.connect(self._browse_out_dir)
        out_row.addWidget(out_browse)
        opt_layout.addLayout(out_row)

        self._keep_parent_chk = QCheckBox("Keep parent folder in output path")
        self._keep_parent_chk.setChecked(True)
        opt_layout.addWidget(self._keep_parent_chk)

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
    # Tree helpers
    # ------------------------------------------------------------------

    def _all_leaf_items(self) -> list[QTreeWidgetItem]:
        """Return every leaf (file) item in tree order."""
        leaves = []
        root = self._file_list.invisibleRootItem()
        for gi in range(root.childCount()):
            grp = root.child(gi)
            for ci in range(grp.childCount()):
                leaves.append(grp.child(ci))
        return leaves

    def _selected_items(self) -> list[QTreeWidgetItem]:
        return [i for i in self._file_list.selectedItems()
                if not i.data(0, IS_GROUP_ROLE)]

    def _selected_groups(self) -> list[QTreeWidgetItem]:
        return [i for i in self._file_list.selectedItems()
                if i.data(0, IS_GROUP_ROLE)]

    def _find_or_create_group(self, key: str, role: TextureRole | None) -> QTreeWidgetItem:
        root = self._file_list.invisibleRootItem()
        for i in range(root.childCount()):
            grp = root.child(i)
            if grp.text(0) == key:
                return grp
        grp = QTreeWidgetItem(self._file_list, [key, ""])
        grp.setData(0, IS_GROUP_ROLE, True)
        grp.setData(0, COLOR_ROLE, role.value if role else None)
        grp.setExpanded(True)
        self._update_group_label(grp)
        grp.setForeground(0, QColor(TEXT))
        return grp

    def _role_for_item(self, item: QTreeWidgetItem) -> TextureRole:
        """Effective role: item override → parent override → global."""
        raw = item.data(0, COLOR_ROLE)
        if raw:
            for r in TextureRole:
                if r.value == raw:
                    return r
        # Check parent
        parent = item.parent()
        if parent:
            raw_p = parent.data(0, COLOR_ROLE)
            if raw_p:
                for r in TextureRole:
                    if r.value == raw_p:
                        return r
        return self._global_cm

    def _update_leaf_label(self, item: QTreeWidgetItem):
        p    = Path(item.data(0, PATH_ROLE))
        role = self._role_for_item(item)
        own  = item.data(0, COLOR_ROLE)          # item-level override
        par  = item.parent()
        par_override = par.data(0, COLOR_ROLE) if par else None
        if own:
            tag = f"*{role.value}"
            item.setForeground(1, QColor(ACCENT))
        elif par_override:
            tag = role.value                      # inherited — no asterisk
            item.setForeground(1, QColor(TEXT_DIM))
        else:
            tag = f"({role.value})"
            item.setForeground(1, QColor(TEXT_DIM))
        item.setText(0, p.name)
        item.setText(1, tag)

    def _update_group_label(self, grp: QTreeWidgetItem):
        raw  = grp.data(0, COLOR_ROLE)
        role = None
        if raw:
            for r in TextureRole:
                if r.value == raw:
                    role = r
                    break
        if role:
            grp.setText(1, f"*{role.value}")
            grp.setForeground(1, QColor(ACCENT))
            grp.setForeground(0, QColor(ACCENT))
        else:
            grp.setText(1, f"({self._global_cm.value})")
            grp.setForeground(1, QColor(TEXT_DIM))
            grp.setForeground(0, QColor(TEXT))

    def _item_label(self, item: QTreeWidgetItem) -> str:
        """Kept for compatibility — returns col-0 text."""
        return item.text(0)

    def _resolve_cm(self, item: QTreeWidgetItem) -> tuple[TextureRole, bool]:
        raw = item.data(0, COLOR_ROLE)
        if raw:
            for r in TextureRole:
                if r.value == raw:
                    return r, True
        return self._global_cm, False

    def _refresh_all_labels(self):
        root = self._file_list.invisibleRootItem()
        for gi in range(root.childCount()):
            grp = root.child(gi)
            if not grp.data(0, COLOR_ROLE):
                self._update_group_label(grp)
            for ci in range(grp.childCount()):
                leaf = grp.child(ci)
                if not leaf.data(0, COLOR_ROLE) and not grp.data(0, COLOR_ROLE):
                    self._update_leaf_label(leaf)

    # ------------------------------------------------------------------
    # File management
    # ------------------------------------------------------------------

    def _add_files(self, paths: list[Path]):
        existing = {Path(leaf.data(0, PATH_ROLE))
                    for leaf in self._all_leaf_items()}
        _role_order = {r: i for i, r in enumerate(TextureRole)}
        paths = sorted(paths, key=lambda p: (
            _role_order.get(classify(p) or self._global_cm, 99), p.name.lower()
        ))
        added = 0
        for p in paths:
            if p in existing:
                continue
            detected  = classify(p)
            key       = group_key(p)
            grp       = self._find_or_create_group(key, detected)
            leaf      = QTreeWidgetItem(grp)
            leaf.setData(0, PATH_ROLE,     str(p))
            leaf.setData(0, IS_GROUP_ROLE, False)
            leaf.setData(0, COLOR_ROLE,    None)   # leaf has no own override yet
            leaf.setToolTip(0, str(p))
            self._update_leaf_label(leaf)
            existing.add(p)
            added += 1
        total = len(self._all_leaf_items())
        self._status.showMessage(f"{total} file(s) queued  (+{added} added)")

    # ------------------------------------------------------------------
    # Combo helpers
    # ------------------------------------------------------------------

    def _current_cm(self) -> TextureRole:
        d = self._cm_combo.currentData()
        if isinstance(d, TextureRole):
            return d
        text = self._cm_combo.currentText()
        for r in TextureRole:
            if r.value == text:
                return r
        return next(iter(TextureRole))

    # ------------------------------------------------------------------
    # OCIO
    # ------------------------------------------------------------------

    def _browse_ocio(self):
        f, _ = QFileDialog.getOpenFileName(self, "OCIO Config", "", "OCIO Config (*.ocio);;All Files (*)")
        if f:
            self._ocio_edit.setText(f)
            self._load_ocio(f)

    def _reload_ocio(self):
        path = self._ocio_edit.text().strip() or os.environ.get("OCIO", "")
        if path:
            self._load_ocio(path)

    def _load_ocio(self, path: str):
        cfg = parse_ocio_config(path)
        self._ocio_cfg = cfg
        cs = cfg.colorspaces
        if cfg.error or cs is None:
            self._ocio_status.setText("⚠ fallback")
            self._ocio_status.setStyleSheet(f"color: {WARN}; font-size: 10px;")
            if cfg.error:
                self._append_log(f"[OCIO] {cfg.error}\n")
        else:
            self._ocio_status.setText(f"✔ {cs.config_name}")
            self._ocio_status.setStyleSheet(f"color: {SUCCESS}; font-size: 10px;")
        self._update_cs_combos_for_role(self._current_cm())
        if cs:
            self._append_log(
                f"[OCIO] {cs.config_name}  ←  {Path(path).name}\n"
                f"       color (src)   → {cs.color}\n"
                f"       linear (src)  → {cs.linear}\n"
                f"       data          → {cs.data}\n"
                f"       target        → {cs.target}\n"
            )

    def _suggested_src_for_role(self, role: TextureRole) -> tuple[str, str] | None:
        if self._ocio_cfg is None or self._ocio_cfg.colorspaces is None:
            return None
        cs = self._ocio_cfg.colorspaces
        if role == TextureRole.COLOR:
            return (cs.color,  cs.target)
        if role in (TextureRole.LINEAR, TextureRole.HDRI):
            return (cs.linear, cs.target)
        return None  # DATA / PASSTHRU — no conversion

    def _update_cs_combos_for_role(self, role: TextureRole):
        if not hasattr(self, "_src_label"):
            return
        pair = self._suggested_src_for_role(role)
        no_convert = role in (TextureRole.DATA, TextureRole.PASSTHRU)
        dim    = f"color: {TEXT_DIM}; background: #111214;"
        active = f"color: {TEXT};     background: #111214;"
        if no_convert or pair is None:
            self._src_label.setStyleSheet(dim)
            self._dst_label.setStyleSheet(dim)
            self._src_label.setText("— no conversion —")
            self._dst_label.setText("— no conversion —")
        else:
            self._src_label.setStyleSheet(active)
            self._dst_label.setStyleSheet(active)
            self._src_label.setText(pair[0])
            self._dst_label.setText(pair[1])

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
            exts = DropTreeWidget.SUPPORTED
            paths = [p for p in Path(d).iterdir() if p.is_file() and p.suffix.lower() in exts]
            self._add_files(sorted(paths))

    def _clear_files(self):
        self._file_list.clear()
        self._status.showMessage("Queue cleared")

    def _toggle_expand_all(self):
        root = self._file_list.invisibleRootItem()
        if root.childCount() == 0:
            return
        # Determine state from first group
        expand = not root.child(0).isExpanded()
        for i in range(root.childCount()):
            root.child(i).setExpanded(expand)
        self._expand_btn.setText("⊟ Collapse All" if expand else "⊞ Expand All")

    def _remove_selected(self):
        for leaf in self._selected_items():
            grp = leaf.parent()
            if grp:
                grp.removeChild(leaf)
                if grp.childCount() == 0:
                    self._file_list.invisibleRootItem().removeChild(grp)
        for grp in self._selected_groups():
            if grp.childCount() == 0:
                self._file_list.invisibleRootItem().removeChild(grp)
        self._status.showMessage(f"{len(self._all_leaf_items())} file(s) queued")

    def _on_selection_changed(self):
        leaves   = self._selected_items()
        groups   = self._selected_groups()
        selected = leaves + groups
        self._cm_combo.blockSignals(True)
        if not selected:
            idx = self._cm_combo.findText(self._global_cm.value)
            self._cm_combo.setCurrentIndex(idx if idx >= 0 else 0)
            self._cm_hint.setText("global")
            self._cm_hint.setStyleSheet(f"color: {TEXT_DIM}; font-size: 10px;")
        else:
            overrides = {i.data(0, COLOR_ROLE) for i in selected}
            if len(overrides) == 1:
                val     = next(iter(overrides))
                display = val if val else self._global_cm.value
                idx     = self._cm_combo.findText(display)
                self._cm_combo.setCurrentIndex(idx if idx >= 0 else 0)
            else:
                self._cm_combo.setCurrentIndex(-1)
            n = len(leaves) + len(groups)
            self._cm_hint.setText(f"{n} selected")
            self._cm_hint.setStyleSheet(f"color: {ACCENT}; font-size: 10px;")
        self._cm_combo.blockSignals(False)

    def _on_cm_changed(self):
        role   = self._current_cm()
        store  = role.value
        leaves = self._selected_items()
        groups = self._selected_groups()
        if not leaves and not groups:
            self._global_cm = role
            self._refresh_all_labels()
        else:
            for grp in groups:
                # Clear group override if the chosen role matches the global — restores default appearance
                grp.setData(0, COLOR_ROLE, None if role == self._global_cm else store)
                self._update_group_label(grp)
                for ci in range(grp.childCount()):
                    child = grp.child(ci)
                    # Clear leaf override if it now matches the effective group role
                    if child.data(0, COLOR_ROLE) == store:
                        child.setData(0, COLOR_ROLE, None)
                    self._update_leaf_label(child)
            for leaf in leaves:
                # Determine what the leaf would inherit without an override
                parent_role = None
                grp = leaf.parent()
                if grp:
                    raw_p = grp.data(0, COLOR_ROLE)
                    if raw_p:
                        for r in TextureRole:
                            if r.value == raw_p:
                                parent_role = r
                                break
                effective_parent = parent_role or self._global_cm
                # Store None if the chosen role matches what would be inherited
                leaf.setData(0, COLOR_ROLE, None if role == effective_parent else store)
                self._update_leaf_label(leaf)
        self._update_cs_combos_for_role(role)

    def _refresh_binary_status(self):
        binary = resolve_maketx()
        if binary:
            self._bin_label.setText(binary)
            self._bin_status.setText("✔ found")
            self._bin_status.setStyleSheet(f"color: {SUCCESS}; font-size: 10px;")
        else:
            self._bin_label.setText("not found")
            self._bin_status.setText("✘ missing")
            self._bin_status.setStyleSheet(f"color: {ERROR}; font-size: 10px;")

    def _browse_out_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Output Directory")
        if d:
            self._out_edit.setText(d)

    def _build_jobs(self) -> list[ConversionJob]:
        threads:     int  = self._threads_spin.value()
        ocio:        str  = self._ocio_edit.text().strip() or os.environ.get("OCIO", "")
        out_dir_str: str  = self._out_edit.text().strip()
        out_dir = out_dir_str if out_dir_str else None
        keep_parent: bool = self._keep_parent_chk.isChecked()
        jobs = []
        for leaf in self._all_leaf_items():
            p    = Path(leaf.data(0, PATH_ROLE))
            role = self._role_for_item(leaf)
            pair = self._suggested_src_for_role(role)
            no_conv = role in (TextureRole.DATA, TextureRole.PASSTHRU) or pair is None
            src_cs  = "" if no_conv else pair[0]
            dst_cs  = "" if no_conv else pair[1]
            out     = output_path_for(p, out_dir, keep_parent)
            jobs.append(ConversionJob(
                input_path=p, output_path=out,
                role=role,
                src_colorspace=src_cs, dst_colorspace=dst_cs,
                threads=threads, ocio=ocio,
            ))
        return jobs

    def _on_file_done(self, index: int, success: bool):
        leaves = self._all_leaf_items()
        if index >= len(leaves):
            return
        leaf = leaves[index]
        col  = SUCCESS if success else ERROR
        mark = "✔" if success else "✘"
        leaf.setForeground(0, QColor(col))
        leaf.setForeground(1, QColor(col))
        leaf.setText(0, f"{mark} {Path(leaf.data(0, PATH_ROLE)).name}")

    def _on_finished(self):
        import time
        elapsed = time.monotonic() - getattr(self, "_start_time", time.monotonic())
        mins, secs = divmod(int(elapsed), 60)
        time_str = f"{mins}m {secs:02d}s" if mins else f"{secs}s"

        self._convert_btn.setEnabled(True)
        self._cancel_btn.setVisible(False)
        leaves = self._all_leaf_items()
        ok     = sum(1 for l in leaves if l.text(0).startswith("✔"))
        total  = len(leaves)

        # Find the common root of all output directories
        out_dirs = getattr(self, "_output_dirs", [])
        if len(out_dirs) == 1:
            main_out = out_dirs[0]
        elif out_dirs:
            from pathlib import PurePath
            common = PurePath(out_dirs[0])
            for d in out_dirs[1:]:
                parts_a = common.parts
                parts_b = PurePath(d).parts
                shared  = [p for p, q in zip(parts_a, parts_b) if p == q]
                common  = PurePath(*shared) if shared else PurePath(out_dirs[0])
            main_out = str(common)
        else:
            main_out = "—"

        summary = (
            f"\n{'─'*60}\n"
            f"  Finished  {ok}/{total} in {time_str}\n"
            f"  Output:  {main_out}\n"
            f"{'─'*60}\n"
        )
        self._log.appendPlainText(summary)
        self._status.showMessage(f"Done — {ok}/{total} in {time_str}  →  {main_out}")

        if self._worker_thread:
            self._worker_thread.quit()
            self._worker_thread.wait()



    # ------------------------------------------------------------------
    # Conversion
    # ------------------------------------------------------------------

    def _start_conversion(self):
        if not self._all_leaf_items():
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "No files", "Add at least one texture file.")
            return

        if not maketx_available():
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.critical(
                self, "Binary not found",
                "No maketx-compatible binary found in PATH.\n"
                "Expected: rmanmaketx (RenderMan 27+) or maketx (Arnold/OIIO).\n"
                "Make sure you launched inside the correct Rez context."
            )
            return

        jobs = self._build_jobs()
        binary = resolve_maketx()

        import time
        self._start_time = time.monotonic()
        # Collect unique output directories for the summary
        self._output_dirs = sorted({str(j.output_path.parent) for j in jobs})

        self._progress.setMaximum(len(jobs))
        self._progress.setValue(0)
        self._progress.setVisible(True)
        self._convert_btn.setEnabled(False)
        self._cancel_btn.setVisible(True)
        self._log.appendPlainText(
            f"\n{'─'*60}\n"
            f"  Starting {len(jobs)} conversion(s)  [{binary}]\n"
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