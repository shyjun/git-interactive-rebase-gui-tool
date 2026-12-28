if __name__ == "__main__":
    import sys
    print("Please run the main app: git_interactive_rebase.py (git-interactive-rebase-gui-tool)")
    sys.exit(1)

from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QMessageBox,
)

from lib.dialogs.diff_tool_settings import DiffToolSettingsPanel


class ConfigureDiffToolDialog(QDialog):
    """Dialog to configure external tool integrations.

    Currently supports:
    - Diff tool (Not configured / Git configured / Custom command)

    Future: Mergetool, etc.
    """

    def __init__(self, repo_path, parent=None):
        super().__init__(parent)
        self.repo_path = repo_path
        self.setWindowTitle("External Tools")
        self.setFixedSize(540, 380)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        self.panel = DiffToolSettingsPanel(repo_path, self)
        # Keep the historical widget attributes available on the dialog.
        for attr in (
            "mode_group", "none_radio", "git_radio", "custom_radio",
            "git_tool_label", "git_status_label", "command_edit",
            "args_edit", "refresh_btn",
        ):
            setattr(self, attr, getattr(self.panel, attr))
        layout.addWidget(self.panel)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        self.save_btn = QPushButton("Save")
        self.save_btn.setDefault(True)
        self.save_btn.clicked.connect(self._on_save)
        btn_layout.addWidget(self.save_btn)
        layout.addLayout(btn_layout)

        self.panel.changed.connect(self._update_ui)
        self._load_settings()

    def _load_settings(self):
        """Load saved difftool configuration from QSettings."""
        from lib.settings_store import tool_settings
        self.panel.load_from_settings(tool_settings())
        self._update_ui()

    def _refresh_git_status(self):
        """Read the Git difftool configuration and update the display."""
        self.panel.refresh_git_status()

    def _update_ui(self):
        """Enable/disable Save based on the selected mode."""
        error = self.panel.validation_error()
        if error is None:
            self.save_btn.setEnabled(True)
            self.save_btn.setToolTip("")
            return

        self.save_btn.setEnabled(False)
        if self.git_radio.isChecked():
            self.save_btn.setToolTip(
                "Cannot save: no Git difftool is configured. "
                "Configure one first (git config --global diff.tool <tool>) "
                "or switch to custom command.")
        elif self.custom_radio.isChecked():
            self.save_btn.setToolTip("Enter a command to enable Save.")
        else:
            self.save_btn.setToolTip("")

    def _on_save(self):
        """Save the configuration and close."""
        error = self.panel.validation_error()
        if error is not None:
            QMessageBox.warning(self, error[0], error[1])
            return
        from lib.settings_store import tool_settings
        self.panel.save_to_settings(tool_settings())
        self.accept()

    @staticmethod
    def get_difftool_command(repo_path):
        """Read the saved difftool configuration and return (command_list, is_direct)."""
        from lib.settings_store import tool_settings
        settings = tool_settings()
        mode = settings.value("difftool/mode", "none")

        if mode == "custom":
            command = settings.value("difftool/command", "")
            args = settings.value("difftool/args", "{file1} {file2}")
            if command:
                return command, args, False

        return None, None, None
