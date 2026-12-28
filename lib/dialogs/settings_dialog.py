"""Preview-only Preferences window.

This is a UI scaffold for reviewing the sidebar/category layout. Controls
display representative defaults but are intentionally not connected to
settings persistence or the main window yet.
"""

# pyrefly: ignore [missing-import]
from PySide6.QtCore import QSize, Qt
# pyrefly: ignore [missing-import]
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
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

        for category in self.CATEGORIES:
            self._build_placeholder_page(category)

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

    def _build_placeholder_page(self, category):
        layout = self._add_page(category, category, "Preview page.")
        layout.addStretch()
