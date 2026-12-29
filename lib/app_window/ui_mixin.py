from PySide6.QtCore import (
    QEvent,
    QObject,
    QPoint,
    Qt,
    QTimer,
)
from PySide6.QtGui import (
    QAction,
    QFont,
    QKeySequence,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QSizePolicy,
    QSplitter,
    QStatusBar,
    QTabBar,
    QTabWidget,
    QTextEdit,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)
from lib.app_window.commit_list import CommitListWidget
from lib.dialogs.diff_dialogs import (
    CollapsibleCommitHeader,
    CollapsibleSplitterFilter,
)
from lib.app_window.delegates import CommitItemDelegate
from lib.app_window.helpers import (
    _log,
    _diff_search_matches,
    MATCH_ROLE,
    mono_font,
)
from lib.widgets import (
    BrowseDimOverlay,
    DiffHighlighter,
    DiffSearchBar,
    DiffView,
    FILE_ENTRY_ROLE,
    FileListFilter,
    StatsItemDelegate,
    TreeStatsDelegate,
)
from lib.git_helpers import (
    get_commit_diff,
    get_commit_file_stats,
    get_commit_files_with_status,
    get_commit_metadata_and_message,
    get_file_diff_only_in_commit,
)

# Sizing-only QSS for toolbar dropdown menus (fetch/pull, theme, etc.).
# Deliberately omits color/background/font rules so the active theme's
class UIMixin:
    """setup_ui and related UI methods for GitInteractiveRebaseApp."""

    _UPDATE_STATUS_AUTO_HIDE_MS = 5000

    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)

        # Use our custom list widget
        self.list_widget = CommitListWidget(self)
        self.list_widget.setItemDelegate(CommitItemDelegate(self.list_widget))
        self.update_font()
        self.list_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        if self.browse_reflog or self.browse_tags:
            self.list_widget.customContextMenuRequested.connect(self.show_reflog_context_menu)
        elif self.browse_stash:
            self.list_widget.customContextMenuRequested.connect(self.show_stash_context_menu)
        elif self.browse_mode:
            self.list_widget.customContextMenuRequested.connect(self.show_browse_context_menu)
        else:
            self.list_widget.customContextMenuRequested.connect(self.show_context_menu)

        # Search / Filter Bar row
        search_row_widget = QWidget()
        search_row_layout = QHBoxLayout(search_row_widget)
        search_row_layout.setContentsMargins(0, 0, 0, 0)
        search_row_layout.setSpacing(4)

        self.commit_search_edit = QLineEdit()
        self.commit_search_edit.setPlaceholderText("Search commits (SHA or Message)...")
        self.commit_search_edit.setToolTip("Search commits by SHA or message.")
        self.commit_search_edit.setClearButtonEnabled(True)
        self.commit_search_edit.textChanged.connect(self.filter_commits)
        search_row_layout.addWidget(self.commit_search_edit, 1)  # stretch to fill

        # Jump-to-match buttons: move the selection to the next/previous
        # commit flagged by the current filter (wraps around).
        self.commit_search_prev_btn = QToolButton()
        self.commit_search_prev_btn.setText("<")
        self.commit_search_prev_btn.setFixedSize(28, 28)
        self.commit_search_prev_btn.setAutoRepeat(True)
        self.commit_search_prev_btn.setAutoRepeatInterval(150)
        self.commit_search_prev_btn.setToolTip("Previous matching commit (wraps around)")
        search_row_layout.addWidget(self.commit_search_prev_btn)

        self.commit_search_next_btn = QToolButton()
        self.commit_search_next_btn.setText(">")
        self.commit_search_next_btn.setFixedSize(28, 28)
        self.commit_search_next_btn.setAutoRepeat(True)
        self.commit_search_next_btn.setAutoRepeatInterval(150)
        self.commit_search_next_btn.setToolTip("Next matching commit (wraps around)")
        search_row_layout.addWidget(self.commit_search_next_btn)

        # Search Options dropdown (HOW to search: Match Case / Whole Word / Display Only Matching)
        self.commit_search_options_btn = QToolButton()
        self.commit_search_options_btn.setText("Search Options ▼")
        self.commit_search_options_btn.setToolTip("Search options: Match Case, Whole Word, Display Only Matching")
        self.commit_search_options_btn.setPopupMode(QToolButton.InstantPopup)
        self.commit_search_options_btn.setMinimumHeight(28)
        # The text already carries a "▼", so hide Qt's extra menu indicator at
        # the bottom-right of the button.
        self.commit_search_options_btn.setStyleSheet("QToolButton::menu-indicator { image: none; width: 0px; }")
        self.commit_search_options_menu = QMenu(self)
        self.commit_search_match_case_action = QAction("Match Case", self)
        self.commit_search_match_case_action.setCheckable(True)
        self.commit_search_match_case_action.setToolTip("Make search case-sensitive")
        self.commit_search_whole_word_action = QAction("Whole Word", self)
        self.commit_search_whole_word_action.setCheckable(True)
        self.commit_search_whole_word_action.setToolTip("Match whole words only")
        self.commit_search_display_only_action = QAction("Display Only Matching", self)
        self.commit_search_display_only_action.setCheckable(True)
        self.commit_search_display_only_action.setToolTip("Hide commits that do not match the search")
        self.commit_search_options_menu.addAction(self.commit_search_match_case_action)
        self.commit_search_options_menu.addAction(self.commit_search_whole_word_action)
        self.commit_search_options_menu.addAction(self.commit_search_display_only_action)
        self.commit_search_options_btn.setMenu(self.commit_search_options_menu)
        self.commit_search_match_case_action.toggled.connect(self._on_search_option_changed)
        self.commit_search_whole_word_action.toggled.connect(self._on_search_option_changed)
        self.commit_search_display_only_action.toggled.connect(self._on_search_option_changed)
        search_row_layout.addWidget(self.commit_search_options_btn)

        # Compact filter controls: "Filter:" label + three checkboxes
        filter_label = QLabel("Filter:")
        filter_label.setStyleSheet("font-size: 11px; color: gray;")
        search_row_layout.addWidget(filter_label)

        self.commit_filter_by_files_cb = QCheckBox("Filenames")
        self.commit_filter_by_files_cb.setChecked(False)
        self.commit_filter_by_files_cb.setToolTip("Filter commits by modified filenames")
        self.commit_filter_by_files_cb.stateChanged.connect(lambda: self.filter_commits(self.commit_search_edit.text()))
        search_row_layout.addWidget(self.commit_filter_by_files_cb)

        self.commit_filter_by_diff_cb = QCheckBox("Diff")
        self.commit_filter_by_diff_cb.setChecked(False)
        self.commit_filter_by_diff_cb.setToolTip("Filter commits by diff content (min 3 chars, debounced)")
        self.commit_filter_by_diff_cb.stateChanged.connect(lambda: self.filter_commits(self.commit_search_edit.text()))
        search_row_layout.addWidget(self.commit_filter_by_diff_cb)

        self.commit_filter_by_author_cb = QCheckBox("Author")
        self.commit_filter_by_author_cb.setChecked(False)
        self.commit_filter_by_author_cb.setToolTip("Filter commits by author name or email")
        self.commit_filter_by_author_cb.stateChanged.connect(lambda: self.filter_commits(self.commit_search_edit.text()))
        search_row_layout.addWidget(self.commit_filter_by_author_cb)

        # Inline status label shown during diff search (timer and style constants
        # live in CommitFilterController).
        self.commit_filter_status_label = QLabel("Searching diffs...")
        self.commit_filter_status_label.setVisible(False)
        search_row_layout.addWidget(self.commit_filter_status_label)

        layout.addWidget(search_row_widget)

        # Main Splitter
        self.main_splitter = QSplitter(Qt.Horizontal)
        self.main_splitter.setChildrenCollapsible(False)
        self.list_widget.setMinimumWidth(150)

        # Insert Left Panel logic embedding explicit Checkboxes
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)
        left_layout.addWidget(self.list_widget, 1)

        self.main_splitter.addWidget(left_panel)

        # Right Side Panel
        self.right_panel = QWidget()
        right_layout = QVBoxLayout(self.right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)

        # Right Side Splitter (Vertical)
        self.right_splitter = QSplitter(Qt.Vertical)

        # Top half: Header + Message
        self.right_top_widget = QWidget()
        right_top_layout = QVBoxLayout(self.right_top_widget)
        right_top_layout.setContentsMargins(0, 0, 0, 0)

        self.side_commit_msg = QTextEdit()
        self.side_commit_msg.setReadOnly(True)
        self.side_commit_msg.setMinimumHeight(60)
        self.side_commit_header = CollapsibleCommitHeader(
            "Select a commit to view details", self.side_commit_msg)
        self.side_commit_label = self.side_commit_header._label
        self.side_commit_header.toggled.connect(self._on_side_commit_header_toggled)
        right_top_layout.addWidget(self.side_commit_header)
        right_top_layout.addWidget(self.side_commit_msg)

        self.right_splitter.addWidget(self.right_top_widget)

        # Bottom half: Diff Tab Widget
        self.diff_tab_widget = QTabWidget()
        self.diff_tab_widget.setMinimumHeight(150)

        # Page 0: Plain Diff
        plain_diff_widget = QWidget()
        plain_diff_layout = QVBoxLayout(plain_diff_widget)
        plain_diff_layout.setContentsMargins(0, 0, 0, 0)
        plain_diff_layout.setSpacing(0)

        self.side_diff_view = DiffView()
        self.side_diff_view.setReadOnly(True)

        self.plain_diff_search = DiffSearchBar(target_view=self.side_diff_view, parent=plain_diff_widget)
        # Search bar is visible by default now as requested

        # Truncation banner (hidden by default, shown when diff is capped)
        self._diff_truncation_banner = QWidget()
        truncation_layout = QHBoxLayout(self._diff_truncation_banner)
        truncation_layout.setContentsMargins(6, 2, 6, 2)
        truncation_layout.setSpacing(6)
        self._diff_truncation_label = QLabel()
        self._diff_truncation_label.setStyleSheet("color: #888; font-size: 11px;")
        self._btn_show_full_diff = QPushButton("Show Full Diff")
        self._btn_show_full_diff.setFlat(True)
        self._btn_show_full_diff.setStyleSheet(
            "color: #5599cc; font-size: 11px; border: none; text-decoration: underline;")
        self._btn_show_full_diff.setCursor(Qt.PointingHandCursor)
        self._btn_show_full_diff.clicked.connect(self._show_full_diff)
        truncation_layout.addWidget(self._diff_truncation_label)
        truncation_layout.addStretch()
        truncation_layout.addWidget(self._btn_show_full_diff)
        self._diff_truncation_banner.setVisible(False)

        plain_diff_layout.addWidget(self.plain_diff_search)
        plain_diff_layout.addWidget(self._diff_truncation_banner)
        plain_diff_layout.addWidget(self.side_diff_view)

        self.diff_tab_widget.addTab(plain_diff_widget, "Plain Diff")

        # Page 1: Filewise Diff
        filewise_widget = QWidget()
        filewise_layout = QVBoxLayout(filewise_widget)
        filewise_layout.setContentsMargins(0, 0, 0, 0)

        self.filewise_splitter = QSplitter(Qt.Vertical)

        # File list
        self.filewise_file_list = QListWidget()
        self.filewise_file_list.setMinimumHeight(60)
        self.filewise_file_list.itemChanged.connect(self._on_filewise_item_changed)
        self.filewise_file_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.filewise_file_list.customContextMenuRequested.connect(self.show_filewise_context_menu)
        # Install stats delegate (colors updated when theme changes)
        colors = self.current_theme_colors if hasattr(self, 'current_theme_colors') else {"added": "#22863a", "removed": "#cb2431"}
        self.filewise_stats_delegate = StatsItemDelegate(
            added_color=colors.get("added", "#22863a"),
            removed_color=colors.get("removed", "#cb2431"),
            parent=self.filewise_file_list
        )
        self.filewise_file_list.setItemDelegate(self.filewise_stats_delegate)
        self.filewise_filter = FileListFilter(
            self.filewise_file_list,
            on_set_all=self._set_all_filewise_checks)

        # File diff
        self.filewise_diff_view = DiffView()
        self.filewise_diff_view.setReadOnly(True)
        self.filewise_diff_view.setMinimumHeight(100)

        # Apply highlighter
        self.filewise_highlighter = DiffHighlighter(self.filewise_diff_view.document())

        filewise_right_widget = QWidget()
        filewise_right_layout = QVBoxLayout(filewise_right_widget)
        filewise_right_layout.setContentsMargins(0, 0, 0, 0)
        filewise_right_layout.setSpacing(0)

        self.filewise_diff_search = DiffSearchBar(target_view=self.filewise_diff_view, parent=filewise_right_widget)

        filewise_right_layout.addWidget(self.filewise_diff_search)
        filewise_right_layout.addWidget(self.filewise_diff_view)

        self.filewise_splitter.addWidget(self.filewise_file_list)
        self.filewise_splitter.addWidget(filewise_right_widget)
        self.filewise_splitter.setCollapsible(0, False)
        self.filewise_splitter.setCollapsible(1, False)
        self.filewise_splitter.setSizes([100, 300]) # default split

        filewise_layout.addWidget(self.filewise_splitter)

        # Keep a strong reference: in file-log mode the tab page is not added to
        # the tab widget, so it would otherwise be garbage-collected.
        self.filewise_widget = filewise_widget
        if not self.browse_file or self.browse_is_dir:
            self.diff_tab_widget.addTab(filewise_widget, "\u25BC File-wise Diff")
            self._filewise_tab_idx = self.diff_tab_widget.indexOf(filewise_widget)

        # Page 2: Tree-wise Diff
        treewise_widget = QWidget()
        treewise_layout = QVBoxLayout(treewise_widget)
        treewise_layout.setContentsMargins(0, 0, 0, 0)

        self.treewise_splitter = QSplitter(Qt.Vertical)

        self.treewise_tree = QTreeWidget()
        self.treewise_tree.setHeaderLabels(["Name", "Stats"])
        self.treewise_tree.setColumnCount(2)
        self.treewise_tree.header().setDefaultAlignment(Qt.AlignRight)
        self.treewise_tree.header().setStretchLastSection(False)
        self.treewise_tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.treewise_tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.treewise_tree.setMinimumHeight(60)
        self.treewise_tree.setAnimated(True)
        self.treewise_tree.setItemDelegateForColumn(1, TreeStatsDelegate(parent=self.treewise_tree))
        self.treewise_tree.itemChanged.connect(self._on_treewise_item_changed)
        self.treewise_tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.treewise_tree.customContextMenuRequested.connect(self.show_treewise_context_menu)
        self.treewise_filter = FileListFilter(
            self.treewise_tree,
            on_set_all=self._set_all_treewise_checks)

        self.treewise_diff_view = DiffView()
        self.treewise_diff_view.setReadOnly(True)
        self.treewise_diff_view.setMinimumHeight(100)
        self.treewise_diff_view.setPlaceholderText("Select a file or folder above to view its diff...")

        self.treewise_highlighter = DiffHighlighter(self.treewise_diff_view.document())

        treewise_right_widget = QWidget()
        treewise_right_layout = QVBoxLayout(treewise_right_widget)
        treewise_right_layout.setContentsMargins(0, 0, 0, 0)
        treewise_right_layout.setSpacing(0)

        self.treewise_diff_search = DiffSearchBar(target_view=self.treewise_diff_view, parent=treewise_right_widget)

        treewise_right_layout.addWidget(self.treewise_diff_search)
        treewise_right_layout.addWidget(self.treewise_diff_view)

        self.treewise_splitter.addWidget(self.treewise_tree)
        self.treewise_splitter.addWidget(treewise_right_widget)
        self.treewise_splitter.setCollapsible(0, False)
        self.treewise_splitter.setCollapsible(1, False)
        self.treewise_splitter.setSizes([100, 300])

        treewise_layout.addWidget(self.treewise_splitter)
        self.treewise_widget = treewise_widget
        if not self.browse_file or self.browse_is_dir:
            self.diff_tab_widget.addTab(treewise_widget, "\u25BC Tree-wise Diff")
            self._treewise_tab_idx = self.diff_tab_widget.indexOf(treewise_widget)

        self.right_splitter.addWidget(self.diff_tab_widget)

        # Determine highlighting colors and initialize highlighter
        colors = self.current_theme_colors if hasattr(self, 'current_theme_colors') else {"added": "#a6e22e", "removed": "#f92672", "header": "#66d9ef", "separator": "#444444"}
        self.side_diff_highlighter = DiffHighlighter(self.side_diff_view.document(),
                                                   added_color=colors["added"],
                                                   removed_color=colors["removed"],
                                                   header_color=colors["header"])
        self.side_diff_view.set_separator_color(colors["separator"])

        # Add the vertical splitter to the right panel's layout
        right_layout.addWidget(self.right_splitter)

        # Set initial split sizes for top (message) and bottom (diff)
        self.right_splitter.setCollapsible(0, False)
        self.right_splitter.setCollapsible(1, False)
        self.right_splitter.setSizes([150, 650])

        self.right_panel.setMinimumWidth(150)

        self.main_splitter.addWidget(self.right_panel)
        self.right_panel.setVisible(not (self.browse_reflog or self.browse_tags))
        # default split ratio: history 60%, diff 40%
        self.main_splitter.setSizes([600, 400])

        layout.addWidget(self.main_splitter, 1)

        # Full-height diff toggle button (full width across both panels)
        self._full_diff_view = False
        self.full_view_btn = QPushButton("\u25BC Full Height \u25BC")
        self.full_view_btn.setFixedHeight(18)
        self.full_view_btn.setStyleSheet("QPushButton { font-size: 10px; padding: 0px; }")
        self.full_view_btn.setToolTip("Expand diff pane to full height, hiding the commit message.")
        self.full_view_btn.clicked.connect(self._toggle_full_diff_view)
        layout.addWidget(self.full_view_btn)
        self.full_view_btn.setVisible(not self.browse_mode)

        # In browse (read-only) mode use only the right-side pane for details;
        # no commit-viewer dialog on double-click. In reflog mode, double-click
        # opens the selected entry's commit history viewer.
        if self.browse_reflog or self.browse_tags:
            self.list_widget.itemDoubleClicked.connect(self.handle_reflog_show_log)
        elif self.browse_file:
            self.list_widget.itemDoubleClicked.connect(self.view_commit)
        elif not self.browse_mode:
            self.list_widget.itemDoubleClicked.connect(self.view_commit)
        self.list_widget.itemSelectionChanged.connect(self.on_selection_changed)
        self.list_widget.itemClicked.connect(self._on_list_item_clicked)

        self.diff_tab_widget.currentChanged.connect(self.on_diff_tab_changed)
        self.diff_tab_widget.tabBar().tabBarClicked.connect(self._on_tab_bar_clicked)

        self.update_window_title()

        # Top Control Bar (single row of buttons)
        controls_layout = QHBoxLayout()
        controls_layout.setAlignment(Qt.AlignTop)

        # Theme dropdown menu button
        self.theme_menu_btn = QPushButton("Theme")
        self.theme_menu_btn.setToolTip("Switch between Dark and Light theme.")
        self._set_theme_icon(self.theme_menu_btn)
        theme_menu = QMenu(self.theme_menu_btn)
        self.dark_radio = QRadioButton("Dark Theme")
        self.light_radio = QRadioButton("Light Theme")
        self.dark_radio.toggled.connect(lambda: self.on_theme_toggled())
        self.light_radio.toggled.connect(lambda: self.on_theme_toggled())
        dark_action = QWidgetAction(theme_menu)
        dark_action.setDefaultWidget(self.dark_radio)
        light_action = QWidgetAction(theme_menu)
        light_action.setDefaultWidget(self.light_radio)
        theme_menu.addAction(dark_action)
        theme_menu.addAction(light_action)
        self.theme_menu_btn.setMenu(theme_menu)

        self.exit_viewer_mode_btn = QPushButton("Exit Viewer Mode")
        self.exit_viewer_mode_btn.setToolTip("Re-enable history-modifying operations.")
        self._set_exit_viewer_mode_icon(self.exit_viewer_mode_btn)
        self.rescan_btn = QPushButton("Rescan Repo")
        self.rescan_btn.setToolTip("Re-scan the repository and rebuild the commit list.")
        self._set_rescan_icon(self.rescan_btn)
        self.repo_btn = QPushButton("Repo")
        self.repo_btn.setToolTip("Repository actions: PR diff, cherry-pick, browse branch.")
        self.repo_btn.setMenu(self._build_repo_menu())
        self._set_repo_icon(self.repo_btn)
        self.git_diff_btn = QPushButton("Git Diff")
        self.git_diff_btn.setToolTip("Show unstaged changes (git diff).")
        self.git_diff_btn.setMinimumHeight(40)
        self._set_git_diff_icon(self.git_diff_btn)
        self.git_status_btn = QPushButton("Git Status")
        self.git_status_btn.setToolTip("Run 'git status' and show the output.")
        self.git_status_btn.setMinimumHeight(40)
        self._set_git_status_icon(self.git_status_btn)
        # Shortcuts shown only in full-height mode, mirroring the Origin
        # group's fetch/pull and push actions.
        self.full_height_fetch_btn = QPushButton("git fetch/pull")
        self.full_height_fetch_btn.setToolTip(
            "Fetch from the remote and integrate changes — choose merge, rebase, or fetch only.")
        self.full_height_fetch_btn.setMinimumHeight(40)
        self.full_height_fetch_btn.setMinimumWidth(100)
        self.full_height_fetch_btn.setVisible(False)
        self.full_height_push_btn = QPushButton("git push [--force]")
        self.full_height_push_btn.setToolTip(
            "Push commits to remote (options: normal, force, force-with-lease).")
        self.full_height_push_btn.setMinimumHeight(40)
        self.full_height_push_btn.setMinimumWidth(100)
        self.full_height_push_btn.setVisible(False)
        self.pop_stash_btn = QPushButton("Pop app created stash")
        self.pop_stash_btn.setToolTip("Pop the app-created stash (git stash pop).")
        self._set_pop_stash_icon(self.pop_stash_btn)
        self.pop_stash_btn.setVisible(False)
        self.undo_btn = QPushButton("Undo")
        self.undo_btn.setToolTip("Undo the last operation (Ctrl+Z).")
        self._set_undo_icon(self.undo_btn)
        self.undo_btn.setEnabled(False)
        self.redo_btn = QPushButton("Redo")
        self.redo_btn.setToolTip("Redo the last undone operation (Ctrl+Y).")
        self._set_redo_icon(self.redo_btn)
        self.redo_btn.setEnabled(False)
        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.setToolTip("Reload the commit history from git.")
        self._set_refresh_icon(self.refresh_btn)
        self.exit_btn = QPushButton("Exit")
        if not self.browse_mode:
            self.exit_btn.setToolTip("Close the application and all child windows.")
        else:
            self.exit_btn.setToolTip("Close the application.")
        self._set_exit_icon(self.exit_btn)
        self.exit_btn.setStyleSheet("color: red; font-weight: bold;")

        self.failsafe_btn = QPushButton("")
        self.failsafe_btn.setToolTip("Reset hard to START_TIME_HEAD.")
        self.best_commit_btn = QPushButton("Reset Hard to BEST_COMMITID (Not Set)")
        self.best_commit_btn.setToolTip("Reset hard to the marked BEST_COMMITID.")
        self.best_commit_btn.setEnabled(False)
        self.custom_reset_btn = QPushButton("Enter commit id to reset hard to")
        self.custom_reset_btn.setToolTip("Reset hard to a commit id you enter.")

        for btn in [self.exit_viewer_mode_btn, self.rescan_btn, self.repo_btn, self.pop_stash_btn, self.undo_btn, self.redo_btn, self.refresh_btn, self.exit_btn, self.theme_menu_btn]:
            btn.setMinimumHeight(40)
            btn.setMinimumWidth(100)
        self.failsafe_btn.setMinimumHeight(40)
        self.best_commit_btn.setMinimumHeight(40)
        self.custom_reset_btn.setMinimumHeight(40)

        self.exit_viewer_mode_btn.clicked.connect(self.handle_exit_viewer_mode)
        self.rescan_btn.clicked.connect(self.handle_rescan_repo)
        self.git_diff_btn.clicked.connect(lambda: self.handle_view_unstaged_diff())
        self.git_status_btn.clicked.connect(self.handle_git_status)
        self.full_height_fetch_btn.clicked.connect(self.handle_git_pull)
        self.full_height_push_btn.clicked.connect(self.handle_git_push_force)
        self.pop_stash_btn.clicked.connect(self.handle_pop_managed_stash)
        self.undo_btn.clicked.connect(self.handle_undo)
        self.redo_btn.clicked.connect(self.handle_redo)
        self.refresh_btn.clicked.connect(self.handle_manual_refresh)
        self.failsafe_btn.clicked.connect(self.handle_failsafe_reset)
        self.best_commit_btn.clicked.connect(self.handle_best_commit_reset)
        self.custom_reset_btn.clicked.connect(self.handle_custom_reset)
        self.exit_btn.clicked.connect(self.close)

        # Single row of main buttons
        controls_layout.addWidget(self.theme_menu_btn)
        self.browse_select_btn = QPushButton("Select commits")
        self.browse_select_btn.setToolTip("Enter checkbox selection mode on the commit list.")
        self.browse_select_btn.clicked.connect(self.enter_browse_multi_select)
        self.browse_cancel_select_btn = QPushButton("Cancel selection")
        self.browse_cancel_select_btn.setToolTip("Exit checkbox selection mode.")
        self.browse_cancel_select_btn.setEnabled(False)
        self.browse_cancel_select_btn.clicked.connect(self.exit_browse_multi_select)
        for btn in [self.browse_select_btn, self.browse_cancel_select_btn]:
            btn.setMinimumHeight(40)
            btn.setMinimumWidth(100)
        controls_layout.addWidget(self.browse_select_btn)
        controls_layout.addWidget(self.browse_cancel_select_btn)
        self.reflog_copy_sha_btn = QPushButton("Copy SHA to clipboard")
        self.reflog_copy_sha_btn.setToolTip("Copy the selected reflog entry's SHA to the clipboard.")
        self.reflog_copy_sha_btn.clicked.connect(self.handle_reflog_copy_sha)
        self.reflog_show_log_btn = QPushButton("Show log")
        self.reflog_show_log_btn.setToolTip("Open a read-only history viewer for the selected reflog entry's commit.")
        self.reflog_show_log_btn.clicked.connect(self.handle_reflog_show_log)
        for btn in [self.reflog_copy_sha_btn, self.reflog_show_log_btn]:
            btn.setMinimumHeight(40)
            btn.setMinimumWidth(100)
        controls_layout.addWidget(self.reflog_copy_sha_btn)
        controls_layout.addWidget(self.reflog_show_log_btn)
        self.stash_copy_sha_btn = QPushButton("Copy")
        self.stash_copy_sha_btn.setToolTip("Copy the selected stash's SHA to the clipboard.")
        self.stash_copy_sha_btn.clicked.connect(self.handle_stash_copy_sha)
        self.stash_apply_keep_btn = QPushButton("Apply + Keep")
        self.stash_apply_keep_btn.setToolTip("Apply the selected stash and keep it in the list.")
        self.stash_apply_keep_btn.clicked.connect(self.handle_stash_apply_keep_btn)
        self.stash_apply_drop_btn = QPushButton("Apply + Drop")
        self.stash_apply_drop_btn.setToolTip("Apply the selected stash and drop it after a successful apply.")
        self.stash_apply_drop_btn.clicked.connect(self.handle_stash_apply_drop_btn)
        self.stash_drop_btn = QPushButton("Drop")
        self.stash_drop_btn.setToolTip("Drop the selected stash (asks for confirmation).")
        self.stash_drop_btn.clicked.connect(self.handle_stash_drop_btn)
        for btn in [self.stash_copy_sha_btn, self.stash_apply_keep_btn,
                    self.stash_apply_drop_btn, self.stash_drop_btn]:
            btn.setMinimumHeight(40)
            btn.setMinimumWidth(100)
        controls_layout.addWidget(self.stash_copy_sha_btn)
        controls_layout.addWidget(self.stash_apply_keep_btn)
        controls_layout.addWidget(self.stash_apply_drop_btn)
        controls_layout.addWidget(self.stash_drop_btn)
        self.blame_file_btn = QPushButton("Blame File")
        self.blame_file_btn.setToolTip("Open a blame viewer for this file.")
        self.blame_file_btn.setMinimumHeight(40)
        self.blame_file_btn.setMinimumWidth(100)
        self.blame_file_btn.clicked.connect(self._blame_browse_file)
        controls_layout.addWidget(self.blame_file_btn)

        sep = QFrame()
        sep.setFrameShape(QFrame.VLine)
        sep.setFrameShadow(QFrame.Sunken)
        controls_layout.addWidget(sep)

        bold_font = QFont()
        bold_font.setBold(True)
        self.follow_cb = QCheckBox("Use --follow (git log --follow <file>)")
        self.follow_cb.setFont(bold_font)
        self.follow_cb.setToolTip("Include --follow in git log (tracks renames).")
        self.follow_cb.setChecked(False)
        self.follow_cb.toggled.connect(self._on_follow_toggled)
        controls_layout.addWidget(self.follow_cb)

        controls_layout.addStretch()
        controls_layout.addWidget(self.pop_stash_btn)
        controls_layout.addWidget(self.full_height_fetch_btn)
        controls_layout.addWidget(self.full_height_push_btn)
        controls_layout.addWidget(self.git_diff_btn)
        controls_layout.addWidget(self.git_status_btn)
        controls_layout.addWidget(self.repo_btn)
        controls_layout.addWidget(self.exit_viewer_mode_btn)
        self.browse_cherry_pick_btn = QPushButton("Cherry-pick selected commit(s)")
        self.browse_cherry_pick_btn.setToolTip(
            "Cherry-pick the currently selected commit (single) or the checked "
            "commits (in multi-select mode).")
        self.browse_cherry_pick_btn.clicked.connect(self.handle_browse_cherry_pick)
        self.browse_cherry_pick_btn.setMinimumHeight(40)
        self.browse_cherry_pick_btn.setMinimumWidth(100)
        controls_layout.addWidget(self.browse_cherry_pick_btn)
        controls_layout.addWidget(self.rescan_btn)
        controls_layout.addWidget(self.undo_btn)
        controls_layout.addWidget(self.redo_btn)
        controls_layout.addWidget(self.refresh_btn)
        controls_layout.addWidget(self.exit_btn)

        if self.browse_mode:
            for btn in [self.theme_menu_btn, self.repo_btn, self.rescan_btn, self.undo_btn, self.redo_btn]:
                btn.setVisible(False)

        layout.addLayout(controls_layout)

        # controls_layout is a parentless QHBoxLayout; its children are only
        # reparented (cease being top-level) once the layout is installed on
        # `layout` above. setVisible(True) on a parentless widget opens a real
        # top-level window that is destroyed again on reparent - a visible
        # flash on Windows. All mode-specific show/hide calls must come after
        # addLayout, never between addWidget and addLayout.
        for btn in [self.browse_select_btn, self.browse_cancel_select_btn]:
            btn.setVisible(bool(self.browse_branch) and not self.cli_mode)
        for btn in [self.reflog_copy_sha_btn, self.reflog_show_log_btn]:
            btn.setVisible(bool(self.browse_reflog or self.browse_tags))
        for btn in [self.stash_copy_sha_btn, self.stash_apply_keep_btn,
                    self.stash_apply_drop_btn, self.stash_drop_btn]:
            btn.setVisible(bool(self.browse_stash))
        self.blame_file_btn.setVisible(bool(self.browse_file) and not getattr(self, 'browse_is_dir', False))
        self.follow_cb.setVisible(bool(self.browse_file) and not getattr(self, 'browse_is_dir', False))
        self.git_diff_btn.setVisible(not self.browse_mode)
        self.git_status_btn.setVisible(not self.browse_mode)
        self.exit_viewer_mode_btn.setVisible(self.viewer_mode and not self.browse_mode)
        self.browse_cherry_pick_btn.setVisible(bool(self.browse_branch) and not self.cli_mode)

        # Add failsafe options as a distinct row below the other controls
        self.failsafe_group = QGroupBox("Fail-safe")
        self.failsafe_group.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        failsafe_layout = QHBoxLayout()
        failsafe_layout.addWidget(self.failsafe_btn)
        failsafe_layout.addWidget(self.best_commit_btn)
        failsafe_layout.addWidget(self.custom_reset_btn)
        self.failsafe_group.setLayout(failsafe_layout)
        layout.addWidget(self.failsafe_group)
        self.failsafe_group.setVisible(not self.browse_mode)

        # Squash multiple commits group
        self.multi_select_mode = False
        self.squash_group = QGroupBox("Select multiple commits")
        self.squash_group.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        squash_layout = QHBoxLayout()
        self.multi_select_btn = QPushButton("Select multiple commits")
        self.multi_select_btn.setToolTip("Select multiple commits.")
        self.multiselect_menu_btn = QPushButton("Perform action on selected commits")
        self.multiselect_menu_btn.setToolTip("Choose an action to apply to the selected commits.")
        self.multiselect_menu_menu = QMenu(self)
        self.squash_selected_action = QAction("Squash selected commits", self)
        self.squash_selected_action.setToolTip("Squash the selected commits into one.")
        self.squash_selected_action.triggered.connect(self.handle_squash_selected)
        self.mark_selected_action = QAction("Mark selected commits", self)
        self.mark_selected_action.setToolTip("Mark all the selected commits.")
        self.mark_selected_action.triggered.connect(self.handle_mark_selected)
        self.drop_selected_action = QAction("Drop selected commits", self)
        self.drop_selected_action.setToolTip("Drop the selected commits.")
        self.drop_selected_action.triggered.connect(self.handle_drop_selected)
        self.move_selected_action = QAction("Move selected commits", self)
        self.move_selected_action.setToolTip("Drag the selected commits to a new position to reorder them.")
        self.move_selected_action.triggered.connect(self.handle_move_selected_info)
        self.multiselect_menu_menu.addAction(self.squash_selected_action)
        self.multiselect_menu_menu.addAction(self.mark_selected_action)
        self.multiselect_menu_menu.addAction(self.drop_selected_action)
        self.multiselect_menu_menu.addAction(self.move_selected_action)
        self.multiselect_menu_menu.addSeparator()

        self.create_patch_menu = QMenu("Create patch(s) from selected commits", self)
        self.create_patch_menu.setToolTip("Generate patch files from the selected commits.")
        self.create_patch_consolidated_action = QAction("Consolidated single patch", self)
        self.create_patch_consolidated_action.setToolTip("Combine all selected commits into one unified-diff patch.")
        self.create_patch_consolidated_action.triggered.connect(
            lambda: self.handle_create_patch_selected(consolidated=True))
        self.create_patch_multiple_action = QAction("Multiple patches", self)
        self.create_patch_multiple_action.setToolTip("Create one format-patch file per selected commit.")
        self.create_patch_multiple_action.triggered.connect(
            lambda: self.handle_create_patch_selected(consolidated=False))
        self.create_patch_menu.addAction(self.create_patch_consolidated_action)
        self.create_patch_menu.addAction(self.create_patch_multiple_action)
        self.multiselect_menu_menu.addMenu(self.create_patch_menu)
        self.multiselect_menu_menu.addSeparator()
        self.difftool_selected_action = QAction("Git Difftool (requires exactly 2 commits)", self)
        self.difftool_selected_action.setToolTip("Run 'git difftool' between the two selected commits.")
        self.difftool_selected_action.triggered.connect(self.handle_difftool_selected)
        self.multiselect_menu_menu.addAction(self.difftool_selected_action)
        self.copy_shas_selected_action = QAction("Copy selected SHAs to clipboard", self)
        self.copy_shas_selected_action.setToolTip("Copy the SHAs of all selected commits to the clipboard (in order).")
        self.copy_shas_selected_action.triggered.connect(self.handle_copy_selected_shas)
        self.multiselect_menu_menu.addAction(self.copy_shas_selected_action)
        self.multiselect_menu_btn.setMenu(self.multiselect_menu_menu)
        self.cancel_multi_btn = QPushButton("Cancel multiple selection")
        self.cancel_multi_btn.setToolTip("Cancel multi-select mode.")
        self.multiselect_menu_btn.setEnabled(False)
        self.cancel_multi_btn.setEnabled(False)
        for btn in [self.multi_select_btn, self.multiselect_menu_btn, self.cancel_multi_btn]:
            btn.setMinimumHeight(40)
        self.multi_select_btn.clicked.connect(self.enter_multi_select_mode)
        self.cancel_multi_btn.clicked.connect(self.handle_cancel_multi_select)
        squash_layout.addWidget(self.multi_select_btn)
        squash_layout.addWidget(self.multiselect_menu_btn)
        squash_layout.addWidget(self.cancel_multi_btn)
        self.squash_group.setLayout(squash_layout)
        layout.addWidget(self.squash_group)

        # Remote/upstream controls group box
        self.origin_group = QGroupBox("Remote / Upstream")
        self.origin_group.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        origin_layout = QHBoxLayout()
        self.fetch_btn = QPushButton("git fetch/pull")
        self.fetch_btn.setToolTip(
            "Fetch from the remote and integrate changes — choose merge, "
            "rebase, or fetch only.")
        self.reset_origin_btn = QPushButton("git reset --hard @{upstream}")
        self.reset_origin_btn.setToolTip(
            "Reset hard to the branch's resolved upstream tracking ref "
            "(configured upstream, or origin/<branch> when no upstream is set).")
        self.push_force_btn = QPushButton("git push [--force]")
        self.push_force_btn.setToolTip("Push commits to remote (options: normal, force, force-with-lease).")
        for btn in [self.fetch_btn, self.reset_origin_btn, self.push_force_btn]:
            btn.setMinimumHeight(40)
            btn.setMinimumWidth(120)
        self.fetch_btn.clicked.connect(self.handle_git_pull)
        self.reset_origin_btn.clicked.connect(self.handle_git_reset_hard_origin)
        self.push_force_btn.clicked.connect(self.handle_git_push_force)
        origin_layout.addWidget(self.fetch_btn)
        origin_layout.addWidget(self.reset_origin_btn)
        origin_layout.addWidget(self.push_force_btn)
        self.origin_group.setLayout(origin_layout)
        layout.addWidget(self.origin_group)

        # Rebase group box
        self.rebase_group = QGroupBox("Rebase")
        self.rebase_group.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        rebase_layout = QHBoxLayout()
        self.rebase_master_btn = QPushButton("git rebase master")
        self.rebase_master_btn.setToolTip("Rebase the current branch onto master.")
        self.rebase_main_btn = QPushButton("git rebase main")
        self.rebase_main_btn.setToolTip("Rebase the current branch onto main.")
        self.rebase_custom_btn = QPushButton("Enter branch/sha to rebase on top of")
        self.rebase_custom_btn.setToolTip("Rebase onto a branch/sha you enter.")
        for btn in [self.rebase_master_btn, self.rebase_main_btn, self.rebase_custom_btn]:
            btn.setMinimumHeight(40)
            btn.setMinimumWidth(120)
        self.rebase_master_btn.clicked.connect(self.handle_git_rebase_master)
        self.rebase_main_btn.clicked.connect(self.handle_git_rebase_main)
        self.rebase_custom_btn.clicked.connect(self.handle_git_rebase_custom)
        rebase_layout.addWidget(self.rebase_master_btn)
        rebase_layout.addWidget(self.rebase_main_btn)
        rebase_layout.addWidget(self.rebase_custom_btn)
        self.rebase_group.setLayout(rebase_layout)
        layout.addWidget(self.rebase_group)

        # ── Status Bar ──
        status_bar = self.statusBar()
        status_widget = QWidget()
        status_layout = QHBoxLayout(status_widget)
        status_layout.setContentsMargins(4, 0, 4, 0)
        status_layout.setSpacing(6)

        # Zoom controls
        zoom_label = QLabel("Zoom:")
        self.sb_zoom_out_btn = QPushButton("–")
        self.sb_zoom_out_btn.setFixedSize(26, 22)
        self.sb_zoom_out_btn.setToolTip("Zoom out.")
        self.sb_zoom_out_btn.setStyleSheet("padding: 0px;")
        self.zoom_percent_label = QLabel("100%")
        self.zoom_percent_label.setFixedWidth(40)
        self.zoom_percent_label.setAlignment(Qt.AlignCenter)
        self.sb_zoom_in_btn = QPushButton("+")
        self.sb_zoom_in_btn.setFixedSize(26, 22)
        self.sb_zoom_in_btn.setToolTip("Zoom in.")
        self.sb_zoom_in_btn.setStyleSheet("padding: 0px;")
        self.sb_zoom_in_btn.clicked.connect(self.handle_zoom_in)
        self.sb_zoom_out_btn.clicked.connect(self.handle_zoom_out)

        status_layout.addWidget(zoom_label)
        status_layout.addWidget(self.sb_zoom_out_btn)
        status_layout.addWidget(self.zoom_percent_label)
        status_layout.addWidget(self.sb_zoom_in_btn)

        if self.browse_mode:
            for w in [zoom_label, self.sb_zoom_out_btn, self.zoom_percent_label,
                      self.sb_zoom_in_btn]:
                w.setVisible(False)

        sep1 = QLabel("|")
        sep1.setStyleSheet("color: gray;")
        status_layout.addWidget(sep1)
        if self.browse_mode:
            sep1.setVisible(False)

        # Configure button replaces the visibility checkboxes (origin, rebase,
        # squash, local branches, stats, date) with a Show/Hide menu.
        self.configure_btn = QPushButton("Configure")
        self.configure_btn.setToolTip("Configure which controls are visible.")
        self.configure_btn.setStyleSheet("padding: 0px 8px;")
        self.configure_btn.setFixedHeight(22)
        self._set_configure_icon(self.configure_btn)
        self.configure_btn.clicked.connect(self._show_configure_menu)

        self.configure_menu = self._build_configure_menu()
        if self.browse_mode:
            for action in [self.show_origin_action, self.show_rebase_action,
                           self.show_squash_action]:
                action.setEnabled(False)

        self.always_on_top_cb = QCheckBox("Always On Top")
        self.always_on_top_cb.setToolTip("Keep the window on top.")
        self.always_on_top_cb.toggled.connect(self._on_always_on_top_toggled)
        status_layout.addWidget(self.always_on_top_cb)

        sep_ontop = QLabel("|")
        sep_ontop.setStyleSheet("color: gray;")
        status_layout.addWidget(sep_ontop)

        status_layout.addStretch()

        self.version_label = QLabel(self._current_version_text())
        self.version_label.setToolTip("Current tool version.")
        status_layout.addWidget(self.version_label)

        self.update_label = QLabel("")
        self.update_label.setVisible(False)
        status_layout.addWidget(self.update_label)

        self._update_status_timer = QTimer(self)
        self._update_status_timer.setSingleShot(True)
        self._update_status_timer.setInterval(self._UPDATE_STATUS_AUTO_HIDE_MS)
        self._update_status_timer.timeout.connect(self._clear_update_status)

        sep3 = QLabel("|")
        sep3.setStyleSheet("color: gray;")
        status_layout.addWidget(sep3)

        status_layout.addWidget(self.configure_btn)

        sep_configure = QLabel("|")
        sep_configure.setStyleSheet("color: gray;")
        status_layout.addWidget(sep_configure)

        self.total_commits_label = QLabel("Total: 0")
        self.total_commits_label.setStyleSheet("font-weight: bold;")
        status_layout.addWidget(self.total_commits_label)

        sep4 = QLabel("|")
        sep4.setStyleSheet("color: gray;")
        status_layout.addWidget(sep4)

        self.showing_commits_label = QLabel("Showing: 0")
        self.showing_commits_label.setStyleSheet("font-weight: bold;")
        status_layout.addWidget(self.showing_commits_label)

        self.load_more_btn = QPushButton("Load 100 more")
        self.load_more_btn.setVisible(False)
        self.load_more_btn.setCursor(Qt.PointingHandCursor)
        self.load_more_btn.setStyleSheet(
            "QPushButton { color: #0055cc; border: none; font-weight: bold; padding: 0; }"
            "QPushButton:hover { text-decoration: underline; }")
        self.load_more_btn.clicked.connect(self.load_more)
        status_layout.addWidget(self.load_more_btn)

        self.sep_merge = QLabel("|")
        self.sep_merge.setStyleSheet("color: gray;")
        self.sep_merge.setVisible(False)
        status_layout.addWidget(self.sep_merge)

        self.merge_commits_label = QLabel("Merge: 0")
        self.merge_commits_label.setStyleSheet("font-weight: bold;")
        self.merge_commits_label.setVisible(False)
        status_layout.addWidget(self.merge_commits_label)

        status_bar.addPermanentWidget(status_widget, 1)


        # Keyboard Shortcuts
        self.slash_shortcut = QShortcut(QKeySequence("/"), self)
        self.slash_shortcut.activated.connect(self.handle_slash_shortcut)

        self.esc_shortcut = QShortcut(QKeySequence("Esc"), self)
        self.esc_shortcut.setContext(Qt.ApplicationShortcut)
        self.esc_shortcut.activated.connect(self.handle_esc_shortcut)

        self.f5_shortcut = QShortcut(QKeySequence("F5"), self)
        self.f5_shortcut.activated.connect(self.handle_manual_refresh)

        if not self.browse_mode:
            self.shift_f5_shortcut = QShortcut(QKeySequence("Shift+F5"), self)
            self.shift_f5_shortcut.activated.connect(self.handle_rescan_repo)

        self.ctrl_f_shortcut = QShortcut(QKeySequence.Find, self)
        self.ctrl_f_shortcut.activated.connect(self.show_search_bar)

        self.ctrl_q_shortcut = QShortcut(QKeySequence.Quit, self)
        self.ctrl_q_shortcut.activated.connect(self.close)

        self.ctrl_z_shortcut = QShortcut(QKeySequence.Undo, self)
        self.ctrl_z_shortcut.activated.connect(self.handle_undo_shortcut)

        self.ctrl_y_shortcut = QShortcut(QKeySequence("Ctrl+Y"), self)
        self.ctrl_y_shortcut.activated.connect(self.handle_redo_shortcut)

        if not self.browse_mode and getattr(self, 'is_running_from_repo', False):
            self.ctrl_alt_f5_shortcut = QShortcut(QKeySequence("Ctrl+F9"), self)
            self.ctrl_alt_f5_shortcut.activated.connect(self._handle_restart_if_updated)
            _log("[shortcut] Ctrl+F9 registered")

        if not self.browse_mode and getattr(self, 'is_running_from_repo', False):
            self.f9_shortcut = QShortcut(QKeySequence("F9"), self)
            self.f9_shortcut.activated.connect(self._handle_restart)

        # A grey veil over the whole browse window marks it as a read-only viewer.
        self._browse_overlay = None
        if self.browse_mode:
            self._browse_overlay = BrowseDimOverlay(self, self.is_dark_theme)
            self._browse_overlay.raise_()

        # Create the commit-list filter controller.
        from lib.commit_filter_controller import CommitFilterController
        self._filter_controller = CommitFilterController(
            self, self.list_widget, self.commit_cache, self.repo_path,
            self.commit_search_edit, self.commit_filter_by_files_cb, self.commit_filter_by_diff_cb,
            self.commit_filter_by_author_cb, self.commit_search_prev_btn, self.commit_search_next_btn,
            self.commit_filter_status_label,
            self.showing_commits_label, self.sep_merge, self.merge_commits_label,
            MATCH_ROLE, _diff_search_matches, get_commit_files_with_status,
            get_commit_diff, self.settings, self._sk)

    def _current_version_text(self):
        head = getattr(self, "start_time_tool_head", None)
        version = str(head)[:8] if head else "unknown"
        return f"Version: {version}"

    def _clear_update_status(self):
        self._set_update_status("idle")

    def _set_update_status(self, state, remote_sha=None):
        """Update the status-bar update indicator.

        States: idle, checking, available, up_to_date, failed, restart_required.
        """
        timer = getattr(self, "_update_status_timer", None)
        if timer is not None:
            timer.stop()
        label = getattr(self, "update_label", None)
        if label is None:
            return

        if state == "idle":
            label.clear()
            label.setVisible(False)
            label.setToolTip("")
            return

        if state == "checking":
            text = "Checking for updates\u2026"
            style = "color: gray;"
            tooltip = "Checking GitHub for a newer version."
            auto_hide = False
        elif state == "available":
            short_sha = (remote_sha or "")[:8]
            text = f"Update available: {short_sha}" if short_sha else "Update available"
            style = "color: orange; font-weight: bold;"
            tooltip = "Go to Configure > Check for updates"
            auto_hide = False
        elif state == "up_to_date":
            text = "Up to date"
            style = "color: #2e9e4f; font-weight: bold;"
            tooltip = "This is the latest version."
            auto_hide = True
        elif state == "failed":
            text = "Update check failed"
            style = "color: #d9534f;"
            tooltip = "Could not reach GitHub. Use Configure > Check for updates to retry."
            auto_hide = False
        elif state == "restart_required":
            text = "Restart required"
            style = "color: orange; font-weight: bold;"
            tooltip = "Restart the tool to load the downloaded update."
            auto_hide = False
        else:
            label.clear()
            label.setVisible(False)
            label.setToolTip("")
            return

        label.setText(f"  \u2022  {text}")
        label.setStyleSheet(style)
        label.setToolTip(tooltip)
        label.setVisible(True)
        if auto_hide and timer is not None:
            timer.start()

    def _on_follow_toggled(self, checked):
        if hasattr(self, 'load_history'):
            self.load_history()

    def _on_side_commit_header_toggled(self, expanded):
        splitter = self.right_splitter
        handle = splitter.handle(1)
        if expanded:
            if hasattr(self, '_splitter_filter'):
                handle.removeEventFilter(self._splitter_filter)
                self._splitter_filter = None
            splitter.setCollapsible(0, False)
            self.right_top_widget.setMinimumHeight(60)
            if not self._full_diff_view:
                splitter.setSizes([150, 650])
        else:
            self.right_top_widget.setMinimumHeight(0)
            splitter.setCollapsible(0, True)
            header = splitter.widget(0).layout().itemAt(0).widget()
            header_height = header.sizeHint().height()
            splitter.setSizes([header_height, 1000])
            self._splitter_filter = CollapsibleSplitterFilter(splitter)
            handle.installEventFilter(self._splitter_filter)

    def _toggle_full_diff_view(self):
        splitter = self.right_splitter
        self._full_diff_view = not self._full_diff_view
        if self._full_diff_view:
            # Remember whether commit message was visible before entering full height
            self._was_commit_msg_visible = self.side_commit_msg.isVisible()
            # Enter full view: collapse commit message, maximize diff
            if self.side_commit_msg.isVisible():
                self.side_commit_header.toggle()
            # Hide all bottom controls
            for w in [self.failsafe_group, self.origin_group,
                      self.squash_group, self.rebase_group]:
                w.setVisible(False)
            self.full_view_btn.setText("\u25B2 Show buttons \u25B2")
            self.full_view_btn.setToolTip("Show bottom controls and restore normal view.")
        else:
            # Exit full view: restore commit message to its prior state
            was_visible = getattr(self, '_was_commit_msg_visible', True)
            if was_visible and not self.side_commit_msg.isVisible():
                self.side_commit_header.toggle()
            elif not was_visible and self.side_commit_msg.isVisible():
                self.side_commit_header.toggle()

            if self.side_commit_msg.isVisible():
                splitter.setCollapsible(0, False)
                self.right_top_widget.setMinimumHeight(60)
                splitter.setSizes([150, 650])
            else:
                self.right_top_widget.setMinimumHeight(0)
                splitter.setCollapsible(0, True)
                header = splitter.widget(0).layout().itemAt(0).widget()
                header_height = header.sizeHint().height()
                splitter.setSizes([header_height, 1000])
                if not getattr(self, '_splitter_filter', None):
                    self._splitter_filter = CollapsibleSplitterFilter(splitter)
                    splitter.handle(1).installEventFilter(self._splitter_filter)
            # Restore bottom controls based on their configured visibility
            if not self.browse_mode:
                self.failsafe_group.setVisible(True)
            self.origin_group.setVisible(self.show_origin_options)
            self.squash_group.setVisible(self.show_multiselect_options)
            self.rebase_group.setVisible(self.show_rebase_options)
            self.full_view_btn.setText("\u25BC Full Height \u25BC")
            self.full_view_btn.setToolTip("Expand diff pane to full height, hiding the commit message.")

        self._update_full_height_network_buttons()

    def _update_full_height_network_buttons(self):
        """Show the Fetch/Pull and Push shortcuts only in full-height mode."""
        for btn in (self.full_height_fetch_btn, self.full_height_push_btn):
            btn.setVisible(self._full_diff_view)

    def _toggle_filewise_file_list(self):
        _log("[diff] _toggle_filewise_file_list start")
        file_list = self.filewise_file_list
        visible = file_list.isVisible()
        file_list.setVisible(not visible)
        _log("[diff] _toggle_filewise_file_list setVisible done")
        arrow = "\u25B6" if visible else "\u25BC"  # ▶ collapsed, ▼ expanded
        self.diff_tab_widget.setTabText(self._filewise_tab_idx,
                                       f"{arrow} File-wise Diff")
        if visible:
            self.filewise_splitter.setSizes([0, 1000])
            self.filewise_splitter.handle(1).setEnabled(False)
        else:
            self.filewise_splitter.setSizes([100, 300])
            self.filewise_splitter.handle(1).setEnabled(True)
        _log("[diff] _toggle_filewise_file_list done")

    def _toggle_treewise_file_list(self):
        tree = self.treewise_tree
        visible = tree.isVisible()
        tree.setVisible(not visible)
        arrow = "\u25B6" if visible else "\u25BC"
        self.diff_tab_widget.setTabText(self._treewise_tab_idx,
                                       f"{arrow} Tree-wise Diff")
        if visible:
            self.treewise_splitter.setSizes([0, 1000])
            self.treewise_splitter.handle(1).setEnabled(False)
        else:
            self.treewise_splitter.setSizes([100, 300])
            self.treewise_splitter.handle(1).setEnabled(True)

    def _on_tab_bar_clicked(self, idx):
        _log(f"[diff] _on_tab_bar_clicked idx={idx} current={self.diff_tab_widget.currentIndex()}")
        if idx == self.diff_tab_widget.currentIndex():
            # Clicking the active tab toggles file list visibility
            if idx == getattr(self, '_filewise_tab_idx', -1):
                self._toggle_filewise_file_list()
            elif idx == getattr(self, '_treewise_tab_idx', -1):
                self._toggle_treewise_file_list()
        else:
            # Switching to a different tab: auto-expand its file list
            if idx == getattr(self, '_filewise_tab_idx', -1) and not self.filewise_file_list.isVisible():
                self._toggle_filewise_file_list()
            elif idx == getattr(self, '_treewise_tab_idx', -1) and not self.treewise_tree.isVisible():
                self._toggle_treewise_file_list()

    def _handle_restart_if_updated(self):
        """Hidden shortcut (Ctrl+F9): check if the tool's repo has new commits
        and optionally restart with the latest version."""
        _log("[restart] shortcut triggered")
        if not getattr(self, 'is_running_from_repo', False):
            _log("[restart] not running from repo, skipping")
            return
        from lib.git_helpers import get_head_sha
        current_head = get_head_sha(self._tool_repo_path)
        _log(f"[restart] tool_repo={self._tool_repo_path}, start_head={self.start_time_tool_head}, current_head={current_head}")
        if current_head == self.start_time_tool_head:
            QMessageBox.information(self, "No Update",
                                    "Tool repository is already at the latest version.")
            return
        reply = QMessageBox.question(
            self, "Update Available",
            f"Tool repository has new commits since startup.\n\n"
            f"Started at: {self.start_time_tool_head}\n"
            f"Current:    {current_head}\n\n"
            "Restart with the latest version?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply != QMessageBox.Yes:
            return
        self._handle_restart()

    def _handle_restart(self):
        """Spawn a new process with the same args and quit this one."""
        from PySide6.QtWidgets import QMessageBox
        reply = QMessageBox.question(
            self, "Restart",
            "Restart the tool now?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply != QMessageBox.Yes:
            return
        from lib.app_window.helpers import _relaunch
        _relaunch()

    def handle_git_status(self):
        import subprocess
        from PySide6.QtWidgets import (
            QDialog, QVBoxLayout, QHBoxLayout, QTextEdit,
            QPushButton, QApplication, QMainWindow,
        )
        from lib.app_window.helpers import mono_font
        try:
            result = subprocess.run(
                ["git", "status"],
                cwd=self.repo_path,
                capture_output=True, text=True, timeout=10,
            )
            output = result.stdout or result.stderr or "(no output)"
        except Exception as e:
            output = f"Error running git status: {e}"

        # crash testing code
        #a = [1, 2, 3]
        #print(a[100])
        #import ctypes
        #ctypes.string_at(0)

        dlg = QDialog(self)
        dlg.setWindowTitle("git status")
        dlg.setMinimumSize(600, 400)

        layout = QVBoxLayout(dlg)

        text_edit = QTextEdit()
        text_edit.setReadOnly(True)
        text_edit.setPlainText(output)
        font_size = getattr(self, 'current_font_size', 10)
        font_family = getattr(self, 'current_font_family', None)
        text_edit.setFont(mono_font(font_size, family=font_family))
        layout.addWidget(text_edit)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        copy_btn = QPushButton("Copy to Clipboard")
        copy_btn.setMinimumWidth(140)
        copy_btn.setProperty("class", "dialog-btn")
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(output))
        btn_layout.addWidget(copy_btn)

        close_btn = QPushButton("Close")
        close_btn.setMinimumWidth(80)
        close_btn.setProperty("class", "dialog-btn")
        close_btn.clicked.connect(dlg.accept)
        btn_layout.addWidget(close_btn)

        layout.addLayout(btn_layout)
        dlg.exec()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if getattr(self, '_browse_overlay', None) is not None:
            self._browse_overlay.setGeometry(self.rect())

    def showEvent(self, event):
        super().showEvent(event)
        # On Windows, polishing a widget while the app stylesheet is active
        # silently resets its explicit font to the app default. For every
        # window except the first, apply_theme() skips setStyleSheet (the
        # stylesheet is already installed), so the first polish happens right
        # here at show() and would wipe the fonts set during load_settings().
        # Re-apply them post-polish so the configured font sticks (the first
        # window already gets this via the setStyleSheet re-polish inside its
        # apply_theme()). Harmless and idempotent elsewhere.
        self.update_font()
        if getattr(self, '_browse_overlay', None) is not None:
            self._browse_overlay.setGeometry(self.rect())
            self._browse_overlay.raise_()
