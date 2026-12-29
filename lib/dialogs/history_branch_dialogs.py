if __name__ == "__main__":
    import sys
    print("Please run the main app: git_interactive_rebase.py (git-interactive-rebase-gui-tool)")
    sys.exit(1)

import os

from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QStyle,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPalette

from lib.git_helpers import (
    commit_exists,
    delete_branch,
    get_branch_names,
    get_current_branch,
    list_branches,
    local_branch_exists,
    rename_branch,
    validate_branch_name,
)
from lib.app_window.helpers import mono_font
from lib.utils import get_theme_colors


class StashNoticeDialog(QDialog):
    """Warning dialog for a missing/not-at-head managed stash. Offers a 'Copy SHA to
    clipboard' button that does NOT close the dialog, and an OK button to dismiss."""
    ManualPopResult = 2

    def __init__(self, text, sha, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Managed Stash")
        self.setMinimumWidth(480)
        self.setModal(True)

        short_sha = sha[:8]

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        label = QLabel(text)
        label.setWordWrap(True)
        layout.addWidget(label)

        copy_btn = QPushButton("Copy SHA to clipboard")
        copy_btn.setToolTip("Copy the stash SHA to the clipboard.")
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(short_sha))

        manual_btn = QPushButton("Its OK, I stash pop-ed it myself manually")
        manual_btn.setToolTip("Mark this stash as manually handled and stop tracking it.")
        manual_btn.clicked.connect(lambda: self.done(self.ManualPopResult))

        ok_btn = QPushButton("OK")
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self.accept)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(copy_btn)
        btn_layout.addWidget(manual_btn)
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)


class BrowseBranchDialog(QDialog):
    """Dialog to pick a branch name and how many recent commits to show in the
    read-only branch browser. Returns branch name and an integer commit count."""

    def __init__(self, repo_path, parent=None, default_limit=50):
        super().__init__(parent)
        self.repo_path = repo_path
        self.setWindowTitle("Browse Branch")
        self.setMinimumWidth(380)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        branch_label = QLabel("Branch name:")
        layout.addWidget(branch_label)

        self.branch_combo = QComboBox()
        self.branch_combo.setEditable(True)
        self.branch_combo.addItem("")
        self.branch_combo.addItems(get_branch_names(self.repo_path))
        if self.branch_combo.lineEdit():
            self.branch_combo.lineEdit().setPlaceholderText("e.g. feature/login, dev, release/1.0")
        self.branch_combo.setToolTip("Existing branches are listed; you can also type a branch that hasn't been fetched yet.")
        layout.addWidget(self.branch_combo)

        limit_label = QLabel("Number of commits to show:")
        layout.addWidget(limit_label)

        self.limit_spin = QSpinBox()
        self.limit_spin.setRange(1, 1000000)
        self.limit_spin.setValue(default_limit)
        self.limit_spin.setToolTip("How many most-recent commits to load into the browse window.")
        layout.addWidget(self.limit_spin)

        open_btn = QPushButton("Browse Branch Log")
        open_btn.setDefault(True)
        open_btn.setToolTip("Open a read-only viewer of this branch's history.")
        open_btn.clicked.connect(self.accept)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(open_btn)
        layout.addLayout(btn_layout)

        self.branch_combo.setFocus()

    @property
    def branch_name(self):
        return self.branch_combo.currentText().strip()

    @property
    def commit_limit(self):
        return self.limit_spin.value()


class CheckoutBranchDialog(QDialog):
    """Dialog to pick a branch to checkout (dropdown of existing branches + OK/Cancel)."""

    def __init__(self, repo_path, parent=None):
        super().__init__(parent)
        self.repo_path = repo_path
        self.setWindowTitle("Checkout Branch")
        self.setMinimumWidth(380)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        current_branch = get_current_branch(self.repo_path)
        if current_branch:
            cur_label = QLabel(f"Current branch: <b>{current_branch}</b>")
            cur_label.setTextFormat(Qt.RichText)
            layout.addWidget(cur_label)

        branch_label = QLabel("Branch name:")
        layout.addWidget(branch_label)

        self.branch_combo = QComboBox()
        self.branch_combo.setEditable(True)
        self.branch_combo.addItem("")
        self.branch_combo.addItems(get_branch_names(self.repo_path))
        if self.branch_combo.lineEdit():
            self.branch_combo.lineEdit().setPlaceholderText("Select or enter a branch name...")
        self.branch_combo.setToolTip("Select a local branch or a <remote>/* branch (creates a local tracking branch).")
        layout.addWidget(self.branch_combo)

        ok_btn = QPushButton("OK")
        ok_btn.setDefault(True)
        ok_btn.setToolTip("Checkout the selected branch.")
        ok_btn.clicked.connect(self.accept)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)

        self.branch_combo.setFocus()

    @property
    def branch_name(self):
        return self.branch_combo.currentText().strip()


class BrowseCommitLogDialog(QDialog):
    """Dialog to pick a commit and how many recent commits to show in the
    read-only commit-log browser. Returns a commit SHA and an integer commit count."""

    def __init__(self, repo_path, parent=None, default_limit=50):
        super().__init__(parent)
        self.repo_path = repo_path
        self.setWindowTitle("Browse Log of a Commit")
        self.setMinimumWidth(420)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        commit_label = QLabel("Commit SHA or ref:")
        layout.addWidget(commit_label)

        self.commit_edit = QLineEdit()
        self.commit_edit.setPlaceholderText("e.g. c9bbbc4, HEAD, master")
        self.commit_edit.setToolTip("A commit SHA, short SHA, or a ref that resolves to a commit.")
        layout.addWidget(self.commit_edit)

        limit_label = QLabel("Number of commits to show:")
        layout.addWidget(limit_label)

        self.limit_spin = QSpinBox()
        self.limit_spin.setRange(1, 1000000)
        self.limit_spin.setValue(default_limit)
        self.limit_spin.setToolTip("How many most-recent commits to load into the browse window.")
        layout.addWidget(self.limit_spin)

        open_btn = QPushButton("Browse Commit Log")
        open_btn.setDefault(True)
        open_btn.setToolTip("Open a read-only viewer of this commit's history.")
        open_btn.clicked.connect(self.accept)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(open_btn)
        layout.addLayout(btn_layout)

        self.commit_edit.setFocus()

    @property
    def commit_id(self):
        return self.commit_edit.text().strip()

    @property
    def commit_limit(self):
        return self.limit_spin.value()


