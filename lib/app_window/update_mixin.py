import os
import subprocess
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QMessageBox,
)
from lib.git_helpers import (
    _is_git_install,
    build_update_command,
    GIT_REPO_URL,
    local_contains_remote_commit,
)
from lib.utils import get_assets_path
from lib.dialogs import ProgressDialog
from lib.app_window.workers import (
    GitWorker,
    SelfUpdateWorker,
    _NET_TIMEOUT,
)
from lib.app_window.helpers import _log


class UpdateMixin:
    @staticmethod
    def _sha_matches(first, second):
        """True when two SHAs identify the same commit (allowing short/full)."""
        if not first or not second:
            return False
        first = str(first).strip()
        second = str(second).strip()
        return (
            bool(first and second)
            and (first == second
                 or first.startswith(second)
                 or second.startswith(first))
        )

    def _running_version_sha(self):
        """The version loaded at startup, i.e. the code this process runs."""
        full = getattr(self, "start_time_tool_full_head", None)
        if full:
            return str(full).strip()
        short = getattr(self, "start_time_tool_head", None)
        return str(short).strip() if short else ""

    @staticmethod
    def _disk_version_sha(tool_dir, is_git_install):
        """The version currently on disk (checkout HEAD or app_version.json)."""
        if is_git_install:
            try:
                res = subprocess.run(
                    ["git", "rev-parse", "HEAD"],
                    cwd=tool_dir, capture_output=True, text=True,
                    encoding='utf-8', errors='replace',
                )
                if res.returncode == 0:
                    return res.stdout.strip()
            except Exception:
                pass
        else:
            try:
                import json
                assets_dir = get_assets_path()
                json_path = os.path.join(assets_dir, "app_version.json")
                if os.path.exists(json_path):
                    with open(json_path, "r", encoding='utf-8') as f:
                        data = json.load(f)
                        return str(data.get("sha", "") or "").strip()
            except Exception:
                pass
        return ""

    def handle_check_for_updates(self, parent=None, on_status=None):
        """Checks for updates from the remote repository.

        ``parent`` is the dialog/widget to anchor dialogs to (defaults to the
        main window); ``on_status`` optionally receives status transitions.
        """
        REPO_URL = GIT_REPO_URL.removeprefix("git+")
        UPDATE_URL = "https://github.com/shyjun/git-interactive-rebase-gui-tool?tab=readme-ov-file#-staying-updated"
        ui_parent = parent or self

        def _set_status(state, remote_sha=None):
            self._set_update_status(state, remote_sha)
            if on_status is not None:
                try:
                    on_status(state, remote_sha)
                except RuntimeError:
                    pass

        # BUG-13 fix: prevent concurrent check/update workers by disabling
        # the action while it is already in flight.
        if getattr(self, "_update_in_flight", False):
            return
        self._update_in_flight = True

        # 1. Find the tool's own directory
        import lib
        tool_dir = os.path.abspath(os.path.join(os.path.dirname(lib.__file__), ".."))
        local_sha = "Unknown"
        is_git_install = _is_git_install(tool_dir)
        _log(f"[check_update] tool_dir={tool_dir}  is_git={is_git_install}")

        # 2. Extract the running version (startup SHA) and the on-disk version
        # (checkout HEAD / app_version.json). The running version decides what
        # the user is actually executing; the disk version lets us detect an
        # update that is already downloaded and only needs a restart.
        disk_sha = self._disk_version_sha(tool_dir, is_git_install)
        running_sha = self._running_version_sha() or disk_sha
        _log(
            f"[check_update] running={running_sha[:8] if running_sha else 'Unknown'} "
            f"disk={disk_sha[:8] if disk_sha else 'Unknown'}"
        )

        # 3. If no version info found, show manual update help
        if not running_sha or running_sha.strip().lower() in ("unknown", ""):
            self._update_in_flight = False
            _set_status("failed")
            msg = (
                "<b>Version Check Unavailable</b><br><br>"
                "Could not determine your current version (missing .git folder and app_version.json).<br><br>"
                f"Please check the <a href='{UPDATE_URL}'>Staying Updated</a> section in README for update instructions."
            )
            box = QMessageBox(ui_parent)
            box.setWindowTitle("Check for Updates")
            box.setText(msg)
            box.setTextFormat(Qt.RichText)
            box.setIcon(QMessageBox.Information)
            box.setStandardButtons(QMessageBox.Ok)
            box.exec()
            return

        # 4. Proceed with Remote check
        _set_status("checking")
        self.progress_dialog = ProgressDialog(
            "Checking for Updates", "Connecting to GitHub...", ui_parent)

        # BUG-9 fix: use tool_dir (a valid directory) as cwd, not self.repo_path
        # (the user's repository), which is semantically wrong and fragile.
        self.worker = GitWorker(["git", "ls-remote", REPO_URL, "HEAD"], tool_dir,
                                timeout=_NET_TIMEOUT)

        def on_check_finished(success, stdout, stderr):
            self._update_in_flight = False
            if hasattr(self, 'progress_dialog'):
                self.progress_dialog.close()

            if not success or not stdout.strip():
                _set_status("failed")
                QMessageBox.warning(ui_parent, "Check Failed", "Could not check for updates. Please check your internet connection.")
                return

            remote_sha = stdout.split()[0].strip()

            if self._sha_matches(running_sha, remote_sha):
                _set_status("up_to_date")
                QMessageBox.information(
                    ui_parent, "No Updates",
                    f"You are already using the latest version. ({running_sha[:8]})")
            elif (
                is_git_install
                and local_contains_remote_commit(
                    tool_dir, remote_sha, running_sha)
            ):
                _log(
                    f"[check_update] local checkout already contains remote "
                    f"{remote_sha[:8]} (running={running_sha[:8]}); "
                    "treating as up to date"
                )
                _set_status("up_to_date")
                QMessageBox.information(
                    ui_parent, "No Updates",
                    f"You are already using the latest version. ({running_sha[:8]})")
            elif (
                disk_sha
                and self._sha_matches(disk_sha, remote_sha)
                and not self._sha_matches(disk_sha, running_sha)
            ):
                _set_status("restart_required", remote_sha)
                QMessageBox.information(
                    ui_parent, "Restart Required",
                    f"Update downloaded — restart to load {remote_sha[:8]}.")
            else:
                _set_status("available", remote_sha)
                cmd = build_update_command(tool_dir, is_pip=not is_git_install)
                msg = (
                    "<b>Update Available!</b><br><br>"
                    "A newer version of the tool is available on GitHub.<br><br>"
                    "You can update now, or copy the command below to update later:<br><br>"
                    f"<code>{cmd}</code><br><br>"
                    "After updating, the tool must be restarted for changes to take effect."
                )
                box = QMessageBox(ui_parent)
                box.setWindowTitle("Update Available")
                box.setText(msg)
                box.setTextFormat(Qt.RichText)
                box.setIcon(QMessageBox.Information)
                update_button = box.addButton("Update Now", QMessageBox.AcceptRole)
                copy_button = box.addButton("Copy to clipboard", QMessageBox.ActionRole)
                cancel_button = box.addButton("Cancel", QMessageBox.RejectRole)
                box.setDefaultButton(update_button)
                box.exec()

                clicked = box.clickedButton()
                if clicked == copy_button:
                    QApplication.clipboard().setText(cmd)
                    QMessageBox.information(
                        ui_parent, "Copied",
                        f"Command copied to clipboard:\n\n{cmd}")
                elif clicked == update_button:
                    self._run_self_update(
                        tool_dir, parent=ui_parent, on_status=on_status)

        self.worker.git_finished.connect(on_check_finished)
        _log("[thread] update check worker.start()")
        self.worker.start()
        self.progress_dialog.exec()

    def _run_self_update(self, tool_dir, parent=None, on_status=None):
        """Performs the in-app self-update with a progress dialog."""
        ui_parent = parent or self
        # BUG-13 fix: mark in-flight so a second invocation is blocked.
        self._update_in_flight = True
        self.update_progress_dialog = ProgressDialog(
            "Updating Tool", "Updating to the latest version...", ui_parent)
        self.update_worker = SelfUpdateWorker(tool_dir)

        def on_update_finished(ok, message):
            self._update_in_flight = False
            if hasattr(self, 'update_progress_dialog'):
                self.update_progress_dialog.close()

            if ok:
                self._set_update_status("restart_required")
                if on_status is not None:
                    try:
                        on_status("restart_required", None)
                    except RuntimeError:
                        pass
                QMessageBox.information(
                    ui_parent, "Update Successful",
                    f"{message}\n\nPlease restart the tool to apply the update."
                )
            else:
                if on_status is not None:
                    try:
                        on_status("failed", None)
                    except RuntimeError:
                        pass
                QMessageBox.critical(ui_parent, "Update Failed", message)

        self.update_worker.update_finished.connect(on_update_finished)
        _log("[thread] update self-update worker.start()")
        self.update_worker.start()
        self.update_progress_dialog.exec()
