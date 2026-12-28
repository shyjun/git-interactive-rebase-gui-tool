"""Preferences window backed by the shared preferences model.

Edits are staged in the controls and only written when Apply or OK is used,
so Cancel never changes QSettings or the main window.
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
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)


class SettingsDialog(QDialog):
    """Sidebar-based Preferences window."""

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

    VISIBILITY_KEYS = {
        "Show Origin": "show_origin_options",
        "Show Rebase": "show_rebase_options",
        "Show Multi-Select": "show_multiselect_options",
        "Show Local Branches": "show_local_branches",
        "Show Tags": "show_tags",
        "Show Stats": "show_stats",
        "Show Date": "show_date",
        "Show Author": "show_author",
        "Show Diffs": "show_diffs",
    }

    BROWSE_LOCKED_VISIBILITY = (
        "Show Origin",
        "Show Rebase",
        "Show Multi-Select",
    )

    def __init__(self, parent=None, repo_path=None, settings=None,
                 initial_category=None):
        super().__init__(parent)
        parent_window = parent
        self.repo_path = (
            repo_path if repo_path is not None
            else getattr(parent_window, "repo_path", None)
        )
        self._scope = getattr(parent_window, "settings_scope", "main") or "main"
        self._browse_mode = bool(
            getattr(parent_window, "browse_mode", False))
        if settings is None:
            from lib.settings_store import tool_settings
            settings = tool_settings()
        self._settings = settings

        from lib.preferences import load_preferences
        self._state = load_preferences(
            self._settings, scope=self._scope, repo_path=self.repo_path)
        self._initial_font_family = self._state.font_family
        self._initial_combo_font = ""
        self._reset_columns_requested = False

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

        self.signoff_default_checkbox.toggled.connect(
            self._update_repo_inherit_label)
        self._populate_controls()

        # Repository overrides only make sense in an editable repository
        # window.  Browse-mode and standalone windows keep the read-only/
        # global scope.
        self._repository_available = bool(self.repo_path) and not self._browse_mode
        if not self._repository_available:
            repo_index = self.CATEGORIES.index("Repository")
            self.sidebar.takeItem(repo_index)
            repo_page = self.stack.widget(repo_index)
            self.stack.removeWidget(repo_page)
            if repo_page is not None:
                repo_page.deleteLater()

        self._category_index = {
            self.sidebar.item(i).text(): i
            for i in range(self.sidebar.count())
        }
        self.sidebar.currentRowChanged.connect(self.stack.setCurrentIndex)
        if initial_category in self._category_index:
            self.sidebar.setCurrentRow(self._category_index[initial_category])
        else:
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
        self.apply_btn.clicked.connect(self._on_apply)
        self.ok_btn.clicked.connect(self._on_ok)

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
    # State / actions
    # ------------------------------------------------------------------ #
    def _populate_controls(self):
        state = self._state
        self.theme_combo.setCurrentText(
            "Dark" if state.theme == "dark" else "Light")

        font_family = state.font_family or "Monospace"
        self.font_combo.setCurrentFont(QFont(font_family, state.font_size))
        self._initial_combo_font = self.font_combo.currentFont().family()
        self.font_size_spin.setValue(
            max(self.font_size_spin.minimum(),
                min(self.font_size_spin.maximum(), int(state.font_size))))

        for label, key in self.VISIBILITY_KEYS.items():
            self.visibility_checks[label].setChecked(
                bool(state.visibility.get(key, False)))

        self.signoff_default_checkbox.setChecked(state.signoff_default)
        override = state.repo_signoff_override
        self.repo_inherit_radio.setChecked(override == "inherit")
        self.repo_signoff_on_radio.setChecked(override == "on")
        self.repo_signoff_off_radio.setChecked(override == "off")
        self._update_repo_inherit_label()

        self.auto_check_updates_checkbox.setChecked(state.auto_check_updates)

        self.none_radio.setChecked(state.difftool_mode == "none")
        self.git_radio.setChecked(state.difftool_mode == "git")
        self.custom_radio.setChecked(state.difftool_mode == "custom")
        self.command_edit.setText(state.difftool_command)
        self.args_edit.setText(state.difftool_args)
        self._update_difftool_preview()

        if self._browse_mode:
            for label in self.BROWSE_LOCKED_VISIBILITY:
                checkbox = self.visibility_checks[label]
                checkbox.setChecked(False)
                checkbox.setEnabled(False)

    def _update_repo_inherit_label(self):
        global_state = "On" if self.signoff_default_checkbox.isChecked() else "Off"
        self.repo_inherit_radio.setText(
            f"Use global default (currently {global_state})")

    def _collect_state(self):
        state = self._state.copy()
        state.theme = (
            "dark" if self.theme_combo.currentText() == "Dark" else "light")

        current_family = self.font_combo.currentFont().family()
        if current_family == self._initial_combo_font:
            state.font_family = self._initial_font_family
        else:
            state.font_family = current_family
        state.font_size = int(self.font_size_spin.value())

        for label, key in self.VISIBILITY_KEYS.items():
            state.visibility[key] = self.visibility_checks[label].isChecked()

        state.auto_check_updates = self.auto_check_updates_checkbox.isChecked()
        state.signoff_default = self.signoff_default_checkbox.isChecked()

        if self.repo_inherit_radio.isChecked():
            state.repo_signoff_override = "inherit"
        elif self.repo_signoff_on_radio.isChecked():
            state.repo_signoff_override = "on"
        else:
            state.repo_signoff_override = "off"

        if self.none_radio.isChecked():
            state.difftool_mode = "none"
        elif self.git_radio.isChecked():
            state.difftool_mode = "git"
        else:
            state.difftool_mode = "custom"
        state.difftool_command = self.command_edit.text().strip()
        state.difftool_args = self.args_edit.text().strip()

        state.reset_column_widths = self._reset_columns_requested
        return state

    def _validate_state(self, state):
        if state.difftool_mode == "custom" and not state.difftool_command:
            self._show_validation_error(
                "No command", "Please enter a command.")
            return False
        if state.difftool_mode == "git":
            from lib.git_helpers import get_difftool_name
            if not get_difftool_name(self.repo_path or ""):
                self._show_validation_error(
                    "No Git difftool",
                    "Cannot apply: no Git difftool is configured. Configure "
                    "one first (git config --global diff.tool <tool>) or "
                    "switch to custom command.")
                return False
        return True

    def _show_validation_error(self, title, text):
        self.sidebar.setCurrentRow(
            self._category_index["External Tools"])
        QMessageBox.warning(self, title, text)

    def _apply_changes(self):
        state = self._collect_state()
        if not self._validate_state(state):
            return False

        from lib.preferences import save_preferences
        save_preferences(
            self._settings, state, scope=self._scope,
            repo_path=self.repo_path)

        parent = self.parent()
        if parent is not None and hasattr(parent, "apply_preferences"):
            parent.apply_preferences(state)

        self._state = state.copy()
        self._state.reset_column_widths = False
        self._reset_columns_requested = False
        return True

    def _on_apply(self):
        self._apply_changes()

    def _on_ok(self):
        if self._apply_changes():
            self.accept()

    def _on_reset_columns_clicked(self):
        self._reset_columns_requested = True
        self.reset_columns_btn.setToolTip(
            "Column widths will reset when you click Apply or OK.")

    def _on_check_now(self):
        parent = self.parent()
        if parent is None or not hasattr(parent, "handle_check_for_updates"):
            self.update_status_label.setText("Update check unavailable.")
            return
        if getattr(parent, "_update_in_flight", False):
            self.update_status_label.setText(
                "A check is already in progress.")
            return
        self.check_now_btn.setEnabled(False)
        self.update_status_label.setText("Checking for updates…")
        parent.handle_check_for_updates(
            parent=self, on_status=self._on_update_status)

    def _on_update_status(self, state, remote_sha=None):
        messages = {
            "checking": ("Checking for updates…", False),
            "up_to_date": ("Up to date.", True),
            "failed": ("Check failed.", True),
            "restart_required": (
                "Restart required to apply update.", True),
        }
        if state == "available":
            text = (
                f"Update available: {remote_sha[:8]}"
                if remote_sha else "Update available."
            )
            enabled = True
        else:
            text, enabled = messages.get(
                state, ("Not checked yet.", True))
        try:
            self.update_status_label.setText(text)
            self.check_now_btn.setEnabled(enabled)
        except RuntimeError:
            pass

    def _on_reset_preferences(self):
        parent = self.parent()
        if parent is not None and hasattr(parent, "_reset_preferences"):
            if parent._reset_preferences(parent=self):
                self.accept()
            return

        reply = QMessageBox.warning(
            self, "Reset Preferences",
            "This will reset all preferences to defaults and restart the "
            "app.\nContinue?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        from lib.settings_store import clear_all_settings
        clear_all_settings()
        from lib.app_window.helpers import _relaunch
        _relaunch()
        self.accept()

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
        self.reset_columns_btn.clicked.connect(self._on_reset_columns_clicked)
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
        self.check_now_btn.clicked.connect(self._on_check_now)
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
        self.reset_preferences_btn.clicked.connect(
            self._on_reset_preferences)
        reset_row = QHBoxLayout()
        reset_row.addWidget(self.reset_preferences_btn)
        reset_row.addStretch()
        reset_layout.addLayout(reset_row)

        layout.addWidget(reset_box)
        layout.addStretch()