class BrowseFileLogDialog(QDialog):
    """Dialog to pick a file and how many recent commits to show in the
    read-only file-log browser. Returns a repo-relative file path and an
    integer commit count."""

    def __init__(self, repo_path, parent=None, default_limit=50):
        super().__init__(parent)
        self.repo_path = repo_path
        self.setWindowTitle("Browse File Log")
        self.setMinimumWidth(420)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        file_label = QLabel("File path (repo-relative):")
        layout.addWidget(file_label)

        file_row = QHBoxLayout()
        file_row.setSpacing(6)
        self.file_edit = QLineEdit()
        self.file_edit.setPlaceholderText("e.g. lib/app_window.py, README.md")
        self.file_edit.setToolTip("A path relative to the repository root; use Browse... to pick a file.")
        file_row.addWidget(self.file_edit, 1)

        browse_btn = QPushButton("Browse...")
        browse_btn.setToolTip("Pick a file in the repository.")
        browse_btn.clicked.connect(self._pick_file)
        file_row.addWidget(browse_btn)
        layout.addLayout(file_row)

        limit_label = QLabel("Number of commits to show:")
        layout.addWidget(limit_label)

        self.limit_spin = QSpinBox()
        self.limit_spin.setRange(1, 1000000)
        self.limit_spin.setValue(default_limit)
        self.limit_spin.setToolTip("How many most-recent commits touching the file to load.")
        layout.addWidget(self.limit_spin)

        open_btn = QPushButton("Browse File Log")
        open_btn.setDefault(True)
        open_btn.setToolTip("Open a read-only viewer of this file's history.")
        open_btn.clicked.connect(self.accept)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(open_btn)
        layout.addLayout(btn_layout)

        self.file_edit.setFocus()

    def _pick_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Select file to browse", self.repo_path)
        if file_path:
            rel = os.path.relpath(file_path, self.repo_path)
            if rel.startswith(".."):
                QMessageBox.warning(self, "Outside repository",
                                    "Please select a file inside the repository.")
                return
            self.file_edit.setText(rel.replace(os.sep, "/"))

    @property
    def file_path(self):
        return self.file_edit.text().strip()

    @property
    def commit_limit(self):
        return self.limit_spin.value()


class BlameFileDialog(QDialog):
    """Dialog to pick a file for blame viewing."""

    def __init__(self, repo_path, parent=None):
        super().__init__(parent)
        self.repo_path = repo_path
        self.setWindowTitle("Blame a File")
        self.setMinimumWidth(420)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        file_label = QLabel("File path (repo-relative):")
        layout.addWidget(file_label)

        file_row = QHBoxLayout()
        file_row.setSpacing(6)
        self.file_edit = QLineEdit()
        self.file_edit.setPlaceholderText("e.g. lib/app_window.py, README.md")
        self.file_edit.setToolTip("A path relative to the repository root; use Browse... to pick a file.")
        file_row.addWidget(self.file_edit, 1)

        browse_btn = QPushButton("Browse...")
        browse_btn.setToolTip("Pick a file in the repository.")
        browse_btn.clicked.connect(self._pick_file)
        file_row.addWidget(browse_btn)
        layout.addLayout(file_row)

        blame_btn = QPushButton("Blame")
        blame_btn.setDefault(True)
        blame_btn.setToolTip("Open a read-only blame viewer for this file.")
        blame_btn.clicked.connect(self.accept)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(blame_btn)
        layout.addLayout(btn_layout)

        self.file_edit.setFocus()

    def _pick_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Select file to blame", self.repo_path)
        if file_path:
            rel = os.path.relpath(file_path, self.repo_path)
            if rel.startswith(".."):
                QMessageBox.warning(self, "Outside repository",
                                    "Please select a file inside the repository.")
                return
            self.file_edit.setText(rel.replace(os.sep, "/"))

    @property
    def file_path(self):
        return self.file_edit.text().strip()


