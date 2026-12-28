"""Reusable diff-tool configuration controls."""

# pyrefly: ignore [missing-import]
from PySide6.QtCore import Signal
# pyrefly: ignore [missing-import]
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
)

from lib.preferences import DEFAULT_DIFFTOOL_ARGS


class DiffToolSettingsPanel(QGroupBox):
    """Diff-tool editor shared by Preferences and the legacy dialog."""

    changed = Signal()

    def __init__(self, repo_path=None, parent=None):
        super().__init__("Diff tool", parent)
        self.repo_path = repo_path
        self.setStyleSheet("QGroupBox { padding-top: 8px; }")

        layout = QVBoxLayout(self)
        layout.setSpacing(2)
        layout.setContentsMargins(8, 4, 8, 6)

        self.mode_group = QButtonGroup(self)

        # ── Not configured ──
        self.none_radio = QRadioButton("Not configured")
        self.none_radio.setToolTip(
            "External difftool integration is disabled.")
        self.none_radio.setChecked(True)
        self.mode_group.addButton(self.none_radio, 0)
        layout.addWidget(self.none_radio)

        none_desc = QLabel("External difftool integration is disabled.")
        none_desc.setStyleSheet("color: gray;")
        none_desc.setContentsMargins(24, 0, 0, 0)
        layout.addWidget(none_desc)

        layout.addSpacing(2)
        layout.addWidget(self._separator())
        layout.addSpacing(2)

        # ── Git configured difftool ──
        self.git_radio = QRadioButton("Use Git configured difftool")
        self.git_radio.setToolTip(
            "Use the difftool configured in your Git settings (diff.tool).")
        self.mode_group.addButton(self.git_radio, 1)
        layout.addWidget(self.git_radio)

        status_row = QHBoxLayout()
        status_row.setContentsMargins(24, 0, 0, 0)
        status_labels = QVBoxLayout()
        status_labels.setSpacing(2)
        self.git_tool_label = QLabel("Git difftool: (detecting...)")
        self.git_status_label = QLabel("Status: (detecting...)")
        status_labels.addWidget(self.git_tool_label)
        status_labels.addWidget(self.git_status_label)
        status_row.addLayout(status_labels, 1)
        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.setToolTip("Re-read the Git difftool configuration.")
        self.refresh_btn.clicked.connect(self.refresh_git_status)
        status_row.addWidget(self.refresh_btn)
        layout.addLayout(status_row)

        layout.addSpacing(2)
        layout.addWidget(self._separator())
        layout.addSpacing(2)

        # ── Custom command ──
        self.custom_radio = QRadioButton("Use custom command")
        self.custom_radio.setToolTip("Specify a custom diff tool command.")
        self.mode_group.addButton(self.custom_radio, 2)
        layout.addWidget(self.custom_radio)

        cmd_row = QHBoxLayout()
        cmd_row.setContentsMargins(24, 0, 0, 0)
        cmd_row.addWidget(QLabel("Command:"))
        self.command_edit = QLineEdit()
        self.command_edit.setPlaceholderText("e.g. kdiff3, code, diffmerge")
        cmd_row.addWidget(self.command_edit, 1)
        layout.addLayout(cmd_row)

        layout.addSpacing(4)

        args_row = QHBoxLayout()
        args_row.setContentsMargins(24, 0, 0, 0)
        args_row.addWidget(QLabel("Arguments:"))
        self.args_edit = QLineEdit()
        self.args_edit.setPlaceholderText(DEFAULT_DIFFTOOL_ARGS)
        args_row.addWidget(self.args_edit, 1)
        layout.addLayout(args_row)

        example = QLabel("Example: kdiff3 {file1} {file2}")
        example.setStyleSheet("color: gray; font-size: 11px;")
        example.setContentsMargins(24, 0, 0, 0)
        layout.addWidget(example)

        for radio in (self.none_radio, self.git_radio, self.custom_radio):
            radio.toggled.connect(self._on_controls_changed)
        self.command_edit.textChanged.connect(self._on_controls_changed)
        self.args_edit.textChanged.connect(self._on_controls_changed)
        self.update_ui()

    @staticmethod
    def _separator():
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setFrameShadow(QFrame.Sunken)
        return sep

    def _on_controls_changed(self, *_args):
        self.update_ui()
        self.changed.emit()

    def update_ui(self):
        """Enable/disable controls based on the selected mode."""
        is_custom = self.custom_radio.isChecked()
        self.command_edit.setEnabled(is_custom)
        self.args_edit.setEnabled(is_custom)

    def set_values(self, mode, command="", args=""):
        self.command_edit.setText(str(command or ""))
        self.args_edit.setText(str(args or ""))
        if mode == "custom":
            self.custom_radio.setChecked(True)
        elif mode == "git":
            self.git_radio.setChecked(True)
        else:
            self.none_radio.setChecked(True)
        self.update_ui()

    def values(self):
        if self.custom_radio.isChecked():
            mode = "custom"
        elif self.git_radio.isChecked():
            mode = "git"
        else:
            mode = "none"
        return {
            "mode": mode,
            "command": self.command_edit.text().strip(),
            "args": self.args_edit.text().strip(),
        }

    def refresh_git_status(self):
        """Read the Git difftool configuration and update the display."""
        from lib.git_helpers import get_difftool_name
        name = get_difftool_name(self.repo_path) if self.repo_path else None
        if name:
            self.git_tool_label.setText(f"Git difftool: {name}")
            self.git_status_label.setText("Status: \u2713 Configured")
            self.git_status_label.setStyleSheet("color: green;")
        else:
            self.git_tool_label.setText("Git difftool: Not configured")
            self.git_status_label.setText("Status: \u26a0 Not configured")
            self.git_status_label.setStyleSheet("color: orange;")
        self.update_ui()
        self.changed.emit()

    def validation_error(self):
        """Return (title, message) when the selection cannot be applied."""
        values = self.values()
        if values["mode"] == "custom" and not values["command"]:
            return ("No command", "Please enter a command.")
        if values["mode"] == "git":
            from lib.git_helpers import get_difftool_name
            name = (
                get_difftool_name(self.repo_path)
                if self.repo_path else None)
            if not name:
                return (
                    "No Git difftool",
                    "Cannot apply: no Git difftool is configured. Configure "
                    "one first (git config --global diff.tool <tool>) or "
                    "switch to custom command.",
                )
        return None

    def save_to_settings(self, settings):
        """Write only difftool keys, preserving existing behavior/keys."""
        values = self.values()
        mode = values["mode"]
        settings.setValue("difftool/mode", mode)
        if mode == "custom":
            settings.setValue("difftool/command", values["command"])
            settings.setValue(
                "difftool/args",
                values["args"] or DEFAULT_DIFFTOOL_ARGS)
        else:
            settings.setValue("difftool/command", "")
            settings.setValue("difftool/args", "")

    def load_from_settings(self, settings):
        mode = str(settings.value("difftool/mode", "none") or "none")
        if mode not in ("none", "git", "custom"):
            mode = "none"
        command = str(settings.value("difftool/command", "") or "")
        args = str(
            settings.value("difftool/args", DEFAULT_DIFFTOOL_ARGS) or "")
        if mode == "custom" and not args:
            args = DEFAULT_DIFFTOOL_ARGS
        self.set_values(mode, command, args)
        self.refresh_git_status()
