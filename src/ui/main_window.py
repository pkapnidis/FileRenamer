"""Main application window for FileRenamer."""

from __future__ import annotations

import re
from pathlib import Path

from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QBrush, QColor, QTextDocument
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.core.backup import delete_session, list_sessions, save_session, undo_session
from src.core.renamer import (
    RenameEntry,
    RenameStatus,
    apply_renames,
    build_pattern,
    compute_entries,
    find_locale_subfolders,
    parse_folder_locale,
)
from src.core.scanner import FilterMode, scan

_STATUS_COLORS: dict[RenameStatus, QColor] = {
    RenameStatus.OK: QColor("#c8e6c9"),       # light green
    RenameStatus.CONFLICT: QColor("#ffcdd2"), # light red
    RenameStatus.INVALID: QColor("#fff9c4"),  # light yellow
}

_STATUS_LABELS: dict[RenameStatus, str] = {
    RenameStatus.OK: "OK",
    RenameStatus.CONFLICT: "Conflict",
    RenameStatus.INVALID: "Invalid",
}

_FILTER_MAP: dict[str, FilterMode] = {
    "Both": FilterMode.BOTH,
    "Files": FilterMode.FILES,
    "Folders": FilterMode.FOLDERS,
}

# Segment tuple stored in UserRole: (text_before_match, matched_text, text_after_match)
_SegmentTuple = tuple[str, str, str]


class _MatchHighlightDelegate(QStyledItemDelegate):
    """Paints a cell with the matched substring highlighted in amber."""

    _MATCH_BG = "#FF8F00"
    _MATCH_FG = "#FFFFFF"

    def paint(
        self,
        painter,
        option: QStyleOptionViewItem,
        index,
    ) -> None:
        segments: _SegmentTuple | None = index.data(Qt.ItemDataRole.UserRole)
        if segments is None:
            super().paint(painter, option, index)
            return

        pre, match, post = segments

        painter.save()

        # Row background (green/red/yellow from BackgroundRole)
        bg = index.data(Qt.ItemDataRole.BackgroundRole)
        if bg is not None:
            painter.fillRect(option.rect, bg)

        # Selection overlay
        if option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(option.rect, option.palette.highlight())

        # Build minimal HTML — escape special chars
        def _esc(s: str) -> str:
            return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        html = (
            f"{_esc(pre)}"
            f"<span style='background-color:{self._MATCH_BG};"
            f"color:{self._MATCH_FG};'>{_esc(match)}</span>"
            f"{_esc(post)}"
        )

        doc = QTextDocument()
        doc.setDefaultFont(option.font)
        doc.setHtml(html)

        text_rect = option.rect.adjusted(4, 2, -4, -2)
        painter.translate(text_rect.topLeft())
        doc.setTextWidth(text_rect.width())
        doc.drawContents(painter, QRectF(0, 0, text_rect.width(), text_rect.height()))

        painter.restore()