class ApplyPatchDialog(QDialog):
    """Dialog to pick a patch file and choose whether to commit the changes or
    leave them unstaged in the working tree."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Apply Patch")
        self.setMinimumWidth(440)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        patch_label = QLabel("Patch file:")
        layout.addWidget(patch_label)

        patch_row = QHBoxLayout()
        patch_row.setSpacing(6)
        self.patch_edit = QLineEdit()
        self.patch_edit.setPlaceholderText("e.g. /path/to/change.patch")
        self.patch_edit.setToolTip("A unified-diff or format-patch file to apply.")
        patch_row.addWidget(self.patch_edit, 1)

        browse_btn = QPushButton("Browse...")
        browse_btn.setToolTip("Pick a patch file.")
        browse_btn.clicked.connect(self._pick_patch_file)
        patch_row.addWidget(browse_btn)
        layout.addLayout(patch_row)

        self.commit_cb = QCheckBox("Create a commit from the patch")
        self.commit_cb.setChecked(False)
        self.commit_cb.setToolTip("If checked, the changes are staged and committed using the patch's own message. "
                                  "If unchecked, the changes are left unstaged in the working tree.")
        layout.addWidget(self.commit_cb)

        apply_btn = QPushButton("Apply Patch")
        apply_btn.setDefault(True)
        apply_btn.setToolTip("Apply the selected patch to the repository.")
        apply_btn.clicked.connect(self.accept)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(apply_btn)
        layout.addLayout(btn_layout)

        self.patch_edit.setFocus()

    def _pick_patch_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Select patch file",
                                                   filter="Patch files (*.patch *.diff);;All files (*)")
        if file_path:
            self.patch_edit.setText(file_path)

    @property
    def patch_path(self):
        return self.patch_edit.text().strip()

    @property
    def commit_wanted(self):
        return self.commit_cb.isChecked()


class CreateBranchDialog(QDialog):
    """Dialog to create a local branch at a selected commit."""

    def __init__(self, repo_path, sha, subject="", parent=None):
        super().__init__(parent)
        self.repo_path = repo_path
        self.sha = sha
        self.setWindowTitle("Create Branch Here")
        self.setMinimumWidth(460)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        commit_label = QLabel(f"Create branch at commit: {sha[:12]}")
        commit_label.setStyleSheet("font-weight: bold;")
        layout.addWidget(commit_label)

        if subject:
            subject_label = QLabel(subject)
            subject_label.setWordWrap(True)
            subject_label.setToolTip(subject)
            layout.addWidget(subject_label)

        branch_label = QLabel("New branch name:")
        layout.addWidget(branch_label)

        self.branch_edit = QLineEdit()
        self.branch_edit.setPlaceholderText("e.g. feature/my-branch")
        self.branch_edit.setToolTip(
            "Name for the new local branch. The current branch and HEAD "
            "stay unchanged.")
        layout.addWidget(self.branch_edit)

        self.error_label = QLabel("")
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet("color: #f92672;")
        self.error_label.hide()
        layout.addWidget(self.error_label)

        self.create_btn = QPushButton("Create Branch")
        self.create_btn.setDefault(True)
        self.create_btn.setToolTip("Create the branch at this commit.")
        self.create_btn.clicked.connect(self._on_create)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(self.create_btn)
        layout.addLayout(btn_layout)

        self.branch_edit.setFocus()

    @property
    def branch_name(self):
        return self.branch_edit.text().strip()

    def _show_error(self, message):
        self.error_label.setText(message)
        self.error_label.setVisible(bool(message))
        self.branch_edit.setFocus()

    def _on_create(self):
        name = self.branch_name
        ok, error = validate_branch_name(self.repo_path, name)
        if ok and local_branch_exists(self.repo_path, name):
            ok, error = False, f"Branch '{name}' already exists."
        if not ok:
            self._show_error(error)
            return
        self.accept()


class _BranchNameDelegate(QStyledItemDelegate):
    """Color remote branch names while keeping local branches normal."""

    def __init__(self, is_dark, parent=None):
        super().__init__(parent)
        self._remote_color = (
            QColor("#ffb74d") if is_dark else QColor("#e65100")
        )

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if index.data(Qt.UserRole) and not (
                option.state & QStyle.State_Selected):
            option.palette.setColor(QPalette.Text, self._remote_color)


class BranchesDialog(QDialog):
    """Branch window: switch/browse locals and remotes; rename/delete locals."""

    changed = Signal()
    switch_requested = Signal(str)
    browse_requested = Signal(str)

    def __init__(self, repo_path, font_size=10, font_family=None,
                 can_modify=True, parent=None, can_modify_provider=None):
        super().__init__(parent)
        self.repo_path = repo_path
        self.font_size = font_size
        self.font_family = font_family
        self.can_modify = bool(can_modify)
        self._can_modify_provider = can_modify_provider
        self.branches = []
        self._is_dark = getattr(parent, "is_dark_theme", True)
        self.setWindowTitle("Branches")
        self.setMinimumSize(760, 360)
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        self.header = QLabel()
        self.header.setTextFormat(Qt.RichText)
        self.header.setWordWrap(True)
        self._update_header_text()
        layout.addWidget(self.header)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Current", "Branch", "Tip SHA", "Subject"])
        self.table.setFont(mono_font(self.font_size, family=self.font_family))
        self.table.setItemDelegateForColumn(
            1, _BranchNameDelegate(self._is_dark, self.table))
        if self._is_dark:
            self.table.setStyleSheet("""
                QTableWidget {
                    background-color: #252526;
                    border: 1px solid #3c3c3c;
                    border-radius: 8px;
                    color: #cccccc;
                    gridline-color: #333333;
                }
                QHeaderView::section:hover {
                    background-color: #2d2d30;
                }
                QTableWidget::item { border-bottom: 1px solid #333333; }
                QHeaderView::section {
                    background-color: #252526;
                    color: #cccccc;
                    border: none;
                    border-right: 1px solid #5a5a5a;
                    border-bottom: 1px solid #3c3c3c;
                    padding: 4px;
                }
            """)
        else:
            self.table.setStyleSheet("""
                QTableWidget {
                    background-color: #ffffff;
                    border: 1px solid #ddd;
                    border-radius: 8px;
                    color: #333333;
                    gridline-color: #eeeeee;
                }
                QHeaderView::section:hover {
                    background-color: #f0f0f0;
                }
                QTableWidget::item { border-bottom: 1px solid #eeeeee; }
                QHeaderView::section {
                    background-color: #ffffff;
                    color: #333333;
                    border: none;
                    border-right: 1px solid #c0c0c0;
                    border-bottom: 1px solid #dddddd;
                    padding: 4px;
                }
            """)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive)
        header.setStretchLastSection(True)
        self.table.setColumnWidth(0, 70)
        self.table.setColumnWidth(1, 220)
        self.table.setColumnWidth(2, 100)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        layout.addWidget(self.table)

        self.empty_label = QLabel("No branches found.")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.hide()
        layout.addWidget(self.empty_label)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)
        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.setToolTip("Reload the branch list.")
        self.refresh_btn.clicked.connect(self.refresh)
        self.switch_btn = QPushButton("Switch to")
        self.switch_btn.setToolTip(
            "Switch to the selected branch. Remote branches create a local "
            "tracking branch. Uses the normal checkout safety checks and "
            "clears undo/redo history for the old branch.")
        self.switch_btn.clicked.connect(self._on_switch)
        self.browse_btn = QPushButton("Browse branch")
        self.browse_btn.setToolTip(
            "Open the selected branch in a read-only history window.")
        self.browse_btn.clicked.connect(self._on_browse)
        self.rename_btn = QPushButton("Rename…")
        self.rename_btn.setToolTip("Rename the selected local branch.")
        self.rename_btn.clicked.connect(self._on_rename)
        self.delete_btn = QPushButton("Delete Branch")
        self.delete_btn.setToolTip(
            "Delete the selected local branch. The current branch cannot "
            "be deleted.")
        self.delete_btn.clicked.connect(self._on_delete)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.reject)
        btn_row.addWidget(self.refresh_btn)
        btn_row.addWidget(self.switch_btn)
        btn_row.addWidget(self.browse_btn)
        btn_row.addStretch()
        btn_row.addWidget(self.rename_btn)
        btn_row.addWidget(self.delete_btn)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

        self.switch_btn.setEnabled(False)
        self.browse_btn.setEnabled(False)
        self.rename_btn.setEnabled(False)
        self.delete_btn.setEnabled(False)

    def _update_header_text(self):
        header_text = (
            "Local and remote-tracking branches in this repository. Local "
            "branches can be switched, renamed, or deleted; remote branches "
            "can be browsed or checked out as local tracking branches. The "
            "current branch cannot be deleted."
        )
        if not self.can_modify:
            header_text += (
                "<br><i>Rename, delete, and switch are disabled in read-only "
                "mode or while a rebase is in progress. Browsing remains "
                "available.</i>"
            )
        self.header.setText(header_text)

    def set_can_modify(self, can_modify):
        can_modify = bool(can_modify)
        changed = can_modify != self.can_modify
        self.can_modify = can_modify
        if changed:
            self._update_header_text()
        self._update_buttons()

    def refresh_state(self):
        """Refresh branch list and modify permissions when activated/shown."""
        if self._can_modify_provider is not None:
            self.set_can_modify(self._can_modify_provider())
        self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh_state()

    def changeEvent(self, event):
        if event.type() == QEvent.WindowActivate:
            self.refresh_state()
        super().changeEvent(event)

    def _selected_name(self):
        selected = self.selected_branch
        return selected["name"] if selected else None

    @property
    def selected_branch(self):
        if not self.branches:
            return None
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        row = rows[0].row()
        if 0 <= row < len(self.branches):
            return self.branches[row]
        return None

    def _select_branch(self, name):
        for row, branch in enumerate(self.branches):
            if branch["name"] == name:
                self.table.selectRow(row)
                return True
        return False

    def refresh(self, select_name=None):
        previous = select_name if select_name is not None else self._selected_name()
        self.branches = list_branches(self.repo_path)
        self.table.blockSignals(True)
        try:
            self.table.setRowCount(len(self.branches))
            for row, branch in enumerate(self.branches):
                values = [
                    "●" if branch["is_current"] else "",
                    branch["name"],
                    branch["sha"],
                    branch["subject"],
                ]
                for col, value in enumerate(values):
                    item = QTableWidgetItem(value)
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                    if col == 0:
                        item.setTextAlignment(Qt.AlignCenter)
                    if col == 1:
                        item.setData(Qt.UserRole, bool(branch.get("is_remote")))
                    self.table.setItem(row, col, item)
        finally:
            self.table.blockSignals(False)
        has_branches = bool(self.branches)
        self.table.setVisible(has_branches)
        self.empty_label.setVisible(not has_branches)
        self.table.clearSelection()
        target = previous
        if target is None or not any(
                b["name"] == target for b in self.branches):
            target = self.branches[0]["name"] if self.branches else None
        if target is not None:
            self._select_branch(target)
        self._update_buttons()

    def _update_buttons(self, *_args):
        selected = self.selected_branch
        has_selected = selected is not None
        is_remote = bool(selected and selected.get("is_remote"))
        is_current = bool(selected and selected.get("is_current"))
        self.switch_btn.setEnabled(
            self.can_modify and has_selected and not is_current)
        self.browse_btn.setEnabled(has_selected)
        self.rename_btn.setEnabled(
            self.can_modify and has_selected and not is_remote)
        self.delete_btn.setEnabled(
            self.can_modify and has_selected and not is_current
            and not is_remote)

    def _on_switch(self):
        selected = self.selected_branch
        if not self.can_modify or not selected or selected["is_current"]:
            return
        self.switch_requested.emit(selected["name"])

    def _on_browse(self):
        selected = self.selected_branch
        if selected:
            self.browse_requested.emit(selected["name"])

    def _on_rename(self):
        selected = self.selected_branch
        if not selected or selected.get("is_remote"):
            return
        old_name = selected["name"]
        new_name = old_name
        while True:
            text, ok = QInputDialog.getText(
                self, "Rename Branch",
                f"Rename local branch '{old_name}' to:", text=new_name)
            if not ok:
                return
            new_name = text.strip()
            valid, error = validate_branch_name(self.repo_path, new_name)
            if not valid:
                QMessageBox.warning(self, "Rename Branch", error)
                continue
            if new_name == old_name:
                QMessageBox.warning(
                    self, "Rename Branch",
                    "New branch name must be different from the current name.")
                continue
            if local_branch_exists(self.repo_path, new_name):
                QMessageBox.warning(
                    self, "Rename Branch",
                    f"Branch '{new_name}' already exists.")
                continue
            break
        ok, error = rename_branch(self.repo_path, old_name, new_name)
        if not ok:
            QMessageBox.critical(
                self, "Rename Branch Failed",
                f"Could not rename branch '{old_name}'.\n\n{error}")
            return
        self.refresh(select_name=new_name)
        self.changed.emit()

    def _on_delete(self):
        selected = self.selected_branch
        if not selected or selected["is_current"] or selected.get("is_remote"):
            return
        name = selected["name"]
        sha = selected["sha"]
        answer = QMessageBox.question(
            self, "Delete Branch",
            f"Delete local branch '{name}' at {sha}?\n\n"
            "This cannot be undone.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        ok, error = delete_branch(self.repo_path, name)
        if not ok:
            lower = error.lower()
            if "not fully merged" in lower or "not merged" in lower:
                answer = QMessageBox.warning(
                    self, "Force Delete Branch",
                    f"Branch '{name}' is not fully merged.\n\n"
                    "Force delete it? This can discard unmerged commits.",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
                )
                if answer != QMessageBox.Yes:
                    return
                ok, error = delete_branch(
                    self.repo_path, name, force=True)
            if not ok:
                QMessageBox.critical(
                    self, "Delete Branch Failed",
                    f"Could not delete branch '{name}'.\n\n{error}")
                return
        self.refresh()
        self.changed.emit()


class TagCommitDialog(QDialog):
    """Dialog to create a git tag (lightweight or annotated) on a commit."""

    def __init__(self, sha, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tag Commit")
        self.setMinimumWidth(440)
        self.setMinimumHeight(260)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        sha_label = QLabel(f"Tagging commit: {sha[:12]}")
        sha_label.setStyleSheet("font-weight: bold;")
        layout.addWidget(sha_label)

        tag_label = QLabel("Tag name:")
        layout.addWidget(tag_label)

        self.tag_edit = QLineEdit()
        self.tag_edit.setPlaceholderText("e.g. v1.2.3")
        self.tag_edit.setToolTip("Name for the git tag (e.g. v1.0.0, release-20240101).")
        layout.addWidget(self.tag_edit)

        self.annotate_cb = QCheckBox("Annotate")
        self.annotate_cb.setChecked(False)
        self.annotate_cb.setToolTip("If checked, creates an annotated tag with a message.")
        self.annotate_cb.toggled.connect(self._on_annotate_toggled)
        layout.addWidget(self.annotate_cb)

        self.msg_edit = QTextEdit()
        self.msg_edit.setAcceptRichText(False)
        self.msg_edit.setPlaceholderText("Annotation message (optional)")
        self.msg_edit.setToolTip("Message for an annotated tag. Ignored if 'Annotate' is unchecked.")
        self.msg_edit.setEnabled(False)
        self.msg_edit.setMinimumHeight(80)
        layout.addWidget(self.msg_edit)

        tag_btn = QPushButton("Create Tag")
        tag_btn.setDefault(True)
        tag_btn.setToolTip("Create the git tag.")
        tag_btn.clicked.connect(self.accept)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(tag_btn)
        layout.addLayout(btn_layout)

        self.tag_edit.setFocus()

    def _on_annotate_toggled(self, checked):
        self.msg_edit.setEnabled(checked)
        if checked:
            self.msg_edit.setFocus()

    @property
    def tag_name(self):
        return self.tag_edit.text().strip()

    @property
    def annotated(self):
        return self.annotate_cb.isChecked()

    @property
    def message(self):
        return self.msg_edit.toPlainText().strip()


class MergeBaseDialog(QDialog):
    """Dialog to pick the branch to compare against the current branch's merge-base.
    Shows the current branch first, then a "VS" label, then a branch pulldown."""

    def __init__(self, repo_path, parent=None):
        super().__init__(parent)
        self.repo_path = repo_path
        self.setWindowTitle("Find Merge-base")
        self.setMinimumWidth(380)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        cur_label = QLabel("Current branch:")
        layout.addWidget(cur_label)

        current = get_current_branch(repo_path) or "HEAD (detached)"
        self.current_branch_label = QLabel(current)
        cur_font = self.current_branch_label.font()
        cur_font.setBold(True)
        self.current_branch_label.setFont(cur_font)
        layout.addWidget(self.current_branch_label)

        vs_label = QLabel("VS")
        vs_label.setStyleSheet("font-size: 13px; color: gray;")
        layout.addWidget(vs_label)

        other_label = QLabel("Compare with branch:")
        layout.addWidget(other_label)

        self.branch_combo = QComboBox()
        self.branch_combo.setEditable(True)
        self.branch_combo.addItem("")
        self.branch_combo.addItems(get_branch_names(repo_path))
        if self.branch_combo.lineEdit():
            self.branch_combo.lineEdit().setPlaceholderText("e.g. upstream/main, origin/dev, master")
        self.branch_combo.setToolTip("Pick the branch to find the merge-base against.")
        layout.addWidget(self.branch_combo)

        find_btn = QPushButton("Find")
        find_btn.setDefault(True)
        find_btn.setToolTip("Find the merge-base of the current branch and the selected branch.")
        find_btn.clicked.connect(self.accept)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(find_btn)
        layout.addLayout(btn_layout)

        self.branch_combo.setFocus()

    @property
    def branch_name(self):
        return self.branch_combo.currentText().strip()


class MergeBaseResultDialog(QDialog):
    """Shows the computed merge-base SHA with a copy-to-clipboard button and an
    OK button (styled like StashNoticeDialog)."""

    def __init__(self, text, sha, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Merge-base Found")
        self.setMinimumWidth(480)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        label = QLabel(text)
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(label)

        copy_btn = QPushButton("Copy SHA to clipboard")
        copy_btn.setToolTip("Copy the full merge-base SHA to the clipboard.")
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(sha))

        ok_btn = QPushButton("OK")
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self.accept)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(copy_btn)
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)


class RefTargetDialog(QDialog):
    """Ref picker with a live detail panel: pick a branch from the combo or
    type any tag / SHA / HEAD~n, and the panel below shows the short SHA,
    subject, age and ahead/behind vs the current branch. OK stays disabled
    until the text resolves to a commit, so a typo can never reach a git
    command."""

    def __init__(self, repo_path, title, label_text, ok_text="OK",
                 exclude_current=True, parent=None):
        super().__init__(parent)
        self.repo_path = repo_path
        self.setWindowTitle(title)
        self.setMinimumWidth(480)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        prompt = QLabel(label_text)
        layout.addWidget(prompt)

        self.ref_combo = QComboBox()
        self.ref_combo.setEditable(True)
        self.ref_combo.addItem("")
        current = get_current_branch(repo_path)
        for name in get_branch_names(repo_path):
            if exclude_current and name == current:
                continue
            self.ref_combo.addItem(name)
        if self.ref_combo.lineEdit():
            self.ref_combo.lineEdit().setPlaceholderText(
                "e.g. feature/login, upstream/main, v1.2.3, or a commit SHA")
        self.ref_combo.setToolTip("Pick a branch, or type any tag, SHA, or HEAD~n.")
        layout.addWidget(self.ref_combo)

        self.detail_label = QLabel()
        self.detail_label.setWordWrap(True)
        layout.addWidget(self.detail_label)

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(150)
        self._debounce.timeout.connect(self._validate)

        self.ok_btn = QPushButton(ok_text)
        self.ok_btn.setDefault(True)
        self.ok_btn.clicked.connect(self.accept)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(self.ok_btn)
        layout.addLayout(btn_layout)

        self.ref_combo.editTextChanged.connect(self._schedule_validate)
        self.ref_combo.currentIndexChanged.connect(self._schedule_validate)
        self.ref_combo.setFocus()

        self._validate()

    @property
    def ref(self):
        return self.ref_combo.currentText().strip()

    def accept(self):
        self._debounce.stop()
        self._validate()
        if not self.ok_btn.isEnabled():
            return
        super().accept()

    def _schedule_validate(self, *_):
        self._debounce.start()

    def _set_detail(self, text, style):
        self.detail_label.setText(text)
        self.detail_label.setStyleSheet(style)

    def _validate(self):
        text = self.ref
        if not text:
            self._set_detail(
                "Type or pick a branch, tag, or commit SHA.",
                "color: gray; font-size: 13px;")
            self.ok_btn.setEnabled(False)
            return
        if not commit_exists(self.repo_path, text):
            self._set_detail(
                f"'{text}' is not a valid ref",
                "color: #c0392b; font-size: 13px;")
            self.ok_btn.setEnabled(False)
            return
        self._set_detail(self._fetch_detail(text), "font-size: 13px;")
        self.ok_btn.setEnabled(True)

    def _fetch_detail(self, ref):
        """One line of detail (short sha, subject, age) plus, when the ref and
        HEAD differ, an ahead/behind line. Conservative: any failure just
        falls back to showing the ref as typed."""
        import subprocess
        try:
            result = subprocess.run(
                ["git", "log", "-1", "--format=%h%x1f%s%x1f%cr", f"{ref}^{{commit}}"],
                cwd=self.repo_path, capture_output=True, text=True,
                encoding="utf-8", errors="replace")
            fields = result.stdout.rstrip("\n").split("\x1f")
            if result.returncode != 0 or len(fields) != 3:
                return ref
            short_sha, subject, age = fields
            line = f"{short_sha} \u2014 {subject} ({age})"
            counts = subprocess.run(
                ["git", "rev-list", "--left-right", "--count", f"HEAD...{ref}^{{commit}}"],
                cwd=self.repo_path, capture_output=True, text=True,
                encoding="utf-8", errors="replace")
            if counts.returncode == 0:
                nums = counts.stdout.split()
                if len(nums) == 2:
                    left, right = int(nums[0]), int(nums[1])
                    if left == 0 and right == 0:
                        line += "\nmatches current branch tip"
                    else:
                        line += (f"\nyour branch: \u2191 {left} ahead \u00b7 "
                                 f"\u2193 {right} behind of this ref")
            return line
        except Exception:
            return ref


class OpenFileAtRefDialog(QDialog):
    """Dialog to open a file at a specific commit/branch/tag.
    User enters a SHA/branch/HEAD, types or browses for a file, and opens
    it with the system default application."""

    def __init__(self, repo_path, parent=None):
        super().__init__(parent)
        self.repo_path = repo_path
        self.selected_file = None
        self.resolved_sha = None
        self.setWindowTitle("Open File at Commit")
        self.setMinimumWidth(550)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        # SHA / branch / tag input
        ref_label = QLabel("Commit / Branch / Tag:")
        layout.addWidget(ref_label)

        self.ref_combo = QComboBox()
        self.ref_combo.setEditable(True)
        self.ref_combo.addItem("HEAD")
        self.ref_combo.addItems(get_branch_names(self.repo_path))
        if self.ref_combo.lineEdit():
            self.ref_combo.lineEdit().setPlaceholderText("e.g. HEAD, main, abc1234, v1.0")
        layout.addWidget(self.ref_combo)

        # File input
        file_label = QLabel("File:")
        layout.addWidget(file_label)

        file_layout = QHBoxLayout()
        self.file_edit = QLineEdit()
        self.file_edit.setPlaceholderText("e.g. src/main.c, README.md")
        file_layout.addWidget(self.file_edit)

        browse_btn = QPushButton("Browse…")
        browse_btn.setToolTip("List files at the selected commit and pick one.")
        browse_btn.clicked.connect(self._browse_file)
        file_layout.addWidget(browse_btn)
        layout.addLayout(file_layout)

        # Buttons
        open_btn = QPushButton("Open with Default App")
        open_btn.setDefault(True)
        open_btn.clicked.connect(self._on_open)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(open_btn)
        layout.addLayout(btn_layout)

        self.ref_combo.setFocus()

    def _browse_file(self):
        """Show a file picker populated with files at the given ref."""
        ref = self.ref_combo.currentText().strip()
        if not ref:
            QMessageBox.warning(self, "No ref", "Please enter a commit, branch, or tag first.")
            return

        try:
            import subprocess
            result = subprocess.run(
                ["git", "ls-tree", "-r", "--name-only", ref],
                cwd=self.repo_path, capture_output=True, text=True,
                encoding='utf-8', errors='replace'
            )
            if result.returncode != 0:
                QMessageBox.critical(self, "Invalid Ref",
                                     f"'{ref}' does not resolve to a valid commit.\n\n{result.stderr}")
                return
            files = [f for f in result.stdout.strip().split('\n') if f.strip()]
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not list files: {e}")
            return

        # Simple selection dialog
        from PySide6.QtWidgets import (
            QDialog,
            QDialogButtonBox,
            QListWidget,
        )
        pick = QDialog(self)
        pick.setWindowTitle(f"Select file at {ref}")
        pick.setMinimumSize(500, 400)
        pick_layout = QVBoxLayout(pick)

        search = QLineEdit()
        search.setPlaceholderText("Type to filter…")
        pick_layout.addWidget(search)

        lst = QListWidget()
        for f in files:
            lst.addItem(f)
        pick_layout.addWidget(lst)

        def filter_list(text):
            lst.clear()
            term = text.lower()
            for f in files:
                if term in f.lower():
                    lst.addItem(f)
        search.textChanged.connect(filter_list)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(pick.accept)
        buttons.rejected.connect(pick.reject)
        pick_layout.addWidget(buttons)

        if pick.exec() == QDialog.Accepted and lst.currentItem():
            self.file_edit.setText(lst.currentItem().text())

    def _on_open(self):
        """Resolve the ref and accept with the file path."""
        filepath = self.file_edit.text().strip()
        if not filepath:
            QMessageBox.information(self, "No file", "Please enter or browse for a file.")
            return

        ref = self.ref_combo.currentText().strip()
        if not ref:
            QMessageBox.warning(self, "No ref", "Please enter a commit, branch, or tag.")
            return

        # Resolve ref to SHA
        try:
            import subprocess
            result = subprocess.run(
                ["git", "rev-parse", ref],
                cwd=self.repo_path, capture_output=True, text=True,
                encoding='utf-8', errors='replace'
            )
            if result.returncode != 0:
                QMessageBox.critical(self, "Invalid Ref",
                                     f"'{ref}' does not resolve.\n\n{result.stderr}")
                return
            self.resolved_sha = result.stdout.strip()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not resolve ref: {e}")
            return

        self.selected_file = filepath
        self.accept()


class DiffFileAtRefDialog(QDialog):
    """Dialog to diff a file against a different version.

    Two group boxes:
    - Source file: read-only path, radio buttons for HEAD vs selected-commit version.
    - Destination file: ref combo + editable file path.

    Two Run buttons:
    - Run Git Difftool: always enabled (uses temp files + git difftool).
    - External Difftool: enabled only when source == HEAD or file unchanged,
      and a custom difftool command is configured via External Tools Integration.
    """

    def __init__(self, repo_path, filepath, selected_sha, head_sha, parent=None):
        super().__init__(parent)
        self.repo_path = repo_path
        self.filepath = filepath
        self.selected_sha = selected_sha
        self.head_sha = head_sha
        self.resolved_sha = None
        self.selected_file = None
        self.use_direct = False

        self.setWindowTitle("Diff File against Different Version")
        self.setMinimumWidth(600)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        # --- Source file group ---
        src_group = QGroupBox("Source file")
        src_layout = QVBoxLayout(src_group)

        self.src_path_label = QLabel(filepath)
        self.src_path_label.setStyleSheet("font-weight: bold;")
        src_layout.addWidget(self.src_path_label)

        self.src_radio_group = QButtonGroup(self)
        # Check if file actually differs between selected commit and HEAD
        file_changed = True
        if selected_sha != head_sha:
            try:
                import subprocess
                r = subprocess.run(
                    ["git", "diff", "--name-only", selected_sha, head_sha, "--", filepath],
                    cwd=self.repo_path, capture_output=True, text=True,
                    encoding='utf-8', errors='replace')
                file_changed = bool(r.stdout.strip())
            except Exception:
                pass
        if file_changed and selected_sha != head_sha:
            self.src_selected_radio = QRadioButton(f"Version at selected commit ({selected_sha[:8]})")
            self.src_head_radio = QRadioButton(f"HEAD version ({head_sha[:8]})")
            self.src_selected_radio.setChecked(True)
            self.src_radio_group.addButton(self.src_selected_radio, 0)
            self.src_radio_group.addButton(self.src_head_radio, 1)
            self.src_selected_radio.toggled.connect(lambda: self._update_direct_enabled())
            src_layout.addWidget(self.src_selected_radio)
            src_layout.addWidget(self.src_head_radio)
        else:
            # File is same as HEAD — source is the repo file, no radio needed
            same_label = QLabel(f"File unchanged since {selected_sha[:8]} — identical to HEAD, using repo file")
            same_label.setStyleSheet("color: gray;")
            src_layout.addWidget(same_label)
            # Fake the HEAD radio as checked for downstream logic
            self.src_selected_radio = QRadioButton("Version at selected commit")
            self.src_head_radio = QRadioButton("HEAD version")
            self.src_head_radio.setChecked(True)
            self.src_radio_group.addButton(self.src_selected_radio, 0)
            self.src_radio_group.addButton(self.src_head_radio, 1)
            self.src_selected_radio.setVisible(False)
            self.src_head_radio.setVisible(False)
        layout.addWidget(src_group)

        # --- Destination file group ---
        dst_group = QGroupBox("Destination file")
        dst_layout = QVBoxLayout(dst_group)

        ref_row = QHBoxLayout()
        ref_row.addWidget(QLabel("Commit / Branch / Tag / SHA:"))
        self.ref_combo = QComboBox()
        self.ref_combo.setEditable(True)
        self.ref_combo.addItems(get_branch_names(self.repo_path))
        try:
            import subprocess
            result = subprocess.run(
                ["git", "tag", "-l"], cwd=self.repo_path,
                capture_output=True, text=True, encoding='utf-8', errors='replace')
            if result.returncode == 0:
                tags = [t.strip() for t in result.stdout.strip().split('\n') if t.strip()]
                if tags:
                    self.ref_combo.insertSeparator(self.ref_combo.count())
                    self.ref_combo.addItems(tags)
        except Exception:
            pass
        if self.ref_combo.lineEdit():
            self.ref_combo.lineEdit().setPlaceholderText("e.g. HEAD, main, abc1234, v1.0")
        ref_row.addWidget(self.ref_combo, 1)
        dst_layout.addLayout(ref_row)

        file_row = QHBoxLayout()
        file_row.addWidget(QLabel("File path:"))
        self.file_edit = QLineEdit(filepath)
        self.file_edit.setPlaceholderText("Path to the file (e.g. src/main.py)")
        file_row.addWidget(self.file_edit, 1)
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self._on_browse)
        file_row.addWidget(browse_btn)
        dst_layout.addLayout(file_row)

        layout.addWidget(dst_group)

        # --- Buttons ---
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        self.direct_btn = QPushButton("External Difftool")
        self.direct_btn.setToolTip(self._direct_tooltip())
        self.direct_btn.clicked.connect(self._on_direct)
        btn_layout.addWidget(self.direct_btn)

        self.difftool_btn = QPushButton("Run Git Difftool")
        self.difftool_btn.setDefault(True)
        self.difftool_btn.setToolTip(
            "Extract the selected file versions temporarily and open them "
            "using git difftool.")
        self.difftool_btn.clicked.connect(self._on_difftool)
        btn_layout.addWidget(self.difftool_btn)
        layout.addLayout(btn_layout)

        self._update_direct_enabled()
        self.ref_combo.setFocus()

    def _direct_tooltip(self):
        if self.direct_btn.isChecked() if hasattr(self.direct_btn, 'isChecked') else False:
            return ""
        return (
            "Direct comparison is unavailable because this file has changed "
            "after the selected commit, or the working tree has local modifications."
        )

    def _update_direct_enabled(self):
        """Enable 'External Difftool' only when source is HEAD or file unchanged."""
        from lib.git_helpers import (
            is_file_unchanged_between,
            is_file_working_tree_clean,
        )

        source_is_head = self.src_head_radio.isChecked()
        if source_is_head:
            # Source is HEAD — the repo file IS the source version
            self.direct_btn.setEnabled(True)
            self.direct_btn.setToolTip(
                "Compare the current repository file directly with the "
                "selected version using Git's configured difftool.")
            return

        # Source is the selected commit — check if file is unchanged to HEAD
        # and working tree is clean
        unchanged = is_file_unchanged_between(
            self.repo_path, self.filepath, self.selected_sha, self.head_sha)
        clean = is_file_working_tree_clean(self.repo_path, self.filepath)

        if unchanged and clean:
            self.direct_btn.setEnabled(True)
            self.direct_btn.setToolTip(
                "Compare the current repository file directly with the "
                "selected version using Git's configured difftool.")
        else:
            self.direct_btn.setEnabled(False)
            reason = []
            if not unchanged:
                reason.append("this file has changed after the selected commit")
            if not clean:
                reason.append("the working tree has local modifications")
            self.direct_btn.setToolTip(
                "Direct comparison is unavailable because " + " and ".join(reason) + ".")

    def _on_browse(self):
        ref = self.ref_combo.currentText().strip()
        if not ref:
            QMessageBox.information(self, "No ref",
                                    "Enter a commit, branch, or tag first.")
            return
        try:
            import subprocess
            result = subprocess.run(
                ["git", "ls-tree", "-r", "--name-only", ref],
                cwd=self.repo_path, capture_output=True, text=True,
                encoding='utf-8', errors='replace')
            if result.returncode != 0:
                QMessageBox.critical(self, "Invalid Ref",
                                     f"'{ref}' does not resolve to a valid commit.\n\n{result.stderr}")
                return
            files = [f for f in result.stdout.strip().split('\n') if f.strip()]
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not list files: {e}")
            return

        from PySide6.QtWidgets import (
            QDialog as _D,
            QDialogButtonBox,
            QListWidget,
        )
        pick = _D(self)
        pick.setWindowTitle(f"Select file at {ref}")
        pick.setMinimumSize(500, 400)
        pick_layout = QVBoxLayout(pick)

        search = QLineEdit()
        search.setPlaceholderText("Type to filter...")
        pick_layout.addWidget(search)

        lst = QListWidget()
        for f in files:
            lst.addItem(f)
        pick_layout.addWidget(lst)

        def filter_list(text):
            lst.clear()
            term = text.lower()
            for f in files:
                if term in f.lower():
                    lst.addItem(f)
        search.textChanged.connect(filter_list)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(pick.accept)
        buttons.rejected.connect(pick.reject)
        pick_layout.addWidget(buttons)

        if pick.exec() == _D.Accepted and lst.currentItem():
            self.file_edit.setText(lst.currentItem().text())

    def _resolve_ref(self):
        """Resolve the destination ref to a SHA. Returns True on success."""
        ref = self.ref_combo.currentText().strip()
        if not ref:
            QMessageBox.warning(self, "No ref", "Please enter a commit, branch, or tag.")
            return False

        filepath = self.file_edit.text().strip()
        if not filepath:
            QMessageBox.information(self, "No file", "Please enter or browse for a file.")
            return False

        import subprocess
        try:
            result = subprocess.run(
                ["git", "rev-parse", ref],
                cwd=self.repo_path, capture_output=True, text=True,
                encoding='utf-8', errors='replace')
            if result.returncode != 0:
                QMessageBox.critical(self, "Invalid Ref",
                                     f"'{ref}' does not resolve.\n\n{result.stderr}")
                return False
            self.resolved_sha = result.stdout.strip()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not resolve ref: {e}")
            return False

        source_sha = self.head_sha if self.src_head_radio.isChecked() else self.selected_sha
        if self.resolved_sha == source_sha:
            QMessageBox.information(self, "Same version",
                                    "Source and destination are the same version.")
            return False

        # Check if file content is identical even at different SHAs
        filepath = self.file_edit.text().strip()
        try:
            src_content = subprocess.run(
                ["git", "show", f"{source_sha}:{filepath}"],
                cwd=self.repo_path, capture_output=True, text=True,
                encoding='utf-8', errors='replace')
            dst_content = subprocess.run(
                ["git", "show", f"{self.resolved_sha}:{filepath}"],
                cwd=self.repo_path, capture_output=True, text=True,
                encoding='utf-8', errors='replace')
            if src_content.returncode == 0 and dst_content.returncode == 0:
                if src_content.stdout == dst_content.stdout:
                    QMessageBox.information(
                        self, "Files are identical",
                        f"The file '{filepath}' is identical at both versions.\n\n"
                        f"  Source:      {source_sha[:8]}\n"
                        f"  Destination: {self.resolved_sha[:8]}\n\n"
                        "There is nothing to diff.")
                    return False
        except Exception:
            pass

        # Verify file exists at the target ref
        try:
            check = subprocess.run(
                ["git", "ls-tree", self.resolved_sha, "--", filepath],
                cwd=self.repo_path, capture_output=True, text=True,
                encoding='utf-8', errors='replace')
            if check.returncode != 0 or not check.stdout.strip():
                QMessageBox.critical(
                    self, "File not found",
                    f"'{filepath}' does not exist at {ref} ({self.resolved_sha[:8]}).\n\n"
                    "Use Browse... to select the correct file at that version.")
                return False
        except Exception:
            pass

        self.selected_file = filepath
        return True

    def _check_difftool(self):
        """Check if difftool is configured. Returns True if ok or user confirms."""
        from lib.git_helpers import get_difftool_name
        name = get_difftool_name(self.repo_path)
        if not name:
            reply = QMessageBox.question(
                self, "Difftool not configured",
                "No difftool is configured (diff.tool is not set).\n\n"
                "git difftool will fall back to vimdiff.\n\n"
                "Configure one first, e.g.:\n"
                "  git config --global diff.tool meld\n"
                "  git config --global difftool.prompt false\n\n"
                "Continue anyway?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            return reply == QMessageBox.Yes
        return True

    def _on_difftool(self):
        """Run difftool using temp files (extracted versions)."""
        if not self._resolve_ref():
            return
        if not self._check_difftool():
            return
        self.use_direct = False
        self.accept()

    def _on_direct(self):
        """Run external diff tool (repo file vs target ref)."""
        from lib.settings_store import tool_settings
        settings = tool_settings()
        mode = settings.value("difftool/mode", "none")
        if mode == "none":
            QMessageBox.information(
                self, "Diff tool not configured",
                "No external diff tool is configured.\n\n"
                "Open Configure > External Tools Integration "
                "to set up your preferred diff tool.")
            return
        if not self._resolve_ref():
            return
        self.use_direct = True
        self.accept()
