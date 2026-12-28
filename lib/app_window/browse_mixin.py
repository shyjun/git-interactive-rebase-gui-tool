import os
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QInputDialog,
    QMessageBox,
)
from lib.git_helpers import (
    branch_exists,
    checkout_branch,
    commit_exists,
    get_commit_subject,
    get_current_branch,
    get_full_head_sha,
    get_head_sha,
    get_merge_base,
    get_recent_history_start,
    get_stash_history,
    get_tags_history,
    normalize_branch_ref,
    rebase_in_progress,
    stash_apply,
    stash_drop,
)
from lib.dialogs import (
    BlameFileDialog,
    BrowseBranchDialog,
    BrowseCommitLogDialog,
    BrowseFileLogDialog,
    CheckoutBranchDialog,
    MergeBaseDialog,
    MergeBaseResultDialog,
    OpenFileAtRefDialog,
    StashNoticeDialog,
)

from lib.app_window.helpers import _log

# Lazy import to avoid circular dependency - GitInteractiveRebaseApp
# is defined in the module that uses this mixin.
_GitInteractiveRebaseApp = None


def _get_app_class():
    global _GitInteractiveRebaseApp
    if _GitInteractiveRebaseApp is None:
        from lib.app_window import GitInteractiveRebaseApp
        _GitInteractiveRebaseApp = GitInteractiveRebaseApp
    return _GitInteractiveRebaseApp


