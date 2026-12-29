from PySide6.QtCore import (
    QPoint,
    Qt,
)
from PySide6.QtGui import (
    QAction,
)
from PySide6.QtWidgets import (
    QApplication,
    QMenu,
    QMessageBox,
)
from lib.git_helpers import (
    _shas_match,
    get_commit_files,
    local_contains_remote_commit,
)
from lib.app_window.helpers import (
    _log,
    add_open_with_system_default_action,
    MATCH_ROLE,
    mono_font,
)


class MenusMixin:
    """Context menus, configure/repo menus, and move operations."""

    def _build_configure_menu(self):
        """Builds the status-bar configure menu: a 'Show/Hide' submenu with
        checkable actions controlling which markers/columns are visible."""
        menu = QMenu(self)

        self.show_origin_action = QAction("Show Remote Controls", self)
        self.show_origin_action.setCheckable(True)
        self.show_origin_action.setChecked(self.show_origin_options)
        self.show_origin_action.setToolTip(
            "Show remote controls (fetch/pull, reset to upstream, push).")
        self.show_origin_action.toggled.connect(self.on_origin_visibility_toggled)

        self.show_rebase_action = QAction("Show Rebase", self)
        self.show_rebase_action.setCheckable(True)
        self.show_rebase_action.setChecked(self.show_rebase_options)
        self.show_rebase_action.setToolTip("Show rebase markers.")
        self.show_rebase_action.toggled.connect(self.on_rebase_visibility_toggled)

        self.show_squash_action = QAction("Show Multi-Select", self)
        self.show_squash_action.setCheckable(True)
        self.show_squash_action.setChecked(self.show_multiselect_options)
        self.show_squash_action.setToolTip("Show the multi-select controls for squashing, marking, dropping, or moving commits.")
        self.show_squash_action.toggled.connect(self.on_squash_visibility_toggled)

        self.show_local_branches_action = QAction("Show Local Branches", self)
        self.show_local_branches_action.setCheckable(True)
        self.show_local_branches_action.setChecked(self.show_local_branches)
        self.show_local_branches_action.setToolTip("Show local branch markers.")
        self.show_local_branches_action.toggled.connect(self.on_local_branches_visibility_toggled)

        self.show_tags_action = QAction("Show Tags", self)
        self.show_tags_action.setCheckable(True)
        self.show_tags_action.setChecked(self.show_tags)
        self.show_tags_action.setToolTip("Show tag markers.")
        self.show_tags_action.toggled.connect(self.on_tags_visibility_toggled)

        self.show_stats_action = QAction("Show Stats", self)
        self.show_stats_action.setCheckable(True)
        self.show_stats_action.setChecked(self.show_stats)
        self.show_stats_action.setToolTip("Show per-commit line stats.")
        self.show_stats_action.toggled.connect(self._on_stats_toggled)

        self.show_date_action = QAction("Show Date", self)
        self.show_date_action.setCheckable(True)
        self.show_date_action.setChecked(self.show_date)
        self.show_date_action.setToolTip("Show commit dates.")
        self.show_date_action.toggled.connect(self._on_date_toggled)

        self.show_author_action = QAction("Show Author", self)
        self.show_author_action.setCheckable(True)
        self.show_author_action.setChecked(self.show_author)
        self.show_author_action.setToolTip("Show commit author names.")
        self.show_author_action.toggled.connect(self._on_author_toggled)

        self.show_diffs_action = QAction("Show Diffs", self)
        self.show_diffs_action.setCheckable(True)
        self.show_diffs_action.setChecked(self.show_diffs)
        self.show_diffs_action.setToolTip("Show or hide the right-side diff panel.")
        self.show_diffs_action.toggled.connect(self.on_diffs_visibility_toggled)

        show_hide = menu.addMenu("Show/Hide")
        show_hide.addAction(self.show_origin_action)
        show_hide.addAction(self.show_rebase_action)
        show_hide.addAction(self.show_squash_action)
        show_hide.addAction(self.show_local_branches_action)
        show_hide.addAction(self.show_tags_action)
        show_hide.addSeparator()
        show_hide.addAction(self.show_stats_action)
        show_hide.addAction(self.show_date_action)
        show_hide.addAction(self.show_author_action)
        show_hide.addSeparator()
        show_hide.addAction(self.show_diffs_action)
        show_hide.addSeparator()
        self.reset_columns_action = QAction("Reset Column Widths", self)
        self.reset_columns_action.setToolTip("Reset author, stats, and date column widths to defaults.")
        self.reset_columns_action.triggered.connect(self._reset_column_widths)
        show_hide.addAction(self.reset_columns_action)

        menu.addSeparator()

        self.fonts_action = QAction("Fonts", self)
        self.fonts_action.setToolTip("Choose the monospace font and size.")
        self.fonts_action.triggered.connect(lambda *_: self._configure_fonts())

        self.external_tools_action = QAction("External tools integration", self)
        self.external_tools_action.setToolTip("Configure external tool integrations.")
        self.external_tools_action.triggered.connect(lambda *_: self._configure_external_tools())

        self.help_action = QAction("Help", self)
        self.help_action.setToolTip("Show usage help.")
        self.help_action.triggered.connect(lambda *_: self._show_help_dialog())

        self.check_updates_action = QAction("Check for updates", self)
        self.check_updates_action.setToolTip("Check for a newer version online.")
        self.check_updates_action.triggered.connect(lambda *_: self.handle_check_for_updates())

        from lib.settings_store import tool_settings
        _settings = tool_settings()
        self.auto_check_updates_action = QAction("Check for updates at startup", self)
        self.auto_check_updates_action.setCheckable(True)
        self.auto_check_updates_action.setChecked(_settings.value("startup/auto_check_updates", True, type=bool))
        self.auto_check_updates_action.setToolTip("Automatically check for updates when the tool starts.")
        self.auto_check_updates_action.toggled.connect(self._on_auto_check_updates_toggled)

        menu.addAction(self.fonts_action)
        menu.addAction(self.external_tools_action)
        menu.addAction(self.help_action)
        menu.addAction(self.check_updates_action)
        menu.addSeparator()
        menu.addAction(self.auto_check_updates_action)
        menu.addSeparator()
        self.preferences_action = QAction("Preferences…", self)
        self.preferences_action.setToolTip("Open preferences.")
        self.preferences_action.triggered.connect(lambda *_: self._show_preferences())
        menu.addAction(self.preferences_action)
        self.reset_prefs_action = QAction("Reset Preferences", self)
        self.reset_prefs_action.setToolTip("Reset all preferences to defaults and restart.")
        self.reset_prefs_action.triggered.connect(lambda *_: self._reset_preferences())
        menu.addAction(self.reset_prefs_action)

        if getattr(self, 'is_running_from_repo', False):
            menu.addSeparator()
            self.restart_action = QAction("Restart", self)
            self.restart_action.setToolTip("Restart the tool with the latest version from source.")
            self.restart_action.triggered.connect(self._handle_restart)
            menu.addAction(self.restart_action)

        return menu

    def _show_configure_menu(self):
        """Pops up the configure menu under the status-bar Configure button."""
        self.configure_menu.popup(
            self.configure_btn.mapToGlobal(QPoint(0, self.configure_btn.height())))

    def _on_auto_check_updates_toggled(self, checked):
        """Save the auto-check-for-updates preference."""
        from lib.settings_store import tool_settings
        settings = tool_settings()
        settings.setValue("startup/auto_check_updates", checked)
        _log(f"[startup_check] auto-check updates {'enabled' if checked else 'disabled'}")

    def _handle_startup_update_result(self, remote_sha):
        self._update_in_flight = False
        if not remote_sha:
            _log("[startup_check] network error or no response, skipping", flush=True)
            self._set_update_status("failed")
            return
        local_head = self.start_time_tool_full_head
        if _shas_match(local_head, remote_sha):
            _log(f"[startup_check] already latest ({remote_sha[:8]})", flush=True)
            self._set_update_status("up_to_date")
        elif (
            local_head
            and remote_sha
            and getattr(self, "_tool_repo_path", None)
            and local_contains_remote_commit(
                self._tool_repo_path, remote_sha, local_head)
        ):
            _log(
                f"[startup_check] local checkout already contains remote "
                f"{remote_sha[:8]} (running={local_head[:8]}); "
                "treating as up to date",
                flush=True,
            )
            self._set_update_status("up_to_date")
        else:
            local_display = self.start_time_tool_head[:8] if self.start_time_tool_head else "pip"
            msg = f"Update available: {remote_sha[:8]} (current: {local_display})"
            _log(f"[startup_check] {msg}", flush=True)
            self._set_update_status("available", remote_sha)

    def _check_updates_on_startup(self):
        """Background check for updates on startup. Called from init if enabled."""
        if self.browse_mode:
            _log("[startup_check] browse mode, skipping")
            return
        if getattr(self, "_update_in_flight", False):
            _log("[startup_check] update check already in flight, skipping")
            return
        self._update_in_flight = True
        from PySide6.QtCore import (
            QThread,
            Signal,
        )
        from lib.git_helpers import GIT_REPO_URL

        self._set_update_status("checking")

        class _UpdateCheckWorker(QThread):
            check_finished = Signal(str)  # remote sha or empty on failure

            def run(self):
                try:
                    import subprocess
                    url = GIT_REPO_URL.removeprefix("git+")
                    res = subprocess.run(
                        ["git", "ls-remote", url, "HEAD"],
                        capture_output=True, text=True,
                        encoding='utf-8', errors='replace',
                        timeout=15)
                    if res.returncode == 0 and res.stdout.strip():
                        self.check_finished.emit(res.stdout.split()[0])
                    else:
                        self.check_finished.emit("")
                except Exception:
                    self.check_finished.emit("")

        local_display = self.start_time_tool_head[:8] if self.start_time_tool_head else "pip"
        _log(f"[startup_check] checking remote (local={local_display})...", flush=True)
        self._startup_check_worker = _UpdateCheckWorker()
        self._startup_check_worker.check_finished.connect(self._handle_startup_update_result)
        # Connect native QThread finished signal (emitted AFTER run() exits) to deleteLater
        self._startup_check_worker.finished.connect(self._startup_check_worker.deleteLater)
        _log("[thread] startup check worker.start()", flush=True)
        self._startup_check_worker.start()

    def _show_preferences(self):
        """Opens the preview Preferences window."""
        from lib.dialogs.settings_dialog import SettingsDialog
        dlg = SettingsDialog(parent=self)
        dlg.exec()

    def _configure_external_tools(self):
        """Opens the Configure Diff Tool dialog."""
        from lib.dialogs.configure_dialogs import ConfigureDiffToolDialog
        dlg = ConfigureDiffToolDialog(self.repo_path, parent=self)
        dlg.exec()

    def _configure_fonts(self):
        """Opens the Font selection dialog."""

        # crash testing code
        #import os
        #os._exit(1)

        from lib.dialogs.font_dialog import FontDialog
        from lib.app_window.helpers import default_mono_family
        current = getattr(self, 'current_font_family', None) or default_mono_family()
        dlg = FontDialog(
            current_family=current,
            current_size=self.current_font_size,
            parent=self,
        )
        if dlg.exec():
            family, size = dlg.selected_font()
            self.current_font_family = family
            self.current_font_size = size
            self.update_font()
            self._propagate_browse_font()

    def _reset_preferences(self, parent=None):
        """Clear all QSettings and restart with defaults."""
        from PySide6.QtWidgets import QMessageBox
        reply = QMessageBox.warning(
            parent or self, "Reset Preferences",
            "This will reset all preferences to defaults and restart the app.\nContinue?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return False
        from lib.settings_store import clear_all_settings
        clear_all_settings()
        from lib.app_window.helpers import _relaunch
        _relaunch()
        return True

    def _build_repo_menu(self):
        """Builds the Repo button's menu: View PR Diff / View a Commit /
        Cherry-pick 1 Commit / Browse Branch / Browse File Log / Find Merge-base
        (previously separate toolbar buttons)."""
        menu = QMenu(self)

        pr_diff_action = QAction("View PR Diff", self)
        pr_diff_action.setToolTip("View the branch diff vs its base.")
        pr_diff_action.triggered.connect(lambda *_: self.handle_view_branch_diff())

        view_commit_action = QAction("View a Commit…", self)
        view_commit_action.setToolTip("Open any commit by SHA in a read-only tabbed viewer (Plain / File-wise diff).")
        view_commit_action.triggered.connect(lambda *_: self.handle_view_commit_by_sha())

        cherry_pick_action = QAction("Cherry-pick 1 Commit", self)
        cherry_pick_action.setToolTip("Cherry-pick a single commit by SHA.")
        cherry_pick_action.triggered.connect(lambda *_: self.handle_cherry_pick())

        apply_patch_action = QAction("Apply Patch…", self)
        apply_patch_action.setToolTip("Apply a patch file to the repository, committing the changes or leaving them unstaged.")
        apply_patch_action.triggered.connect(lambda *_: self.handle_apply_patch())

        stage_files_action = QAction("Add Untracked File(s)…", self)
        stage_files_action.setToolTip(
            "Add untracked files to the repository: stage them (git add), or stage and "
            "commit them (git commit --only / git commit --amend --only)."
        )
        stage_files_action.triggered.connect(lambda *_: self.handle_stage_files())

        staged_changes_action = QAction("Handle Staged Changes…", self)
        staged_changes_action.setToolTip("Open dialog to handle staged changes.")
        staged_changes_action.triggered.connect(lambda *_: self.handle_staged_changes())
        menu.addAction(staged_changes_action)

        browse_action = QAction("Browse Branch", self)
        browse_action.setToolTip("Open a read-only viewer of another branch's full history.")
        browse_action.triggered.connect(lambda *_: self.handle_browse_branch())

        browse_file_action = QAction("Browse File Log", self)
        browse_file_action.setToolTip("Open a read-only viewer of a single file's history.")
        browse_file_action.triggered.connect(lambda *_: self.handle_browse_file_log())

        blame_file_action = QAction("Blame a File", self)
        blame_file_action.setToolTip("Open a read-only blame viewer for a single file.")
        blame_file_action.triggered.connect(lambda *_: self.handle_blame_file())

        browse_commit_log_action = QAction("Browse Log of a Commit", self)
        browse_commit_log_action.setToolTip("Open a read-only viewer of a commit's history.")
        browse_commit_log_action.triggered.connect(lambda *_: self.handle_browse_commit_log())

        browse_reflog_action = QAction("Browse Reflog", self)
        browse_reflog_action.setToolTip("Open a read-only viewer of the repository's HEAD reflog.")
        browse_reflog_action.triggered.connect(lambda *_: self.handle_browse_reflog())

        browse_tags_action = QAction("Browse Tags", self)
        browse_tags_action.setToolTip("Open a read-only viewer of all tags in the repository.")
        browse_tags_action.triggered.connect(lambda *_: self.handle_browse_tags())

        browse_stash_action = QAction("Browse Stashes", self)
        browse_stash_action.setToolTip("Open a read-only viewer of the repository's stash list.")
        browse_stash_action.triggered.connect(lambda *_: self.handle_browse_stash())

        open_file_ref_action = QAction("Open File at Commit…", self)
        open_file_ref_action.setToolTip("Browse and open a file at any commit, branch, or tag with the system default app.")
        open_file_ref_action.triggered.connect(lambda *_: self.handle_open_file_at_ref())

        merge_base_action = QAction("Find Merge-base…", self)
        merge_base_action.setToolTip("Find the merge-base of the current branch and another branch.")
        merge_base_action.triggered.connect(lambda *_: self.handle_find_merge_base())

        rename_move_action = QAction("Rename/Move a File/Folder…", self)
        rename_move_action.setToolTip(
            "Rename or move a file/folder in the working tree, then stage it, "
            "commit it, or amend it into HEAD."
        )
        rename_move_action.triggered.connect(lambda *_: self.handle_rename_move())

        remove_file_action = QAction("Remove a File from Repo…", self)
        remove_file_action.setToolTip(
            "Remove a tracked file/folder from the repository (git rm): it is "
            "deleted from the working tree, then staged, committed, or amended "
            "into HEAD."
        )
        remove_file_action.triggered.connect(lambda *_: self.handle_remove_file())

        submodules_action = QAction("Submodules…", self)
        submodules_action.setToolTip(
            "View and manage submodules: stage / commit / discard pointer changes "
            "(excluded from all unstaged-change flows)."
        )
        submodules_action.triggered.connect(lambda *_: self.handle_submodules())

        checkout_action = QAction("Checkout Branch", self)
        checkout_action.setToolTip("Switch to another branch (requires a clean working tree).")
        checkout_action.triggered.connect(lambda *_: self.handle_checkout_branch())

        branches_action = QAction("Branches…", self)
        branches_action.setToolTip(
            "View local branches and rename or delete them.")
        branches_action.triggered.connect(lambda *_: self.handle_branches())

        menu.addAction(pr_diff_action)
        menu.addAction(view_commit_action)
        menu.addAction(cherry_pick_action)
        menu.addAction(apply_patch_action)
        menu.addAction(stage_files_action)
        menu.addAction(staged_changes_action)
        menu.addAction(browse_action)
        menu.addAction(browse_file_action)
        menu.addAction(blame_file_action)
        menu.addAction(browse_commit_log_action)
        menu.addAction(browse_reflog_action)
        menu.addAction(browse_tags_action)
        menu.addAction(browse_stash_action)
        menu.addAction(open_file_ref_action)
        menu.addAction(merge_base_action)
        menu.addSeparator()
        menu.addAction(rename_move_action)
        menu.addAction(remove_file_action)
        menu.addSeparator()
        menu.addAction(submodules_action)
        menu.addSeparator()
        menu.addAction(checkout_action)
        menu.addAction(branches_action)
        return menu

    def _on_always_on_top_toggled(self, checked):
        if checked:
            self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        else:
            self.setWindowFlags(self.windowFlags() & ~Qt.WindowStaysOnTopHint)
        self.show()

    def force_window_resize(self):
        """Forces the window to shrink to its minimum size hint if not maximized."""
        if self.isMaximized():
            # If maximized, resizing doesn't make sense and can cause glitches.
            # Just force the layout to re-evaluate and update visually.
            if self.centralWidget() and self.centralWidget().layout():
                self.centralWidget().layout().activate()
            self.update()
            return

        # A common trick to force a window to shrink in Qt is to
        # resize it to a very small height and then call adjustSize()
        self.resize(self.width(), 1)
        self.adjustSize()

    def show_browse_context_menu(self, position):
        """Read-only context menu for branch/file-log browsers: copy-only actions."""
        item = self.list_widget.itemAt(position)
        if not item:
            return

        sha = item.text().split()[0]
        menu = QMenu()
        menu.setFont(mono_font(max(8, self.current_font_size - 2)))

        mark_action = QAction("Mark / Unmark", self)
        mark_action.triggered.connect(lambda: self.toggle_mark_commit(item))
        menu.addAction(mark_action)
        menu.addSeparator()

        view_commit_action = QAction("View Commit", self)
        view_commit_action.triggered.connect(lambda: self.view_commit(item))
        menu.addAction(view_commit_action)

        is_merge = item.data(Qt.UserRole + 5)
        if is_merge:
            merge_view_action = QAction(f"View commits in merge ({sha})", self)
            merge_view_action.triggered.connect(lambda: self.view_merge_commits(item))
            menu.addAction(merge_view_action)

        if self.browse_file and not getattr(self, 'browse_is_dir', False):
            menu.addSeparator()
            sha = item.text().split()[0]
            add_open_with_system_default_action(menu, self.browse_file, self, sha=sha, is_head=False)

        menu.addSeparator()

        copy_sha_action = QAction("Copy SHA to clipboard", self)
        copy_msg_action = QAction("Copy commit msg to clipboard", self)
        copy_sha_msg_action = QAction("Copy SHA and commit msg to clipboard", self)
        copy_sha_action.triggered.connect(lambda: self.handle_copy_sha(item))
        copy_msg_action.triggered.connect(lambda: self.handle_copy_message(item))
        copy_sha_msg_action.triggered.connect(lambda: self.handle_copy_sha_and_message(item))

        menu.addAction(copy_sha_action)
        menu.addAction(copy_msg_action)
        menu.addAction(copy_sha_msg_action)
        menu.addSeparator()
        show_till_action = QAction("Show only till here", self)
        show_till_action.triggered.connect(lambda: self.handle_show_only_till(item))
        menu.addAction(show_till_action)
        menu.exec(self.list_widget.mapToGlobal(position))

    def handle_show_only_till(self, item):
        """Pretend the app started with only the commits up to and including the clicked one."""
        row = self.list_widget.row(item)
        count = row + 1
        if self.browse_mode or self.browse_file:
            self.browse_limit = count
        else:
            next_row = row + 1
            if next_row < self.list_widget.count():
                next_item = self.list_widget.item(next_row)
                next_sha = next_item.text().split()[0]
                self.commit_sha = next_sha
        self._load_more_offset = 0
        self.load_history()

    def show_reflog_context_menu(self, position):
        """Read-only context menu for the reflog browser: copy SHA / show log."""
        item = self.list_widget.itemAt(position)
        if not item:
            return

        menu = QMenu()
        menu.setFont(mono_font(max(8, self.current_font_size - 2)))

        copy_sha_action = QAction("Copy SHA to clipboard", self)
        show_log_action = QAction("Show log", self)
        copy_sha_action.triggered.connect(lambda: self.handle_copy_sha(item))
        show_log_action.triggered.connect(lambda: self.handle_reflog_show_log_item(item))

        menu.addAction(show_log_action)
        menu.addAction(copy_sha_action)
        menu.exec(self.list_widget.mapToGlobal(position))

    def show_stash_context_menu(self, position):
        """Read-only context menu for the stash browser: copy SHA plus
        apply / drop operations. Stash subjects (e.g. 'WIP on master') are not
        commit messages, so the message-copy actions are intentionally omitted."""
        item = self.list_widget.itemAt(position)
        if not item:
            return

        menu = QMenu()
        menu.setFont(mono_font(max(8, self.current_font_size - 2)))

        copy_sha_action = QAction("Copy SHA to clipboard", self)
        copy_sha_action.triggered.connect(lambda: self.handle_copy_sha(item))
        apply_keep_action = QAction("Apply + keep stash", self)
        apply_keep_action.triggered.connect(lambda: self.handle_stash_apply(item, drop_after=False))
        apply_drop_action = QAction("Apply + drop stash", self)
        apply_drop_action.triggered.connect(lambda: self.handle_stash_apply(item, drop_after=True))
        drop_action = QAction("Drop stash", self)
        drop_action.triggered.connect(lambda: self.handle_stash_drop(item))

        menu.addAction(copy_sha_action)
        menu.addSeparator()
        menu.addAction(apply_keep_action)
        menu.addAction(apply_drop_action)
        menu.addAction(drop_action)
        menu.exec(self.list_widget.mapToGlobal(position))

    def show_context_menu(self, position):
        # Allow context menu in multi-select mode, but we will restrict it later
        pass

        item = self.list_widget.itemAt(position)
        if not item:
            return

        sha = item.text().split()[0]
        menu = QMenu()
        menu_font = mono_font(max(8, self.current_font_size - 2))
        menu.setFont(menu_font)

        mark_action = QAction(f"Mark / Unmark commit {sha}", self)
        is_merge = item.data(Qt.UserRole + 5)
        merge_view_action = QAction(f"View commits in merge ({sha})", self) if is_merge else None
        view_action = QAction(f"Show / View commit {sha}", self)
        create_patch_action = QAction("Create Patch", self)
        create_patch_action.setToolTip("Save this commit as a patch file (re-appliable via Repo → Apply Patch…).")
        tag_action = QAction("Tag", self)
        tag_action.setToolTip("Create a git tag (lightweight or annotated) on this commit.")
        create_branch_action = QAction("Create Branch Here…", self)
        create_branch_action.setToolTip(
            "Create a local branch at this commit without switching to it.")
        reset_action = QAction(f"Reset Hard to {sha}", self)
        reset_here_action = QAction("Reset HEAD to Here (Keep Changes as Unstaged)", self)
        set_best_action = QAction("set as BEST_COMMITID", self)
        drop_action = QAction("Drop", self)
        rephrase_action = QAction("Rephrase", self)
        revert_action = QAction("Revert", self)

        # Clipboard items
        copy_sha_action = QAction("Copy SHA to clipboard", self)
        copy_msg_action = QAction("Copy commit msg to clipboard", self)
        if item and item.data(Qt.UserRole + 9) == "load_more":
            return

        copy_sha_msg_action = QAction("Copy SHA and commit msg to clipboard", self)

        # Squash items
        index = self.list_widget.row(item)
        count = self.get_commit_count()

        def format_squash_label(neighbor_item):
            parts = neighbor_item.text().split(maxsplit=1)
            n_sha = parts[0]
            return f"{n_sha}"

        squash_above_action = None
        if index > 0:
            above_item = self.list_widget.item(index - 1)
            label = f"squash with above commit ({format_squash_label(above_item)})"
            squash_above_action = QAction(label, self)
            squash_above_action.triggered.connect(lambda: self.handle_squash_above(item))
        else:
            squash_above_action = QAction("squash with above commit (N/A)", self)
            squash_above_action.setEnabled(False)

        squash_below_action = None
        if index < count - 1:
            below_item = self.list_widget.item(index + 1)
            label = f"squash with below commit ({format_squash_label(below_item)})"
            squash_below_action = QAction(label, self)
            squash_below_action.triggered.connect(lambda: self.handle_squash_below(item))
        else:
            squash_below_action = QAction("squash with below commit (N/A)", self)
            squash_below_action.setEnabled(False)

        mark_action.triggered.connect(lambda: self.toggle_mark_commit(item))
        view_action.triggered.connect(lambda: self.view_commit(item))
        create_patch_action.triggered.connect(lambda: self.handle_create_patch(item))
        tag_action.triggered.connect(lambda: self.handle_tag_commit(item))
        create_branch_action.triggered.connect(
            lambda: self.handle_create_branch_at_commit(item))
        reset_action.triggered.connect(lambda: self.handle_reset(item))
        reset_here_action.triggered.connect(lambda: self.handle_reset_to_here(item))
        set_best_action.triggered.connect(lambda: self.handle_set_best_commit(item))
        drop_action.triggered.connect(lambda: self.handle_drop(item))
        rephrase_action.triggered.connect(lambda: self.handle_rephrase(item))
        revert_action.triggered.connect(lambda: self.handle_revert_commit(item))
        copy_sha_action.triggered.connect(lambda: self.handle_copy_sha(item))
        copy_msg_action.triggered.connect(lambda: self.handle_copy_message(item))
        copy_sha_msg_action.triggered.connect(lambda: self.handle_copy_sha_and_message(item))

        # Disable most actions if in multi-select mode
        if self.multi_select_mode:
            mark_action.setEnabled(False)
            view_action.setEnabled(False)
            if merge_view_action:
                merge_view_action.setEnabled(False)
            create_patch_action.setEnabled(False)
            tag_action.setEnabled(False)
            create_branch_action.setEnabled(False)
            reset_action.setEnabled(False)
            reset_here_action.setEnabled(False)
            set_best_action.setEnabled(False)
            drop_action.setEnabled(False)
            rephrase_action.setEnabled(False)
            revert_action.setEnabled(False)
            copy_sha_action.setEnabled(False)
            copy_msg_action.setEnabled(False)
            copy_sha_msg_action.setEnabled(False)
            if squash_above_action: squash_above_action.setEnabled(False)
            if squash_below_action: squash_below_action.setEnabled(False)
        # Construct the menu

        menu.addAction(mark_action)
        menu.addSeparator()
        if merge_view_action:
            merge_view_action.triggered.connect(lambda: self.view_merge_commits(item))
            menu.addAction(merge_view_action)
        menu.addAction(view_action)
        menu.addAction(create_patch_action)
        menu.addAction(tag_action)
        menu.addSeparator()
        menu.addAction(reset_action)
        menu.addAction(reset_here_action)
        menu.addAction(set_best_action)
        menu.addSeparator()
        menu.addAction(rephrase_action)
        menu.addAction(drop_action)
        menu.addAction(revert_action)
        menu.addSeparator()

        # Squash commits submenu
        squash_menu = menu.addMenu("Squash commits")
        squash_menu.setFont(menu_font)

        # Move individual squash actions here
        if squash_above_action:
            squash_menu.addAction(squash_above_action)
        if squash_below_action:
            squash_menu.addAction(squash_below_action)

        squash_menu.addSeparator()

        select_multi_action = QAction("Select commits to squash", self)
        select_multi_action.setEnabled(not self.multi_select_mode)
        select_multi_action.triggered.connect(self.enter_multi_select_mode)

        squash_selected_action = QAction("Squash selected commits", self)
        checked_count = 0
        if self.multi_select_mode:
            checked_count = sum(1 for i in range(self.list_widget.count())
                                if self.list_widget.item(i) and self.list_widget.item(i).data(Qt.UserRole + 9) != "load_more" and self.list_widget.item(i).checkState() == Qt.Checked)
        squash_selected_action.setEnabled(self.multi_select_mode and checked_count >= 2)
        squash_selected_action.triggered.connect(self.handle_squash_selected)

        cancel_multi_action = QAction("Cancel multi selection", self)
        cancel_multi_action.setEnabled(self.multi_select_mode)
        cancel_multi_action.triggered.connect(self.handle_cancel_multi_select)

        squash_menu.addAction(select_multi_action)
        squash_menu.addAction(squash_selected_action)
        squash_menu.addAction(cancel_multi_action)

        # Move Commit submenu
        move_menu = menu.addMenu("Move Commit")
        move_menu.setFont(menu_font)

        move_up_action = QAction("Move Up (Swap with Next/Above commit)", self)
        move_up_action.setEnabled(index > 0 and not self.multi_select_mode)
        move_up_action.triggered.connect(lambda: self.handle_move_up(item))

        move_down_action = QAction("Move Down (Swap with Previous/Below commit)", self)
        move_down_action.setEnabled(index < count - 1 and not self.multi_select_mode)
        move_down_action.triggered.connect(lambda: self.handle_move_down(item))

        drag_info_action = QAction("Drag to Reorder", self)
        drag_info_action.setEnabled(not self.multi_select_mode)
        drag_info_action.triggered.connect(lambda: self.handle_move_info(item))

        move_menu.addAction(move_up_action)
        move_menu.addAction(move_down_action)
        move_menu.addSeparator()
        move_menu.addAction(drag_info_action)

        # Split Commit submenu
        split_menu = menu.addMenu("Split Commit")
        split_menu.setFont(menu_font)

        try:
            files_changed = get_commit_files(self.repo_path, sha)
            has_multiple_files = len(files_changed) > 1
        except Exception as e:
            has_multiple_files = False
            _log(f"[ctx] get_commit_files FAILED: {e}")

        split_drop_file_action = QAction("drop selected file(s) changes from this commit", self)
        split_drop_file_action.triggered.connect(lambda: self.handle_split_drop_file(item))
        split_drop_file_action.setEnabled(has_multiple_files)
        split_menu.addAction(split_drop_file_action)

        split_move_out_action = QAction("move file(s) changes out of this commit", self)
        split_move_out_action.triggered.connect(lambda: self.handle_split_commit(item))
        split_menu.addAction(split_move_out_action)

        split_all_action = QAction("split all changes to separate commits", self)
        split_all_action.triggered.connect(lambda: self.handle_split_all_commits(item))
        split_menu.addAction(split_all_action)

        split_per_file_action = QAction("split each file changes to separate commit", self)
        split_per_file_action.triggered.connect(lambda: self.handle_split_per_file(item))
        split_menu.addAction(split_per_file_action)

        split_menu.addSeparator()
        split_refine_action = QAction("Refine/Edit changes in selected file", self)
        split_refine_action.triggered.connect(lambda: self.handle_refine_changes(item))
        split_menu.addAction(split_refine_action)

        if self.multi_select_mode:
            split_menu.setEnabled(False)

        # Consolidated Diff submenu
        consolidated_menu = menu.addMenu("Consolidated Diff")
        consolidated_menu.setFont(menu_font)

        if self.consolidated_diff_start_sha:
            start_short = self.consolidated_diff_start_sha[:8]
            set_start_action = QAction("Set Start Commit", self)
            diff_here_action = QAction(f"Diff from {start_short} to Here", self)
        else:
            set_start_action = QAction("Set Start Commit", self)
            diff_here_action = QAction("Show Diff to Here", self)
            diff_here_action.setEnabled(False)

        head_to_here_action = QAction("From Here Till HEAD", self)

        set_start_action.triggered.connect(lambda: self._set_consolidated_diff_start(sha))
        diff_here_action.triggered.connect(
            lambda: self.show_consolidated_diff(self.consolidated_diff_start_sha, sha, title="Consolidated Diff"))
        head_to_here_action.triggered.connect(
            lambda: self.show_consolidated_diff(sha, self.get_head_sha(), title="Consolidated Diff"))

        if self.multi_select_mode:
            set_start_action.setEnabled(False)
            diff_here_action.setEnabled(False)
            head_to_here_action.setEnabled(False)

        consolidated_menu.addAction(set_start_action)
        consolidated_menu.addAction(diff_here_action)
        consolidated_menu.addAction(head_to_here_action)
        consolidated_menu.addSeparator()

        if self.consolidated_diff_start_sha:
            start_short = self.consolidated_diff_start_sha[:8]
            difftool_start_action = QAction(f"Git Difftool from {start_short} to Here", self)
            difftool_start_action.triggered.connect(
                lambda: self._run_difftool(self.consolidated_diff_start_sha, sha))
        else:
            difftool_start_action = QAction("Git Difftool from Start to Here", self)
            difftool_start_action.setEnabled(False)

        difftool_head_action = QAction("Git Difftool from Here to HEAD", self)
        difftool_head_action.triggered.connect(
            lambda: self._run_difftool(sha, self.get_head_sha()))

        if self.multi_select_mode:
            difftool_start_action.setEnabled(False)
            difftool_head_action.setEnabled(False)

        consolidated_menu.addAction(difftool_start_action)
        consolidated_menu.addAction(difftool_head_action)

        menu.addSeparator()
        show_till_action = QAction("Show only till here", self)
        show_till_action.triggered.connect(lambda: self.handle_show_only_till(item))
        menu.addAction(show_till_action)
        menu.addSeparator()
        menu.addAction(copy_sha_action)
        menu.addAction(copy_msg_action)
        menu.addAction(copy_sha_msg_action)
        menu.addSeparator()
        menu.addAction(create_branch_action)
        menu.exec(self.list_widget.mapToGlobal(position))

    def handle_move_info(self, item):
        QMessageBox.information(
            self,
            "Move Commit",
            "Any commit can be dragged and dropped to a new position to reorder.\n\n"
            "Simply click and hold a commit, then drag it to where you want it."
        )

    def handle_move_selected_info(self):
        QMessageBox.information(
            self,
            "Move Selected Commits",
            "Checked commits that are adjacent (contiguous) can be dragged and dropped "
            "to a new position to reorder them together.\n\n"
            "Click and hold any one of the checked commits, then drag the whole block "
            "to where you want it. A confirmation dialog shows the range being moved."
        )

    def handle_move_up(self, item):
        """Swaps the selected commit with the one above it (Towards HEAD)."""
        sha = item.text().split()[0]
        current_shas = self.get_commit_shas()
        if sha not in current_shas:
            return
        idx = current_shas.index(sha)
        if idx <= 0:
            return

        reply = QMessageBox.question(
            self,
            "Confirm Move Up",
            f"Are you sure you want to move commit <b>{sha}</b> up?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return

        if not self._check_not_viewer_mode():
            return
        if not self._check_head_unchanged():
            return
        if not self._check_no_unstaged_changes():
            return
        if not self._check_staged_changes():
            return

        old_head = self.get_head_sha()
        # Swap with older (idx-1)
        current_shas[idx], current_shas[idx-1] = current_shas[idx-1], current_shas[idx]

        if self.run_interactive_rebase(current_shas, progress_title="Moving Commit", progress_text=f"Moving commit {sha} up..."):
            self.load_history()
            # Select the moved commit at its new index (idx - 1)
            target_idx = max(0, idx - 1)
            self.list_widget.setCurrentRow(target_idx)

            new_head = self.get_head_sha()
            self.log_action(sha, "moved up", old_head, new_head)
            QMessageBox.information(self, "Success", "Commit moved successfully.")

    def handle_move_down(self, item):
        """Swaps the selected commit with the one below it (Away from HEAD)."""
        sha = item.text().split()[0]
        current_shas = self.get_commit_shas()
        if sha not in current_shas:
            return
        idx = current_shas.index(sha)
        if idx >= len(current_shas) - 1:
            return

        reply = QMessageBox.question(
            self,
            "Confirm Move Down",
            f"Are you sure you want to move commit <b>{sha}</b> down?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return

        if not self._check_not_viewer_mode():
            return
        if not self._check_head_unchanged():
            return
        if not self._check_no_unstaged_changes():
            return
        if not self._check_staged_changes():
            return

        old_head = self.get_head_sha()
        # Swap with newer (idx+1)
        current_shas[idx], current_shas[idx+1] = current_shas[idx+1], current_shas[idx]

        if self.run_interactive_rebase(current_shas, progress_title="Moving Commit", progress_text=f"Moving commit {sha} down..."):
            self.load_history()
            # Select the moved commit at its new index (idx + 1)
            target_idx = min(self.get_commit_count() - 1, idx + 1)
            self.list_widget.setCurrentRow(target_idx)

            new_head = self.get_head_sha()
            self.log_action(sha, "moved down", old_head, new_head)
            QMessageBox.information(self, "Success", "Commit moved successfully.")

    def _run_difftool(self, sha1, sha2):
        """Show confirmation and run 'git difftool' between two SHAs."""
        box = QMessageBox(self)
        box.setWindowTitle("Git Difftool")
        box.setTextFormat(Qt.RichText)
        box.setText(
            f"About to run:<br><br>"
            f"<b>git difftool {sha1[:8]} {sha2[:8]}</b><br><br>"
            f"This will open your configured difftool to compare the two commits."
        )
        box.setStandardButtons(QMessageBox.Ok | QMessageBox.Cancel)
        box.setDefaultButton(QMessageBox.Cancel)
        if box.exec() != QMessageBox.Ok:
            return

        import subprocess
        import platform
        _log(f"[difftool] Running: git difftool {sha1[:8]} {sha2[:8]}")
        try:
            kwargs = {"cwd": self.repo_path}
            if platform.system() == "Windows":
                kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            subprocess.Popen(
                ["git", "difftool", sha1, sha2],
                **kwargs
            )
        except Exception as e:
            QMessageBox.critical(self, "Git Difftool Failed", f"Could not run git difftool: {e}")

    def handle_difftool_selected(self):
        """Run 'git difftool' between exactly two selected commits."""
        selected_indices = [i for i in range(self.list_widget.count())
                           if self.list_widget.item(i).checkState() == Qt.Checked]
        if len(selected_indices) != 2:
            QMessageBox.warning(
                self, "Git Difftool",
                "Exactly 2 commits must be selected to run git difftool.\n\n"
                f"{len(selected_indices)} commit(s) selected.")
            return

        shas = [self.list_widget.item(i).text().split()[0] for i in selected_indices]
        self._run_difftool(shas[0], shas[1])

    def handle_copy_selected_shas(self):
        """Copy the SHAs of all selected commits to the clipboard in order."""
        selected_indices = [i for i in range(self.list_widget.count())
                           if self.list_widget.item(i).checkState() == Qt.Checked]
        if not selected_indices:
            QMessageBox.warning(self, "No commits selected", "No commits are selected.")
            return
        shas = [self.list_widget.item(i).text().split()[0] for i in selected_indices]
        QApplication.clipboard().setText("\n".join(shas))
        QMessageBox.information(self, "Copied", f"Copied {len(shas)} SHA(s) to clipboard.")