class MainWindow(QMainWindow):
    """Main application window."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("FileRenamer")
        self.setMinimumSize(850, 600)
        self._root_dir: Path | None = None
        self._entries: list[RenameEntry] = []
        self._pattern: re.Pattern | None = None
        self._batch_mode: bool = False
        self._batch_folders: list[tuple[Path, str]] = []
        self._setup_ui()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _setup_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(8)
        layout.setContentsMargins(12, 12, 12, 12)

        layout.addLayout(self._build_folder_row())
        layout.addLayout(self._build_search_row())
        layout.addLayout(self._build_options_row())
        layout.addWidget(self._build_table(), stretch=1)
        layout.addLayout(self._build_action_row())

        self.statusBar().showMessage("Ready")

    def _build_folder_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self._btn_select = QPushButton("Select Folder")
        self._btn_select.clicked.connect(self._on_select_folder)
        self._lbl_path = QLabel("No folder selected")
        self._lbl_path.setStyleSheet("color: gray;")
        row.addWidget(self._btn_select)
        row.addWidget(self._lbl_path, stretch=1)
        return row

    def _build_search_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.addWidget(QLabel("Search:"))
        self._edit_search = QLineEdit()
        self._edit_search.setPlaceholderText("search pattern")
        self._edit_search.textChanged.connect(self._on_search_changed)
        row.addWidget(self._edit_search, stretch=1)
        row.addWidget(QLabel("Replace:"))
        self._edit_replace = QLineEdit()
        self._edit_replace.setPlaceholderText("replacement (leave empty to delete match)")
        row.addWidget(self._edit_replace, stretch=1)
        return row

    def _build_options_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self._chk_regex = QCheckBox("Regex")
        self._chk_regex.stateChanged.connect(self._on_search_changed)
        self._chk_case = QCheckBox("Case Sensitive")
        self._cmb_filter = QComboBox()
        self._cmb_filter.addItems(["Both", "Files", "Folders"])
        self._chk_autorename = QCheckBox("AutoRename")
        self._chk_autorename.stateChanged.connect(self._on_autorename_toggled)
        self._edit_keyword = QLineEdit("prepared")
        self._edit_keyword.setPlaceholderText("keyword to replace")
        self._edit_keyword.setFixedWidth(120)
        self._edit_keyword.setVisible(False)
        self._lbl_keyword = QLabel("Keyword:")
        self._lbl_keyword.setVisible(False)
        self._btn_preview = QPushButton("Preview")
        self._btn_preview.clicked.connect(self._on_preview)
        self._lbl_regex_error = QLabel("")
        self._lbl_regex_error.setStyleSheet("color: red;")
        row.addWidget(self._chk_regex)
        row.addWidget(self._chk_case)
        row.addWidget(QLabel("Filter:"))
        row.addWidget(self._cmb_filter)
        row.addWidget(self._chk_autorename)
        row.addWidget(self._lbl_keyword)
        row.addWidget(self._edit_keyword)
        row.addStretch()
        row.addWidget(self._lbl_regex_error)
        row.addWidget(self._btn_preview)
        return row

    def _build_table(self) -> QTableWidget:
        self._table = QTableWidget(0, 5)
        self._table.setHorizontalHeaderLabels(["#", "Folder", "Original Name", "New Name", "Status"])
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setAlternatingRowColors(False)
        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self._highlight_delegate = _MatchHighlightDelegate(self._table)
        self._table.setItemDelegateForColumn(2, self._highlight_delegate)
        return self._table

    def _build_action_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self._btn_apply = QPushButton("Apply Renames")
        self._btn_apply.setEnabled(False)
        self._btn_apply.clicked.connect(self._on_apply)
        self._btn_undo = QPushButton("Undo Last Session")
        self._btn_undo.clicked.connect(self._on_undo)
        row.addWidget(self._btn_apply)
        row.addStretch()
        row.addWidget(self._btn_undo)
        return row

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _on_select_folder(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Select Folder", str(Path.home()))
        if path:
            self._root_dir = Path(path)
            self._lbl_path.setText(str(self._root_dir))
            self._lbl_path.setStyleSheet("")
            self._table.setRowCount(0)
            self._entries = []
            self._btn_apply.setEnabled(False)
            self.statusBar().showMessage(f"Folder: {self._root_dir}")
            self._try_autofill()

    def _on_autorename_toggled(self, _: object = None) -> None:
        """Show/hide the keyword field and auto-fill when AutoRename is toggled."""
        enabled = self._chk_autorename.isChecked()
        self._lbl_keyword.setVisible(enabled)
        self._edit_keyword.setVisible(enabled)
        self._edit_search.setReadOnly(enabled)
        self._edit_replace.setReadOnly(enabled)
        if enabled:
            self._try_autofill()
        else:
            self._edit_search.setReadOnly(False)
            self._edit_replace.setReadOnly(False)

    def _try_autofill(self) -> None:
        """Auto-fill Search/Replace fields from the folder name if AutoRename is on."""
        if not self._chk_autorename.isChecked() or self._root_dir is None:
            return

        keyword = self._edit_keyword.text() or "prepared"

        # Case 1: selected folder itself is a locale folder (single mode)
        lang = parse_folder_locale(self._root_dir.name)
        if lang is not None:
            self._batch_mode = False
            self._batch_folders = []
            self._edit_search.setText(keyword)
            self._edit_replace.setText(lang)
            self.statusBar().showMessage(f"AutoRename: will replace '{keyword}' with '{lang}'")
            return

        # Case 2: parent folder with locale children (batch mode)
        locale_folders = find_locale_subfolders(self._root_dir)
        if locale_folders:
            self._batch_mode = True
            self._batch_folders = locale_folders
            self._edit_search.setText(keyword)
            self._edit_replace.setText("(per folder)")
            langs = ", ".join(lang for _, lang in locale_folders)
            self.statusBar().showMessage(
                f"AutoRename batch: {len(locale_folders)} folders — {langs}"
            )
            return

        self._batch_mode = False
        self._batch_folders = []
        self.statusBar().showMessage(
            f"AutoRename: no locale pattern found in '{self._root_dir.name}' or its children"
        )

    def _on_search_changed(self, _: object = None) -> None:
        """Validate regex on-the-fly and enable/disable Preview accordingly."""
        text = self._edit_search.text()
        if self._chk_regex.isChecked() and text:
            try:
                re.compile(text)
                self._lbl_regex_error.setText("")
                self._btn_preview.setEnabled(True)
            except re.error as exc:
                self._lbl_regex_error.setText(f"Invalid regex: {exc}")
                self._btn_preview.setEnabled(False)
        else:
            self._lbl_regex_error.setText("")
            self._btn_preview.setEnabled(True)

    def _on_preview(self) -> None:
        if self._root_dir is None:
            self.statusBar().showMessage("Please select a folder first.")
            return

        search = self._edit_search.text()
        regex = self._chk_regex.isChecked()
        case_sensitive = self._chk_case.isChecked()
        filter_mode = _FILTER_MAP[self._cmb_filter.currentText()]

        try:
            self._pattern = build_pattern(search, regex, case_sensitive) if search else None

            if self._batch_mode and self._batch_folders:
                self._entries = []
                for folder, lang in self._batch_folders:
                    paths = scan(folder, filter_mode)
                    entries = compute_entries(paths, search, lang, regex, case_sensitive)
                    self._entries.extend(entries)
            else:
                replace = self._edit_replace.text()
                paths = scan(self._root_dir, filter_mode)
                self._entries = compute_entries(paths, search, replace, regex, case_sensitive)
        except ValueError as exc:
            self._lbl_regex_error.setText(str(exc))
            self._btn_preview.setEnabled(False)
            return

        self._populate_table(self._entries)
        ok_count = sum(1 for e in self._entries if e.status == RenameStatus.OK)
        issue_count = len(self._entries) - ok_count
        self._btn_apply.setEnabled(ok_count > 0)
        self.statusBar().showMessage(
            f"{len(self._entries)} match(es) — {ok_count} OK"
            + (f", {issue_count} with issues" if issue_count else "")
        )

    def _on_apply(self) -> None:
        if not self._entries:
            return

        result = apply_renames(self._entries)

        if result.succeeded:
            save_session(result)

        # Refresh the preview to reflect updated names on disk
        self._on_preview()

        self._btn_apply.setEnabled(False)
        self.statusBar().showMessage(
            f"Done — {len(result.succeeded)} renamed, "
            f"{len(result.skipped)} skipped, {len(result.failed)} failed"
        )

    def _on_undo(self) -> None:
        sessions = list_sessions()
        if not sessions:
            QMessageBox.information(self, "Undo", "No rename sessions to undo.")
            return

        undo_result = undo_session(sessions[0])
        delete_session(sessions[0])

        failed_msg = f", {len(undo_result.failed)} failed" if undo_result.failed else ""
        self.statusBar().showMessage(
            f"Undo — {len(undo_result.succeeded)} reversed{failed_msg}"
        )

        # Refresh preview if a folder is already selected
        if self._root_dir is not None:
            self._on_preview()

    # ------------------------------------------------------------------
    # Table helpers
    # ------------------------------------------------------------------

    def _populate_table(self, entries: list[RenameEntry]) -> None:
        self._table.setRowCount(0)
        for i, entry in enumerate(entries):
            self._table.insertRow(i)
            color = _STATUS_COLORS.get(entry.status, QColor("white"))
            brush = QBrush(color)
            cells = [
                str(i + 1),
                entry.original.parent.name,
                entry.original.name,
                entry.new_name,
                _STATUS_LABELS.get(entry.status, ""),
            ]
            for col, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setBackground(brush)
                # Store match segments on the Original Name cell for the highlight delegate
                if col == 2 and self._pattern is not None:
                    m = self._pattern.search(text)
                    if m:
                        item.setData(
                            Qt.ItemDataRole.UserRole,
                            (text[: m.start()], text[m.start() : m.end()], text[m.end() :]),
                        )
                self._table.setItem(i, col, item)
