
# pyrefly: ignore [missing-import]
from PySide6.QtWidgets import (
    QVBoxLayout,
    QWidget,
    QDialog,
    QTextEdit,
    QPushButton,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QCheckBox,
)
from lib.app_window.helpers import mono_font
from lib.git_helpers import get_signoff_identity
from lib.preferences import resolve_signoff_default


class NewCommitMessageDialog(QDialog):
    """Dialog for entering a new commit message (e.g. during Move Hunks)."""
    def __init__(self, title, label_text, default_message="", font_size=10,
                 font_family=None, parent=None, repo_path=None,
                 show_signoff=False, signoff_default=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(600, 400)
        self.font_size = font_size
        self.font_family = font_family

        layout = QVBoxLayout(self)

        self.label = QLabel(label_text)
        self.label.setWordWrap(True)
        layout.addWidget(self.label)

        self.message_edit = QTextEdit()
        self.message_edit.setAcceptRichText(False)
        self.message_edit.setFont(mono_font(self.font_size, family=self.font_family))
        self.message_edit.setPlainText(default_message)
        layout.addWidget(self.message_edit)

        self.signoff_checkbox = None
        if show_signoff:
            identity = get_signoff_identity(repo_path) if repo_path else None
            self.signoff_checkbox = QCheckBox()
            if identity:
                self.signoff_checkbox.setText(
                    f"Sign off (Signed-off-by: {identity})")
                self.signoff_checkbox.setToolTip(
                    f"Add the trailer: Signed-off-by: {identity}")
                if signoff_default is None:
                    from lib.settings_store import tool_settings
                    signoff_default = resolve_signoff_default(
                        tool_settings(), repo_path)
                self.signoff_checkbox.setChecked(bool(signoff_default))
            else:
                self.signoff_checkbox.setText(
                    "Sign off (configure git user.name and user.email first)")
                self.signoff_checkbox.setEnabled(False)
                self.signoff_checkbox.setToolTip(
                    "Git identity is not configured for this repository.")
            layout.addWidget(self.signoff_checkbox)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self.proceed_btn = QPushButton("Proceed")
        self.cancel_btn = QPushButton("Cancel")

        for btn in [self.proceed_btn, self.cancel_btn]:
            btn.setMinimumWidth(120)
            btn.setMinimumHeight(40)
            btn.setProperty("class", "dialog-btn")

        self.proceed_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)

        self.message_edit.textChanged.connect(self.on_text_changed)
        self.on_text_changed()

        btn_layout.addWidget(self.proceed_btn)
        btn_layout.addWidget(self.cancel_btn)
        btn_layout.addStretch()

        layout.addLayout(btn_layout)

    def get_message(self):
        return self.message_edit.toPlainText().strip()

    def is_signoff_checked(self):
        return bool(
            self.signoff_checkbox is not None
            and self.signoff_checkbox.isEnabled()
            and self.signoff_checkbox.isChecked()
        )

    def get_signoff(self):
        return self.is_signoff_checked()

    def on_text_changed(self):
        self.proceed_btn.setEnabled(bool(self.message_edit.toPlainText().strip()))

    def _confirm_discard(self):
        box = QMessageBox(
            QMessageBox.Question,
            "Discard Commit Message?",
            "Are you sure you want to cancel and discard your commit message?",
            QMessageBox.Yes | QMessageBox.No,
            self,
        )
        box.setDefaultButton(QMessageBox.No)
        box.setEscapeButton(QMessageBox.No)
        return box.exec() == QMessageBox.Yes

    def reject(self):
        if self._confirm_discard():
            super().reject()

    def closeEvent(self, event):
        if self._confirm_discard():
            event.accept()
            super().reject()
        else:
            event.ignore()
