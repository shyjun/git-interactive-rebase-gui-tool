"""Preview-only Preferences window.

This is a UI scaffold for reviewing the sidebar/category layout. Controls
display representative defaults but are intentionally not connected to
settings persistence or the main window yet.
"""

# pyrefly: ignore [missing-import]
from PySide6.QtCore import QSize, Qt
# pyrefly: ignore [missing-import]
from PySide6.QtGui import QFont
# pyrefly: ignore [missing-import]
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFontComboBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)


class SettingsDialog(QDialog):
    """Sidebar-based Settings/Preferences preview."""

    CATEGORIES = (
        "Appearance",
        "Commit",
        "External Tools",
        "Updates",
        "Repository",
        "Advanced",
    )

    VISIBILITY_OPTIONS = (
        ("Show Origin", False, "Show origin markers."),
        ("Show Rebase", False, "Show rebase markers."),
        ("Show Multi-Select", True,
         "Show controls for squashing, marking, dropping, or moving commits."),
        ("Show Local Branches", True, "Show local branch markers."),
        ("Show Tags", False, "Show tag markers."),
        ("Show Stats", True, "Show per-commit line stats."),
        ("Show Date", True, "Show commit dates."),
        ("Show Author", True, "Show commit author names."),
        ("Show Diffs", True, "Show or hide the right-side diff panel."),
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Preferences")
        self.setModal(True)
        self.resize(860, 610)
        self.setMinimumSize(720, 500)

        root = QHBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(14)

        self.sidebar = QListWidget()
        self.sidebar.setFixedWidth(175)
        self.sidebar.setSelectionMode(QAbstractItemView.SingleSelection)
        self.sidebar.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.sidebar.setUniformItemSizes(True)
        root.addWidget(self.sidebar)

        right = QVBoxLayout()
        right.setSpacing(12)

        self.stack = QStackedWidget()
        right.addWidget(self.stack, 1)

        # Pages are built in the same order as CATEGORIES.
        self._build_appearance_page()
        self._build_commit_page()
        self._build_external_tools_page()
        self._build_updates_page()
        self._build_repository_page()
        self._build_advanced_page()

        self.sidebar.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.sidebar.setCurrentRow(0)

        button_row = QHBoxLayout()
        button_row.addStretch()

        self.cancel_btn = QPushButton("Cancel")
        self.apply_btn = QPushButton("Apply")
        self.ok_btn = QPushButton("OK")
        self.ok_btn.setDefault(True)
        for btn in (self.cancel_btn, self.apply_btn, self.ok_btn):
            btn.setMinimumWidth(96)
            btn.setMinimumHeight(34)
            btn.setProperty("class", "dialog-btn")
        self.apply_btn.setProperty("class", "dialog-btn-secondary")
        self.cancel_btn.setProperty("class", "dialog-btn-secondary")

        self.cancel_btn.clicked.connect(self.reject)
        self.ok_btn.clicked.connect(self.accept)
        # Apply is intentionally a no-op in this preview scaffold.

        button_row.addWidget(self.cancel_btn)
        button_row.addWidget(self.apply_btn)
        button_row.addWidget(self.ok_btn)
        right.addLayout(button_row)

        root.addLayout(right, 1)

    # ------------------------------------------------------------------ #
    # Page/layout helpers
    # ------------------------------------------------------------------ #
    def _add_page(self, category, title, subtitle=""):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(6, 4, 12, 12)
        layout.setSpacing(12)

        title_label = QLabel(title)
        title_label.setStyleSheet("font-size: 16px; font-weight: bold;")
        layout.addWidget(title_label)

        if subtitle:
            subtitle_label = QLabel(subtitle)
            subtitle_label.setWordWrap(True)
            subtitle_label.setStyleSheet(
                "font-weight: normal; color: gray; font-size: 11px;")
            layout.addWidget(subtitle_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(page)

        # Explicit row height avoids QSS item padding collapsing rows together
        # on some platform styles/scaling factors.
        item = QListWidgetItem(category)
        item.setSizeHint(QSize(0, 38))
        self.sidebar.addItem(item)
        self.stack.addWidget(scroll)
        return layout

    @staticmethod
    def _group_box(title):
        box = QGroupBox(title)
        box_layout = QVBoxLayout(box)
        box_layout.setContentsMargins(12, 10, 12, 12)
        box_layout.setSpacing(8)
        return box, box_layout

    @staticmethod
    def _hint(text):
        label = QLabel(text)
        label.setWordWrap(True)
        label.setStyleSheet(
            "font-weight: normal; color: gray; font-size: 11px;")
        return label

    @staticmethod
    def _indent(widget, left=22):
        widget.setContentsMargins(left, 0, 0, 0)
        return widget

    # ------------------------------------------------------------------ #
    # Appearance
    # ------------------------------------------------------------------ #
    def _build_appearance_page(self):
        layout = self._add_page(
            "Appearance",
            "Appearance",
            "Customize the window look and which interface controls are shown.",
        )

        appearance_box, appearance_layout = self._group_box("Theme & Font")
        form = QGridLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)

        form.addWidget(QLabel("Theme"), 0, 0)
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Light", "Dark"])
        self.theme_combo.setMinimumWidth(180)
        form.addWidget(self.theme_combo, 0, 1)

        form.addWidget(QLabel("Font"), 1, 0)
        self.font_combo = QFontComboBox()
        self.font_combo.setFontFilters(QFontComboBox.MonospacedFonts)
        self.font_combo.setCurrentFont(QFont("Monospace", 10))
        form.addWidget(self.font_combo, 1, 1)

        form.addWidget(QLabel("Font Size"), 2, 0)
        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(6, 32)
        self.font_size_spin.setValue(10)
        self.font_size_spin.setFixedWidth(80)
        font_size_row = QHBoxLayout()
        font_size_row.addWidget(self.font_size_spin)
        font_size_row.addStretch()
        form.addLayout(font_size_row, 2, 1)

        form.setColumnStretch(2, 1)
        appearance_layout.addLayout(form)
        layout.addWidget(appearance_box)

        visibility_box, visibility_layout = self._group_box("Visibility")
        visibility_grid = QGridLayout()
        visibility_grid.setHorizontalSpacing(18)
        visibility_grid.setVerticalSpacing(8)

        self.visibility_checks = {}
        for index, (label, default_checked, tooltip) in enumerate(
                self.VISIBILITY_OPTIONS):
            checkbox = QCheckBox(label)
            checkbox.setToolTip(tooltip)
            checkbox.setChecked(default_checked)
            self.visibility_checks[label] = checkbox
            visibility_grid.addWidget(checkbox, index % 5, index // 5)

        visibility_layout.addLayout(visibility_grid)

        self.reset_columns_btn = QPushButton("Reset Column Widths")
        self.reset_columns_btn.setToolTip(
            "Reset author, stats, and date column widths to defaults.")
        reset_row = QHBoxLayout()
        reset_row.addWidget(self.reset_columns_btn)
        reset_row.addStretch()
        visibility_layout.addLayout(reset_row)
        layout.addWidget(visibility_box)

        layout.addStretch()

    # ------------------------------------------------------------------ #
    # Commit
    # ------------------------------------------------------------------ #
    def _build_commit_page(self):
        layout = self._add_page(
            "Commit",
            "Commit",
            "Defaults for commit messages and sign-off behavior.",
        )

        signoff_box, signoff_layout = self._group_box("Sign-off")
        self.signoff_default_checkbox = QCheckBox(
            "Sign off commits by default")
        self.signoff_default_checkbox.setToolTip(
            "Start commit-message dialogs with Sign off checked.")
        self.signoff_default_checkbox.setChecked(False)
        signoff_layout.addWidget(self.signoff_default_checkbox)

        signoff_layout.addWidget(self._hint(
            "Adds a Signed-off-by trailer using Git's user.name and user.email."))
        preview = QLabel("Signed-off-by: Name <email>")
        preview.setStyleSheet(
            "font-weight: normal; color: gray; font-family: monospace;")
        signoff_layout.addWidget(self._indent(preview))

        signoff_layout.addWidget(self._hint(
            "Repositories can override this default from the Repository page."))
        layout.addWidget(signoff_box)
        layout.addStretch()

    # ------------------------------------------------------------------ #
    # External Tools
    # ------------------------------------------------------------------ #
    def _build_external_tools_page(self):
        layout = self._add_page(
            "External Tools",
            "External Tools",
            "Configure external tools used for viewing diffs.",
        )

        tools_box, tools_layout = self._group_box("Diff tool")
        self.difftool_group = QButtonGroup(self)

        self.none_radio = QRadioButton("Not configured")
        self.none_radio.setChecked(True)
        self.difftool_group.addButton(self.none_radio, 0)
        tools_layout.addWidget(self.none_radio)
        none_desc = self._hint("External difftool integration is disabled.")
        tools_layout.addWidget(self._indent(none_desc))

        tools_layout.addWidget(self._separator())

        self.git_radio = QRadioButton("Use Git configured difftool")
        self.difftool_group.addButton(self.git_radio, 1)
        tools_layout.addWidget(self.git_radio)
        git_status = self._hint("Git difftool: (detected when wired)")
        tools_layout.addWidget(self._indent(git_status))

        tools_layout.addWidget(self._separator())

        self.custom_radio = QRadioButton("Use custom command")
        self.difftool_group.addButton(self.custom_radio, 2)
        tools_layout.addWidget(self.custom_radio)

        command_row = QHBoxLayout()
        command_row.setContentsMargins(22, 0, 0, 0)
        command_row.addWidget(QLabel("Command:"))
        self.command_edit = QLineEdit()
        self.command_edit.setPlaceholderText("e.g. kdiff3, code, diffmerge")
        command_row.addWidget(self.command_edit, 1)
        tools_layout.addLayout(command_row)

        args_row = QHBoxLayout()
        args_row.setContentsMargins(22, 0, 0, 0)
        args_row.addWidget(QLabel("Arguments:"))
        self.args_edit = QLineEdit()
        self.args_edit.setPlaceholderText("{file1} {file2}")
        args_row.addWidget(self.args_edit, 1)
        tools_layout.addLayout(args_row)

        example = self._hint("Example: kdiff3 {file1} {file2}")
        tools_layout.addWidget(self._indent(example))

        # Local preview behavior only: enable custom fields when selected.
        for radio in (self.none_radio, self.git_radio, self.custom_radio):
            radio.toggled.connect(self._update_difftool_preview)
        self._update_difftool_preview()

        layout.addWidget(tools_box)
        layout.addStretch()

    @staticmethod
    def _separator():
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setFrameShadow(QFrame.Sunken)
        return sep

    def _update_difftool_preview(self):
        is_custom = self.custom_radio.isChecked()
        self.command_edit.setEnabled(is_custom)
        self.args_edit.setEnabled(is_custom)

    # ------------------------------------------------------------------ #
    # Updates
    # ------------------------------------------------------------------ #
    def _build_updates_page(self):
        layout = self._add_page(
            "Updates",
            "Updates",
            "Control how the tool checks for new versions.",
        )

        updates_box, updates_layout = self._group_box("Updates")
        self.auto_check_updates_checkbox = QCheckBox(
            "Check for updates at startup")
        self.auto_check_updates_checkbox.setChecked(True)
        updates_layout.addWidget(self.auto_check_updates_checkbox)
        updates_layout.addWidget(self._hint(
            "Automatically check for a newer version when the tool starts."))

        row = QHBoxLayout()
        self.check_now_btn = QPushButton("Check now")
        self.update_status_label = QLabel("Not checked yet.")
        self.update_status_label.setStyleSheet(
            "font-weight: normal; color: gray;")
        row.addWidget(self.check_now_btn)
        row.addWidget(self.update_status_label, 1)
        updates_layout.addLayout(row)

        layout.addWidget(updates_box)
        layout.addStretch()

    # ------------------------------------------------------------------ #
    # Repository
    # ------------------------------------------------------------------ #
    def _build_repository_page(self):
        layout = self._add_page(
            "Repository",
            "Repository",
            "Overrides that apply only to the currently open repository.",
        )

        signoff_box, signoff_layout = self._group_box("Commit sign-off")
        signoff_layout.addWidget(self._hint(
            "Use the global default or override sign-off behavior for this "
            "repository."))

        self.repo_signoff_group = QButtonGroup(self)
        self.repo_inherit_radio = QRadioButton(
            "Use global default (currently Off)")
        self.repo_inherit_radio.setChecked(True)
        self.repo_signoff_group.addButton(self.repo_inherit_radio, 0)
        signoff_layout.addWidget(self.repo_inherit_radio)

        self.repo_signoff_on_radio = QRadioButton("Always sign off")
        self.repo_signoff_group.addButton(self.repo_signoff_on_radio, 1)
        signoff_layout.addWidget(self.repo_signoff_on_radio)

        self.repo_signoff_off_radio = QRadioButton("Never sign off")
        self.repo_signoff_group.addButton(self.repo_signoff_off_radio, 2)
        signoff_layout.addWidget(self.repo_signoff_off_radio)

        layout.addWidget(signoff_box)
        layout.addWidget(self._hint(
            "Other repository-specific settings will appear here as they "
            "become available."))
        layout.addStretch()

    # ------------------------------------------------------------------ #
    # Advanced
    # ------------------------------------------------------------------ #
    def _build_advanced_page(self):
        layout = self._add_page(
            "Advanced",
            "Advanced",
            "Reset application preferences to their defaults.",
        )

        reset_box, reset_layout = self._group_box("Reset Preferences")
        reset_layout.addWidget(self._hint(
            "Reset all global preferences to defaults and restart the "
            "application. Repository-specific settings are managed "
            "separately."))
        self.reset_preferences_btn = QPushButton("Reset Preferences…")
        reset_row = QHBoxLayout()
        reset_row.addWidget(self.reset_preferences_btn)
        reset_row.addStretch()
        reset_layout.addLayout(reset_row)

        layout.addWidget(reset_box)
        layout.addStretch()