class BrowseMixin:
    def handle_browse_branch(self, branch_name=None, commit_limit=None):
        """Opens a read-only viewer window showing a branch's recent history.

        With no *branch_name*, prompts via BrowseBranchDialog. The Branches
        window passes its selected local branch directly.
        """
        if branch_name is None:
            dialog = BrowseBranchDialog(self.repo_path, parent=self)
            if dialog.exec() != QDialog.Accepted:
                return False
            branch_name = dialog.branch_name
            commit_limit = dialog.commit_limit
        else:
            branch_name = str(branch_name).strip()
        if commit_limit is None:
            commit_limit = 50
        if not branch_name:
            QMessageBox.warning(self, "No branch name",
                                "Please enter a branch name to browse.")
            return False
        if not branch_exists(self.repo_path, branch_name):
            QMessageBox.critical(self, "Branch does not exist",
                                 f"The branch '{branch_name}' does not exist.")
            return False

        # Normalise so remote-only branches (e.g. 'feature' living only at
        # 'origin/feature') are loaded explicitly instead of by DWIM guess.
        browse_ref = normalize_branch_ref(self.repo_path, branch_name)
        _log(f"[browse] Opening branch: '{branch_name}' → ref='{browse_ref}', limit={commit_limit}")

        AppClass = _get_app_class()
        viewer = AppClass(
            self.repo_path, self.commit_sha, self.app_start_time,
            viewer_mode=True, browse_branch=browse_ref, parent=self,
            browse_limit=commit_limit,
        )
        # The browse viewer inherits the main window's current zoom and theme.
        viewer.current_font_size = self.current_font_size
        viewer.current_font_family = self.current_font_family
        if viewer.is_dark_theme != self.is_dark_theme:
            viewer.is_dark_theme = self.is_dark_theme
            viewer.apply_theme("dark" if self.is_dark_theme else "light")
        # Set font AFTER theme to avoid stylesheet resetting widget fonts
        viewer.update_font()
        self.browse_windows.append(viewer)
        viewer.setWindowFlags(viewer.windowFlags() | Qt.Window)
        viewer.show()
        _log(f"[browse] Branch viewer shown ({len(self.browse_windows)} browse windows open)")
        return True

    def handle_checkout_branch(self, branch_name=None):
        """Checks out another branch after verifying the repo is clean and refreshed.

        With no *branch_name*, prompts via CheckoutBranchDialog. The Branches
        window passes its selected branch directly. Returns True on success.
        """
        if not self._check_not_viewer_mode():
            return False
        if not self._check_no_unstaged_changes():
            return False
        if not self._check_staged_changes():
            return False
        if not self._check_head_unchanged():
            return False
        if rebase_in_progress(self.repo_path):
            QMessageBox.warning(
                self, "Rebase in Progress",
                "Cannot switch branches while a rebase is in progress.")
            return False

        if branch_name is None:
            dialog = CheckoutBranchDialog(self.repo_path, parent=self)
            if dialog.exec() != QDialog.Accepted:
                return False
            branch_name = dialog.branch_name
        else:
            branch_name = str(branch_name).strip()
        if not branch_name:
            QMessageBox.warning(self, "No Branch Selected", "Please select or enter a branch name to checkout.")
            return False

        current_branch = get_current_branch(self.repo_path)
        if branch_name == current_branch:
            QMessageBox.information(self, "Already on Branch", f"Already on branch '{branch_name}'.")
            return False

        if not branch_exists(self.repo_path, branch_name):
            QMessageBox.critical(self, "Branch Does Not Exist", f"The branch '{branch_name}' does not exist.")
            return False

        if not self._check_no_unstaged_changes() or not self._check_staged_changes():
            return False

        ok, err = checkout_branch(self.repo_path, branch_name)
        if not ok:
            QMessageBox.critical(self, "Checkout Failed", f"Could not checkout '{branch_name}':\n{err}")
            return False

        new_branch = get_current_branch(self.repo_path) or branch_name
        # A branch switch invalidates operation history and reset targets that
        # belong to the previous branch. Clear them and re-base the failsafe on
        # the new branch so Undo/Redo/BEST_COMMITID can never reset this branch
        # to a commit from the old one.
        new_head_full = get_full_head_sha(self.repo_path)
        self.last_head = None
        self.redo_head = None
        self.undo_btn.setEnabled(False)
        self.redo_btn.setEnabled(False)
        self.best_commit_sha = None
        self.best_commit_btn.setEnabled(False)
        self.best_commit_btn.setText("Reset Hard to BEST_COMMITID (Not Set)")
        self.consolidated_diff_start_sha = None
        self._load_more_offset = 0
        if getattr(self, "multi_select_mode", False):
            self.exit_multi_select_mode()
        if new_head_full:
            self.start_time_full_head = new_head_full
            self.start_time_head = get_head_sha(self.repo_path)
            self.cached_current_head_full_sha = new_head_full
        self.base_branch = None
        self._showing_fallback = True
        fallback_start = get_recent_history_start(self.repo_path, count=200)
        if fallback_start:
            self.commit_sha = fallback_start
        self.load_history()
        self._detect_base_async()
        self.update_rebase_buttons()
        _log(f"[checkout] Switched to branch '{new_branch}'")
        QMessageBox.information(self, "Checkout Successful", f"Switched to branch '{new_branch}'.")
        return True

    def view_merge_commits(self, item):
        """Open a browse-style window showing commits from the merged branch."""
        parents = item.data(Qt.UserRole + 10) if item else None
        if not parents or " " not in parents:
            return
        sha = item.text().split()[0]
        parent_shas = parents.split()
        second_parent = parent_shas[1]

        # Find the merge-base between the two parents
        from lib.git_helpers import commit_exists
        try:
            import subprocess
            result = subprocess.run(
                ["git", "merge-base", parent_shas[0], second_parent],
                cwd=self.repo_path, capture_output=True, text=True,
                encoding='utf-8', errors='replace',
            )
            merge_base = result.stdout.strip() if result.returncode == 0 else None
        except Exception:
            merge_base = None

        if not merge_base:
            QMessageBox.critical(self, "Error",
                                 "Could not find the merge-base between the two parents.")
            return

        AppClass = _get_app_class()

        if merge_base == second_parent:
            # Second parent is an ancestor of first — no unique commits to show
            QMessageBox.information(self, "No merged commits",
                                    "The second parent is an ancestor of the first parent.\nNo unique commits to display.")
            return

        # Use git log <merge_base>..<second_parent> to get only the merged commits
        from lib.git_helpers.history import get_git_history_fast
        history, tag_map = get_git_history_fast(self.repo_path, merge_base, second_parent)
        if not history:
            QMessageBox.information(self, "No merged commits",
                                    "No commits found between the merge-base and the second parent.")
            return

        # Create a minimal viewer showing just the merged range
        viewer = AppClass(
            self.repo_path, self.commit_sha, self.app_start_time,
            viewer_mode=True, browse_branch=second_parent, parent=self,
            preloaded_history=(history, tag_map),
        )
        viewer.setWindowTitle(f"Merged commits into {sha[:8]} — {second_parent[:8]}")
        viewer._merge_range_base = merge_base
        viewer._merge_range_head = second_parent
        viewer.current_font_size = self.current_font_size
        viewer.current_font_family = self.current_font_family
        if viewer.is_dark_theme != self.is_dark_theme:
            viewer.is_dark_theme = self.is_dark_theme
            viewer.apply_theme("dark" if self.is_dark_theme else "light")
        viewer.update_font()

        self.browse_windows.append(viewer)
        viewer.setWindowFlags(viewer.windowFlags() | Qt.Window)
        viewer.show()

    def handle_browse_commit_log(self):
        """Opens a read-only viewer window showing a commit's recent history.
        Prompts for a commit SHA (or ref) and the number of commits to load,
        validating that the commit exists."""
        dialog = BrowseCommitLogDialog(self.repo_path, parent=self)
        if dialog.exec() != QDialog.Accepted:
            return
        commit_id = dialog.commit_id
        commit_limit = dialog.commit_limit
        if not commit_id:
            QMessageBox.warning(self, "No commit",
                                "Please enter a commit SHA or ref to browse.")
            return
        if not commit_exists(self.repo_path, commit_id):
            QMessageBox.critical(self, "Commit does not exist",
                                 f"'{commit_id}' does not resolve to a commit.")

        _log(f"[browse] Opening commit log: '{commit_id}', limit={commit_limit}")
        AppClass = _get_app_class()
        viewer = AppClass(
            self.repo_path, self.commit_sha, self.app_start_time,
            viewer_mode=True, browse_branch=commit_id, parent=self,
            browse_limit=commit_limit,
        )
        # The browse viewer inherits the main window's current zoom and theme.
        viewer.current_font_size = self.current_font_size
        viewer.current_font_family = self.current_font_family
        if viewer.is_dark_theme != self.is_dark_theme:
            viewer.is_dark_theme = self.is_dark_theme
            viewer.apply_theme("dark" if self.is_dark_theme else "light")
        # Set font AFTER theme to avoid stylesheet resetting widget fonts
        viewer.update_font()
        self.browse_windows.append(viewer)
        viewer.setWindowFlags(viewer.windowFlags() | Qt.Window)
        viewer.show()
        _log(f"[browse] Commit log viewer shown ({len(self.browse_windows)} browse windows open)")

    def handle_browse_reflog(self):
        """Opens a read-only viewer window showing the repository's HEAD reflog
        (most recent entries first), with the diff pane hidden and a minimal
        copy-SHA / show-log toolbar."""
        _log("[browse] Opening reflog viewer, limit=50")
        AppClass = _get_app_class()
        viewer = AppClass(
            self.repo_path, self.commit_sha, self.app_start_time,
            viewer_mode=True, browse_reflog=True, parent=self,
            browse_limit=50,
        )
        # The browse viewer inherits the main window's current zoom and theme.
        viewer.current_font_size = self.current_font_size
        viewer.current_font_family = self.current_font_family
        if viewer.is_dark_theme != self.is_dark_theme:
            viewer.is_dark_theme = self.is_dark_theme
            viewer.apply_theme("dark" if self.is_dark_theme else "light")
        # Set font AFTER theme to avoid stylesheet resetting widget fonts
        viewer.update_font()
        self.browse_windows.append(viewer)
        viewer.setWindowFlags(viewer.windowFlags() | Qt.Window)
        viewer.show()
        _log(f"[browse] Reflog viewer shown ({len(self.browse_windows)} browse windows open)")

    def handle_browse_stash(self):
        """Opens a read-only viewer window showing the repository's stash list
        (most recent first), with the diff pane always visible."""
        _log("[browse] Opening stash browser, limit=50")
        AppClass = _get_app_class()
        viewer = AppClass(
            self.repo_path, self.commit_sha, self.app_start_time,
            viewer_mode=True, browse_stash=True, parent=self,
            browse_limit=50,
        )
        # The browse viewer inherits the main window's current zoom and theme.
        viewer.current_font_size = self.current_font_size
        viewer.current_font_family = self.current_font_family
        if viewer.is_dark_theme != self.is_dark_theme:
            viewer.is_dark_theme = self.is_dark_theme
            viewer.apply_theme("dark" if self.is_dark_theme else "light")
        # Set font AFTER theme to avoid stylesheet resetting widget fonts
        viewer.update_font()
        self.browse_windows.append(viewer)
        viewer.setWindowFlags(viewer.windowFlags() | Qt.Window)
        viewer.show()
        _log(f"[browse] Stash browser shown ({len(self.browse_windows)} browse windows open)")

    def handle_browse_commit_log(self):
        """Opens a read-only viewer window showing a commit's recent history.
        Prompts for a commit SHA (or ref) and the number of commits to load,
        validating that the commit exists."""
        dialog = BrowseCommitLogDialog(self.repo_path, parent=self)
        if dialog.exec() != QDialog.Accepted:
            return
        commit_id = dialog.commit_id
        commit_limit = dialog.commit_limit
        if not commit_id:
            QMessageBox.warning(self, "No commit",
                                "Please enter a commit SHA or ref to browse.")
            return
        if not commit_exists(self.repo_path, commit_id):
            QMessageBox.critical(self, "Commit does not exist",
                                 f"'{commit_id}' does not resolve to a commit.")
            return

        AppClass = _get_app_class()
        viewer = AppClass(
            self.repo_path, self.commit_sha, self.app_start_time,
            viewer_mode=True, browse_branch=commit_id, parent=self,
            browse_limit=commit_limit,
        )
        # The browse viewer inherits the main window's current zoom and theme.
        viewer.current_font_size = self.current_font_size
        viewer.current_font_family = self.current_font_family
        if viewer.is_dark_theme != self.is_dark_theme:
            viewer.is_dark_theme = self.is_dark_theme
            viewer.apply_theme("dark" if self.is_dark_theme else "light")
        # Set font AFTER theme to avoid stylesheet resetting widget fonts
        viewer.update_font()
        self.browse_windows.append(viewer)
        viewer.setWindowFlags(viewer.windowFlags() | Qt.Window)
        viewer.show()

    def handle_browse_reflog(self):
        """Opens a read-only viewer window showing the repository's HEAD reflog
        (most recent entries first), with the diff pane hidden and a minimal
        copy-SHA / show-log toolbar."""
        AppClass = _get_app_class()
        viewer = AppClass(
            self.repo_path, self.commit_sha, self.app_start_time,
            viewer_mode=True, browse_reflog=True, parent=self,
            browse_limit=50,
        )
        # The browse viewer inherits the main window's current zoom and theme.
        viewer.current_font_size = self.current_font_size
        viewer.current_font_family = self.current_font_family
        if viewer.is_dark_theme != self.is_dark_theme:
            viewer.is_dark_theme = self.is_dark_theme
            viewer.apply_theme("dark" if self.is_dark_theme else "light")
        # Set font AFTER theme to avoid stylesheet resetting widget fonts
        viewer.update_font()
        self.browse_windows.append(viewer)
        viewer.setWindowFlags(viewer.windowFlags() | Qt.Window)
        viewer.show()

    def handle_browse_tags(self):
        """Opens a read-only viewer window showing all tags in the repository
        (most recent first), with the diff pane hidden and a minimal
        copy-SHA / show-log toolbar."""
        try:
            tags = get_tags_history(self.repo_path, limit=1)
        except Exception:
            tags = []
        if not tags:
            QMessageBox.information(self, "No tags", "There are no tags in this repository.")
            return
        AppClass = _get_app_class()
        viewer = AppClass(
            self.repo_path, self.commit_sha, self.app_start_time,
            viewer_mode=True, browse_tags=True, parent=self,
            browse_limit=50,
        )
        viewer.current_font_size = self.current_font_size
        viewer.current_font_family = self.current_font_family
        if viewer.is_dark_theme != self.is_dark_theme:
            viewer.is_dark_theme = self.is_dark_theme
            viewer.apply_theme("dark" if self.is_dark_theme else "light")
        # Set font AFTER theme to avoid stylesheet resetting widget fonts
        viewer.update_font()
        self.browse_windows.append(viewer)
        viewer.setWindowFlags(viewer.windowFlags() | Qt.Window)
        viewer.show()

    def handle_browse_stash(self):
        """Opens a read-only viewer window showing the repository's stash list
        (most recent first), with the diff pane always visible."""
        try:
            stashes = get_stash_history(self.repo_path, limit=1)
        except Exception:
            stashes = []
        if not stashes:
            QMessageBox.information(self, "No stashes", "There are no stashes in this repository.")
            return
        AppClass = _get_app_class()
        viewer = AppClass(
            self.repo_path, self.commit_sha, self.app_start_time,
            viewer_mode=True, browse_stash=True, parent=self,
            browse_limit=50,
        )
        # The browse viewer inherits the main window's current zoom and theme.
        viewer.current_font_size = self.current_font_size
        viewer.current_font_family = self.current_font_family
        if viewer.is_dark_theme != self.is_dark_theme:
            viewer.is_dark_theme = self.is_dark_theme
            viewer.apply_theme("dark" if self.is_dark_theme else "light")
        # Set font AFTER theme to avoid stylesheet resetting widget fonts
        viewer.update_font()
        self.browse_windows.append(viewer)
        viewer.setWindowFlags(viewer.windowFlags() | Qt.Window)
        viewer.show()

    def handle_reflog_copy_sha(self):
        """Copies the selected reflog entry's SHA to the clipboard."""
        item = self.list_widget.currentItem()
        if item:
            self.handle_copy_sha(item)

    def handle_reflog_show_log(self):
        """Opens a read-only history viewer for the selected reflog entry's commit."""
        item = self.list_widget.currentItem()
        if item:
            self.handle_reflog_show_log_item(item)

    def handle_reflog_show_log_item(self, item):
        """Opens a read-only history viewer for a given reflog entry's commit SHA,
        reusing the browse-branch viewer (git log accepts a commit SHA directly).

        Prompts for how many commits to load (default 50); cancelling the prompt
        aborts the viewer."""
        if not item:
            return
        commit_limit, ok = QInputDialog.getInt(
            self, "Show log",
            "Number of commits to show:",
            value=50, minValue=1, maxValue=1000000, step=1
        )
        if not ok:
            return
        sha = item.text().split()[0]
        _log(f"[browse] Reflog show-log: SHA={sha[:10]}, limit={commit_limit}")
        AppClass = _get_app_class()
        viewer = AppClass(
            self.repo_path, self.commit_sha, self.app_start_time,
            viewer_mode=True, browse_branch=sha, parent=self,
            browse_limit=commit_limit, browse_tag=self.browse_tags,
        )
        # The browse viewer inherits the main window's current zoom and theme.
        viewer.current_font_size = self.current_font_size
        viewer.current_font_family = self.current_font_family
        if viewer.is_dark_theme != self.is_dark_theme:
            viewer.is_dark_theme = self.is_dark_theme
            viewer.apply_theme("dark" if self.is_dark_theme else "light")
        # Set font AFTER theme to avoid stylesheet resetting widget fonts
        viewer.update_font()
        self.browse_windows.append(viewer)
        viewer.setWindowFlags(viewer.windowFlags() | Qt.Window)
        viewer.show()

    def _reload_stash_list(self):
        """Refreshes the stash browser's list after a stash operation so the
        shown entries match the actual stash list."""
        if self.browse_stash:
            self.load_browse_history_async()

    def _current_stash_item(self):
        """Returns the currently selected list item, or None."""
        return self.list_widget.currentItem()

    def handle_stash_copy_sha(self):
        """Copies the selected stash's SHA to the clipboard."""
        item = self._current_stash_item()
        if item:
            self.handle_copy_sha(item)

    def handle_stash_apply_keep_btn(self):
        """Applies the selected stash (keeping it), via the context-menu handler."""
        item = self._current_stash_item()
        if item:
            self.handle_stash_apply(item, drop_after=False)

    def handle_stash_apply_drop_btn(self):
        """Applies the selected stash and drops it after success."""
        item = self._current_stash_item()
        if item:
            self.handle_stash_apply(item, drop_after=True)

    def handle_stash_drop_btn(self):
        """Drops the selected stash after confirmation."""
        item = self._current_stash_item()
        if item:
            self.handle_stash_drop(item)

    def handle_stash_apply(self, item, drop_after=False):
        """Applies the selected stash. If drop_after is True and the apply
        succeeds, the stash is then dropped. On apply failure the stash is
        never dropped, and the user is told so explicitly."""
        if not item:
            return
        sha = item.text().split()[0]
        _log(f"[browse] Stash apply: SHA={sha[:10]}, drop_after={drop_after}")
        confirm = QMessageBox.question(
            self, "Apply Stash",
            f"Apply stash {sha[:8]}?\n\n"
            + ("The stash WILL be dropped after a successful apply."
               if drop_after
               else "The stash will be KEPT after the apply."),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if confirm != QMessageBox.Yes:
            _log("[browse] Stash apply cancelled")
            return
        success, err = stash_apply(self.repo_path, sha)
        if not success:
            _log(f"[browse] Stash apply FAILED: {err}")
            QMessageBox.critical(
                self, "Apply Failed",
                f"Failed to apply stash {sha[:8]}.\n\n"
                f"Details: {err}\n\n"
                "The stash has NOT been dropped.")
            self._reload_stash_list()
            return

        dropped = False
        if drop_after:
            dropped = stash_drop(self.repo_path, sha)
            _log(f"[browse] Stash drop after apply: success={dropped}")

        msg = ("Apply success. Use 'Rescan Repo' to handle the unstaged changes.")
        if drop_after:
            msg += "\n\n" + ("The stash was dropped." if dropped
                             else "The stash could NOT be dropped.")
        QMessageBox.information(self, "Stash Applied", msg)
        self._reload_stash_list()

    def handle_stash_drop(self, item):
        """Drops the selected stash after user confirmation."""
        if not item:
            return
        sha = item.text().split()[0]
        _log(f"[browse] Stash drop: SHA={sha[:10]}")
        confirm = QMessageBox.question(
            self, "Drop Stash",
            f"Drop stash {sha[:8]}? This cannot be undone.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if confirm != QMessageBox.Yes:
            _log("[browse] Stash drop cancelled")
            return
        dropped = stash_drop(self.repo_path, sha)
        if dropped:
            _log("[browse] Stash dropped successfully")
            QMessageBox.information(self, "Stash Dropped",
                                    f"Stash {sha[:8]} was dropped.")
        else:
            _log("[browse] Stash drop FAILED")
            QMessageBox.critical(self, "Drop Failed",
                                 f"Failed to drop stash {sha[:8]}.")
        self._reload_stash_list()

    def handle_find_merge_base(self):
        """Finds the merge-base of the current branch and a user-chosen branch,
        then shows the SHA in a dialog with a copy-to-clipboard option."""
        dialog = MergeBaseDialog(self.repo_path, parent=self)
        if dialog.exec() != QDialog.Accepted:
            return
        other_branch = dialog.branch_name
        if not other_branch:
            QMessageBox.warning(self, "No branch selected",
                                "Please choose a branch to compare against.")
            return
        current_branch = get_current_branch(self.repo_path) or "HEAD (detached)"
        _log(f"[browse] Finding merge-base: current='{current_branch}' vs '{other_branch}'")
        if not branch_exists(self.repo_path, other_branch):
            QMessageBox.critical(self, "Branch does not exist",
                                 f"The branch '{other_branch}' does not exist.")
            return

        ref = normalize_branch_ref(self.repo_path, other_branch)
        try:
            base_sha = get_merge_base(self.repo_path, ref)
        except Exception as e:
            _log(f"[browse] Merge-base error: {e}")
            QMessageBox.critical(self, "Merge Base Error", f"Could not find the merge base.\n\nError: {e}")
            return
        if not base_sha:
            _log("[browse] No common ancestor found")
            QMessageBox.warning(
                self, "No common ancestor",
                f"No merge-base found between '{current_branch}' and '{other_branch}'.\n\n"
                "The two branches may be unrelated histories.")
            return

        short_sha = base_sha[:8]
        subject = get_commit_subject(self.repo_path, base_sha) or ""
        _log(f"[browse] Merge-base found: {short_sha} — {subject}")
        text = (f"Merge-base of <b>{current_branch}</b> and <b>{other_branch}</b>:\n\n"
                f"{base_sha}\n({short_sha}) {subject}\n\n"
                "Copy the SHA to the clipboard, or click OK to close.")
        MergeBaseResultDialog(text, base_sha, parent=self).exec()

    def handle_browse_file_log(self):
        """Opens a read-only viewer showing the history of a single file.
        Prompts for a repo-relative file path and the number of commits to load."""
        dialog = BrowseFileLogDialog(self.repo_path, parent=self)
        if dialog.exec() != QDialog.Accepted:
            return
        file_path = dialog.file_path
        commit_limit = dialog.commit_limit
        if not file_path:
            QMessageBox.warning(self, "No file path",
                                "Please enter a file path to browse.")
            return
        full_path = os.path.join(self.repo_path, file_path)
        if not os.path.exists(full_path):
            QMessageBox.critical(self, "Path does not exist",
                                 f"The path '{file_path}' does not exist.")
            return
        _log(f"[browse] Opening file log: '{file_path}', limit={commit_limit}")
        self._open_file_log_viewer(file_path, commit_limit)

    def open_file_log_for(self, file_path, commit_limit=None):
        """Opens a read-only file-log viewer for an existing repo-relative path
        without prompting (used by file-wise context menus)."""
        if commit_limit is None:
            commit_limit = self.browse_limit
        _log(f"[browse] File log for: '{file_path}', limit={commit_limit}")
        self._open_file_log_viewer(file_path, commit_limit)

    def handle_blame_file(self):
        """Opens a read-only blame viewer for a single file.
        Prompts for a repo-relative file path."""
        dialog = BlameFileDialog(self.repo_path, parent=self)
        if dialog.exec() != QDialog.Accepted:
            return
        file_path = dialog.file_path
        if not file_path:
            QMessageBox.warning(self, "No file path",
                                "Please enter a file path to blame.")
            return
        full_path = os.path.join(self.repo_path, file_path)
        if not os.path.isfile(full_path):
            QMessageBox.critical(self, "File does not exist",
                                 f"The file '{file_path}' does not exist.")
            return
        _log(f"[browse] Opening blame: '{file_path}'")
        from lib.dialogs.blame_dialog import open_blame_window
        open_blame_window(self, file_path)

    def _blame_browse_file(self):
        """Blame the file currently being browsed (browse_file)."""
        if not self.browse_file:
            return
        from lib.dialogs.blame_dialog import open_blame_window
        open_blame_window(self, self.browse_file)

    def _open_file_log_viewer(self, file_path, commit_limit):
        file_ref = self.browse_branch if self.browse_branch else None
        _log(f"[browse] Creating file-log viewer: '{file_path}', ref={file_ref}, limit={commit_limit}")
        AppClass = _get_app_class()
        viewer = AppClass(
            self.repo_path, self.commit_sha, self.app_start_time,
            viewer_mode=True, browse_file=file_path, parent=self,
            browse_limit=commit_limit, browse_file_ref=file_ref,
        )
        # The browse viewer inherits the main window's current zoom and theme.
        viewer.current_font_size = self.current_font_size
        viewer.current_font_family = self.current_font_family
        if viewer.is_dark_theme != self.is_dark_theme:
            viewer.is_dark_theme = self.is_dark_theme
            viewer.apply_theme("dark" if self.is_dark_theme else "light")
        # Set font AFTER theme to avoid stylesheet resetting widget fonts
        viewer.update_font()
        self.browse_windows.append(viewer)
        viewer.setWindowFlags(viewer.windowFlags() | Qt.Window)
        viewer.show()

    def handle_open_file_at_ref(self):
        """Open a file at a specific commit/branch/tag using the system default app.
        Shows a dialog to pick the ref and file, then extracts and opens it."""
        dialog = OpenFileAtRefDialog(self.repo_path, parent=self)
        if dialog.exec() != QDialog.Accepted:
            return
        filepath = dialog.selected_file
        sha = dialog.resolved_sha
        if not filepath or not sha:
            return

        _log(f"[browse] Open file at ref: '{filepath}' at {sha[:8]}")

        try:
            import subprocess
            import tempfile
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices

            result = subprocess.run(
                ["git", "show", f"{sha}:{filepath}"],
                cwd=self.repo_path, capture_output=True, text=True,
                encoding='utf-8', errors='replace'
            )
            if result.returncode != 0:
                QMessageBox.critical(self, "Open Failed",
                                     f"Could not extract '{filepath}' from {sha[:8]}.\n\n{result.stderr}")
                return

            basename = os.path.basename(filepath)
            tmp_dir = tempfile.mkdtemp(prefix="git-open-")
            tmp_path = os.path.join(tmp_dir, basename)
            with open(tmp_path, 'w', encoding='utf-8') as f:
                f.write(result.stdout)
            QDesktopServices.openUrl(QUrl.fromLocalFile(tmp_path))
            _log(f"[browse] Opened '{filepath}' from {sha[:8]} via {tmp_path}")
        except Exception as e:
            QMessageBox.critical(self, "Open Failed", f"Could not open file: {e}")

    def handle_diff_file_at_ref(self, filepath, current_sha):
        """Diff a file against a different version using difftool."""
        from lib.dialogs.history_branch_dialogs import DiffFileAtRefDialog
        from lib.git_helpers import (
            get_head_sha,
            run_configured_difftool,
            run_difftool_direct,
        )
        head_sha = get_head_sha(self.repo_path)
        dialog = DiffFileAtRefDialog(self.repo_path, filepath, current_sha, head_sha, parent=self)
        if dialog.exec() != QDialog.Accepted:
            return
        ref_sha = dialog.resolved_sha
        target_file = dialog.selected_file
        if not ref_sha or not target_file:
            return
        source_sha = head_sha if dialog.src_head_radio.isChecked() else current_sha
        is_head_source = dialog.src_head_radio.isChecked() or source_sha == head_sha
        if dialog.use_direct:
            _log(f"[diff] Running direct: {source_sha[:8]} {ref_sha[:8]} -- {target_file} (head_src={is_head_source})")
            ok, err = run_difftool_direct(self.repo_path, source_sha, target_file, ref_sha, target_file,
                                          source_is_head=is_head_source)
        else:
            _log(f"[diff] Running configured: difftool {source_sha[:8]} {ref_sha[:8]} -- {target_file}")
            ok, err = run_configured_difftool(self.repo_path, source_sha, target_file, ref_sha, target_file)
        if not ok:
            QMessageBox.critical(self, "Difftool Failed", f"Could not run difftool: {err}")
