import os
import subprocess
import time

from PySide6.QtCore import (
    Qt,
    QTimer,
)
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog,
    QMainWindow,
    QMessageBox,
)

from lib.git_helpers import (
    _is_git_install,
    classify_tracked_changes,
    get_current_branch,
    get_full_head_sha,
    get_head_sha,
    has_uncommitted_changes,
)
from lib.settings_store import tool_settings
from lib.widgets import BrowseDimOverlay
from lib.app_window.helpers import highlight_button_temporarily, _log, _wait_worker


class InitMixin:
    """__init__, settings, and lifecycle methods for GitInteractiveRebaseApp."""

    def __init__(self, repo_path, commit_sha, app_start_time, base_branch=None, viewer_mode=False, browse_branch=None, parent=None, browse_limit=50, browse_file=None, browse_reflog=False, browse_stash=False, browse_file_ref=None, browse_tags=False, browse_tag=False, cli_mode=False, auto_detect_base=False, preloaded_history=None):
        super().__init__(parent)
        mode = "viewer" if viewer_mode else "browse" if (browse_branch or browse_file or browse_reflog or browse_stash or browse_tags) else "main"
        _log(f"[init] Creating window: mode={mode}, branch='{browse_branch}', file='{browse_file}', "
              f"reflog={browse_reflog}, stash={browse_stash}, tags={browse_tags}, limit={browse_limit}")
        self.repo_path = repo_path
        self.commit_sha = commit_sha
        self.app_start_time = app_start_time
        self.base_branch = base_branch  # set only when auto-detected; None when SHA provided manually
        self._auto_detect_base = auto_detect_base
        self._load_more_offset = 0  # extra commits loaded beyond initial 200
        self._showing_fallback = auto_detect_base  # True when showing 200 fallback
        self._total_commit_count = 0
        self.viewer_mode = viewer_mode
        self.browse_branch = browse_branch
        self.browse_file = browse_file
        self.browse_is_dir = os.path.isdir(os.path.join(repo_path, browse_file)) if browse_file else False
        self.browse_file_ref = browse_file_ref
        self.browse_reflog = browse_reflog
        self.browse_stash = browse_stash
        self.browse_tags = browse_tags
        self.browse_tag = browse_tag
        self.browse_mode = bool(browse_branch or browse_file or browse_reflog or browse_stash or browse_tags)
        if browse_branch or browse_file or browse_reflog or browse_stash or browse_tags:
            self.viewer_mode = True
        if cli_mode:
            self.viewer_mode = True
            self.cli_mode = True
        else:
            self.cli_mode = False
        self.is_dark_theme = False  # refined in load_settings/apply_theme
        _t = time.monotonic()
        self.start_time_full_head = get_full_head_sha(self.repo_path)
        _log(f"[perf] init get_full_head_sha: {time.monotonic()-_t:.3f}s")
        _t = time.monotonic()
        self.start_time_head = get_head_sha(self.repo_path)
        _log(f"[perf] init get_head_sha: {time.monotonic()-_t:.3f}s")
        # Detect if the tool itself is running from a source repo (not pip-installed)
        _tool_dir = os.path.dirname(os.path.abspath(__file__))
        while _tool_dir and _tool_dir != os.path.dirname(_tool_dir):
            if os.path.isdir(os.path.join(_tool_dir, ".git")) or os.path.isfile(os.path.join(_tool_dir, ".git")):
                break
            _tool_dir = os.path.dirname(_tool_dir)
        self.is_running_from_repo = _is_git_install(_tool_dir) if _tool_dir else False
        self._tool_repo_path = _tool_dir if self.is_running_from_repo else None
        self.start_time_tool_head = get_head_sha(self._tool_repo_path) if self._tool_repo_path else None
        self.start_time_tool_full_head = get_full_head_sha(self._tool_repo_path) if self._tool_repo_path else None
        # For pip installs, read installed SHA from app_version.json
        if not self.start_time_tool_head:
            try:
                from lib.utils import get_assets_path
                import json as _json
                vpath = os.path.join(get_assets_path(), "app_version.json")
                if os.path.exists(vpath):
                    with open(vpath, encoding='utf-8') as f:
                        sha = _json.load(f).get("sha", "")
                        if sha:
                            self.start_time_tool_head = sha[:8]
                            self.start_time_tool_full_head = sha
            except Exception:
                pass
        self.cached_current_head_full_sha = self.start_time_full_head
        self.cached_has_uncommitted = False
        self.last_head = None
        self.redo_head = None
        self.best_commit_sha = None
        self.marked_shas = set()
        self.browse_limit = browse_limit
        self.browse_windows = []
        self.viewer_windows = []
        self.app_managed_stash_sha = None
        self.consolidated_diff_start_sha = None

        # Search options (synced from the Search Options dropdown in setup_ui)
        # (state lives in CommitFilterController)

        # Global application icon is handled in the main entry point

        # Persistence
        self.settings = tool_settings()
        # Window-type specific key prefix so main and browse windows don't
        # clobber each other's saved size/position across sessions.
        self.settings_scope = "browse" if self.browse_mode else "main"
        self.current_font_size = int(self.settings.value("font_size", 10))
        self.current_font_family = self.settings.value("font_family", None)
        self.show_diffs = self.settings.value(self._sk("show_diffs"), True, type=bool)
        self.show_origin_options = self.settings.value(self._sk("show_origin_options"), False, type=bool)
        self.show_rebase_options = self.settings.value(self._sk("show_rebase_options"), False, type=bool)
        self.show_multiselect_options = self.settings.value(self._sk("show_multiselect_options"), True, type=bool)
        self.show_local_branches = self.settings.value(self._sk("show_local_branches"), True, type=bool)
        self.show_tags = self.settings.value(self._sk("show_tags"), False, type=bool)
        self.show_stats = self.settings.value(self._sk("show_stats"), True, type=bool)
        self.show_date = self.settings.value(self._sk("show_date"), True, type=bool)
        self.show_author = self.settings.value(self._sk("show_author"), True, type=bool)

        # Column widths for commit list (None = use defaults)
        self.col_width_author = self.settings.value(self._sk("col_width_author"), 120, type=int)
        self.col_width_stats = self.settings.value(self._sk("col_width_stats"), 80, type=int)
        self.col_width_date = self.settings.value(self._sk("col_width_date"), 100, type=int)

        # Browse mode is a strict read-only history viewer: force-hide the
        # mutating groups so the user only sees the commit list + diffs.
        if self.browse_mode:
            self.show_multiselect_options = False
            self.show_origin_options = False
            self.show_rebase_options = False

        self.setWindowTitle(f"git-interactive-rebase-gui-tool : branch=..., HEAD=..., path={self.repo_path}") # Temporary name until load_history updates it
        self.resize(1100, 800)
        self.setMinimumWidth(1100)

        # Performance Cache — created before setup_ui so CommitFilterController
        # can be wired with a reference to it.
        self.commit_cache = {} # sha -> {'meta': str, 'msg': str, 'diff': str, 'files': list}

        _t = time.monotonic()
        self.setup_ui()
        _log(f"[perf] setup_ui: {time.monotonic()-_t:.3f}s")
        self.restore_visibility_settings()
        self.load_settings()

        # Debounce timer for side diff updates
        self.update_diff_timer = QTimer(self)
        self.update_diff_timer.setSingleShot(True)
        self.update_diff_timer.timeout.connect(self._do_update_side_diff)

        if self.browse_mode:
            # Pre-fetched history (e.g. from "View commits in merge") takes priority
            if preloaded_history is not None:
                history, tag_map = preloaded_history
                self._merged_range_history = history
                self._merged_range_tag_map = tag_map
            self.load_browse_history_async()
        else:
            _t = time.monotonic()
            self.load_history()
            _log(f"[perf] load_history (total): {time.monotonic()-_t:.3f}s")
            if self._auto_detect_base:
                QTimer.singleShot(0, self._detect_base_async)
        self.update_rebase_buttons()
        self.list_widget.setFocus()

        if self.viewer_mode and not self.browse_mode:
            QTimer.singleShot(0, self._notify_viewer_mode)

        # Check for updates on startup if enabled
        _s = tool_settings()
        if _s.value("startup/auto_check_updates", True, type=bool):
            QTimer.singleShot(500, self._check_updates_on_startup)
        else:
            _log("[startup_check] auto-check updates disabled")

    def _sk(self, key):
        """Scopes a settings key by window type so main and browse windows keep
        independent saved options (e.g. show_date, show_stats)."""
        return f"{self.settings_scope}/{key}"

    def load_settings(self):
        """Loads persistent user settings like font size and theme."""
        # Diff Tab
        if self.browse_mode:
            # Always land on the plain-diff tab in browse mode so a diff is
            # visible immediately (the file-wise pane looks empty without a selection).
            diff_tab_index = 0
        else:
            diff_tab_index = self.settings.value(self._sk("diff_tab_index"), 0, type=int)
        if hasattr(self, 'diff_tab_widget'):
            self.diff_tab_widget.setCurrentIndex(diff_tab_index)

        # Font Size
        size = self.settings.value("font_size", 10, type=int)
        self.current_font_size = size
        self.update_font()

        # Theme
        theme = self.settings.value("theme", "light", type=str)
        self.is_dark_theme = (theme == "dark")
        if self.is_dark_theme:
            self.dark_radio.setChecked(True)
        else:
            self.light_radio.setChecked(True)
        self.apply_theme(theme)

        # Search options (Match Case / Whole Word / Display Only Matching)
        if hasattr(self, 'commit_search_match_case_action'):
            mc = self.settings.value(self._sk("search_match_case"), False, type=bool)
            # Whole Word is intentionally not persisted: always start the tool with it off.
            ww = False
            self.settings.remove(self._sk("search_whole_word"))
            do = self.settings.value(self._sk("search_display_only"), False, type=bool)
            self._filter_controller.set_search_options(mc, ww, do)
            # Apply without firing toggled (avoids re-running the search during startup)
            for action, value in ((self.commit_search_match_case_action, mc),
                                  (self.commit_search_whole_word_action, ww),
                                  (self.commit_search_display_only_action, do)):
                action.blockSignals(True)
                action.setChecked(value)
                action.blockSignals(False)

        # Window Geometry and State
        geometry = self.settings.value(self._sk("geometry"))
        if geometry:
            self.restoreGeometry(geometry)

        window_state = self.settings.value(self._sk("windowState"))
        if window_state:
            self.restoreState(window_state)

        is_maximized = self.settings.value(self._sk("isMaximized"), False, type=bool)
        if is_maximized:
            self.showMaximized()

    def closeEvent(self, event):
        """Save settings, close child browse windows, then exit."""
        self.settings.setValue(self._sk("geometry"), self.saveGeometry())
        self.settings.setValue(self._sk("windowState"), self.saveState())
        self.settings.setValue(self._sk("isMaximized"), self.isMaximized())
        self.settings.setValue(self._sk("show_stats"), self.show_stats)
        self.settings.setValue(self._sk("show_date"), self.show_date)
        self.settings.setValue(self._sk("show_author"), self.show_author)
        self.settings.setValue(self._sk("col_width_author"), self.col_width_author)
        self.settings.setValue(self._sk("col_width_stats"), self.col_width_stats)
        self.settings.setValue(self._sk("col_width_date"), self.col_width_date)
        for viewer in list(self.browse_windows):
            try:
                viewer.close()
            except Exception:
                pass
        self.browse_windows.clear()
        for dlg in self.findChildren(QDialog):
            try:
                dlg.close()
            except Exception:
                pass
        if self.browse_mode and self.parent():
            parent = self.parent()
            if hasattr(parent, 'browse_windows') and self in parent.browse_windows:
                parent.browse_windows.remove(self)
        # Wait for all in-flight background threads before destroying the window.
        # Without this, Python GC drops QThread references while threads are still
        # running, producing 'QThread: Destroyed while thread is still running'.
        _wait_worker(getattr(self, '_startup_check_worker', None), 'startup_check')
        for w in list(getattr(self, '_active_numstat_workers', set())):
            _wait_worker(w, 'numstat')
        for w in list(getattr(self, '_active_workers', set())):
            # Kill any running git child first: on the progress path there
            # is no total deadline anymore, so without this a hung fetch
            # would outlive the window as an orphan process. A no-op for
            # workers whose commands are already bounded.
            abort = getattr(w, 'abort', None)
            if callable(abort):
                abort()
            _wait_worker(w, 'git')
        super().closeEvent(event)

    def update_window_title(self):
        """Updates window title with branch, HEAD, and path."""
        app_time = self.app_start_time if self.app_start_time else "N/A"
        if self.browse_stash:
            title = (f"Browse Stashes (read-only, latest "
                     f"{self.browse_limit}), path={self.repo_path}")
            self.setWindowTitle(title)
            return
        if self.browse_reflog:
            title = (f"Browse Reflog (read-only, latest "
                     f"{self.browse_limit}), path={self.repo_path}")
            self.setWindowTitle(title)
            return
        if self.browse_tags:
            title = (f"Browse Tags (read-only, latest "
                     f"{self.browse_limit}), path={self.repo_path}")
            self.setWindowTitle(title)
            return
        if self.browse_file:
            label = "Browse Path" if self.browse_is_dir else "Browse File"
            if self.browse_file_ref:
                title = (f"{label}: {self.browse_file} @ {self.browse_file_ref} (read-only, latest "
                         f"{self.browse_limit}), path={self.repo_path}")
            else:
                title = (f"{label}: {self.browse_file} (read-only, latest "
                         f"{self.browse_limit}), path={self.repo_path}")
            self.setWindowTitle(title)
            return
        if self.browse_branch and self.browse_mode:
            label = "Browse Tag" if self.browse_tag else "Browse Branch"
            title = (f"{label}: {self.browse_branch} (read-only, latest "
                     f"{self.browse_limit}), path={self.repo_path}")
            self.setWindowTitle(title)
            return
        if self.browse_branch and getattr(self, 'cli_mode', False):
            title = f"git-interactive-rebase-gui-tool [VIEWER MODE] : branch={self.browse_branch} (read-only), path={self.repo_path}"
            self.setWindowTitle(title)
            return
        branch = get_current_branch(self.repo_path)
        mode_str = " [VIEWER MODE]" if self.viewer_mode else ""
        title = f"git-interactive-rebase-gui-tool{mode_str} : branch={branch}, path={self.repo_path}, app_start_time={app_time}"
        self.setWindowTitle(title)

    def get_head_sha(self):
        """Returns the current HEAD SHA of the repository."""
        try:
            return subprocess.check_output(['git', 'rev-parse', 'HEAD'],
                                          cwd=self.repo_path).decode().strip()
        except:
            return "unknown"

    def log_action(self, sha, action, old_head, new_head):
        """Prints a standardized, user-friendly log message for an action."""
        # Shorten SHAs for readability
        s_sha = sha[:8] if sha and len(sha) > 8 else (sha or "N/A")
        s_old = old_head[:8] if len(old_head) > 8 else old_head
        s_new = new_head[:8] if len(new_head) > 8 else new_head

        _log(f"{s_sha} {action}, HEAD before={s_old}, HEAD after={s_new}")

    def _check_head_unchanged(self):
        """
        Checks that the repository HEAD has not changed since the commit graph
        was last loaded/refreshed. Returns True if it is safe to proceed,
        False otherwise.

        When the HEAD has drifted this method shows a user-friendly informational
        dialog (OK-only) and returns False so every caller can abort immediately
        without performing any history-modifying operation.
        """
        current = get_full_head_sha(self.repo_path)
        if current == self.cached_current_head_full_sha:
            return True
        QMessageBox.information(
            self,
            "Repository Changed",
            "The repository has changed since it was last scanned.\n\n"
            "Please refresh the repository before performing this operation."
        )
        return False

    def _check_no_unstaged_changes(self):
        """
        Checks that the repository has no unstaged changes before performing
        a history-modifying operation. Returns True if safe to proceed,
        False otherwise.

        When unstaged changes are present this method shows a user-friendly
        informational dialog (OK-only) and returns False so every caller can
        abort immediately without performing any history-modifying operation.
        """
        has_staged, has_unstaged = classify_tracked_changes(self.repo_path)
        if not has_unstaged:
            return True
        highlight_button_temporarily(self.rescan_btn, blinks=5)
        QMessageBox.information(
            self,
            "Unstaged Changes Detected",
            "There are unstaged changes in the repository.\n\n"
            "Please use 'Rescan Repo' to handle the unstaged changes."
        )
        return False

    def _check_staged_changes(self):
        """
        Checks that the repository has no staged changes before performing
        a history-modifying operation. Returns True if safe to proceed,
        False otherwise.

        When staged changes are present this method shows a user-friendly
        informational dialog (OK-only) and returns False so every caller can
        abort immediately without performing any history-modifying operation.
        """
        has_staged, has_unstaged = classify_tracked_changes(self.repo_path)
        if not has_staged:
            return True
        highlight_button_temporarily(self.repo_btn, blinks=5)
        QMessageBox.information(
            self,
            "Staged Changes Detected",
            "There are staged changes in the repository.\n\n"
            "Please use Repo -> 'Handle Staged Changes' to process them first."
        )
        return False

    def _check_not_viewer_mode(self):
        """
        Checks whether Viewer Mode is enabled. Returns True if Viewer Mode is disabled,
        False otherwise.

        When Viewer Mode is enabled, displays a message informing the user to restart
        without --viewer-mode to perform history-modifying operations.
        """
        if not self.viewer_mode:
            return True
        highlight_button_temporarily(self.exit_viewer_mode_btn, blinks=5)
        if getattr(self, 'cli_mode', False):
            QMessageBox.information(
                self,
                "Viewer Mode",
                "git-interactive-rebase-gui-tool is running in Viewer Mode.\n\n"
                "This branch was opened in read-only mode with --branch. "
                "History-modifying operations are not available.")
        else:
            QMessageBox.information(
                self,
                "Viewer Mode",
                "git-interactive-rebase-gui-tool is running in Viewer Mode.\n\n"
                "Please press the 'Exit Viewer Mode' button or restart the tool without --viewer-mode "
                "to perform history-modifying operations."
            )
        return False

    def handle_exit_viewer_mode(self):
        if getattr(self, 'cli_mode', False):
            QMessageBox.information(
                self, "Viewer Mode",
                "Cannot exit viewer mode when opened with --branch.\n\n"
                "The branch was opened in read-only mode.")
            return
        self.viewer_mode = False
        self.exit_viewer_mode_btn.setVisible(False)
        self.update_window_title()

    def _notify_viewer_mode(self):
        """Highlight the 'Exit Viewer Mode' button and inform the user that the app is in Viewer Mode."""
        highlight_button_temporarily(self.exit_viewer_mode_btn, blinks=5)
        QMessageBox.information(
            self,
            "Viewer Mode",
            "git-interactive-rebase-gui-tool is running in Viewer Mode.\n\n"
            "Please press the 'Exit Viewer Mode' button to re-enable history-modifying operations."
        )

    def restore_visibility_settings(self):
        """Restores visibility of optional groups."""
        # Origin Options Visibility
        self.origin_group.setVisible(self.show_origin_options)

        # Rebase Options Visibility
        self.rebase_group.setVisible(self.show_rebase_options)

        # Squash Options Visibility
        self.squash_group.setVisible(self.show_multiselect_options)
