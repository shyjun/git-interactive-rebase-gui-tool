import subprocess
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QMessageBox,
)
from lib.git_helpers import (
    branch_exists,
    get_branch_upstream,
    get_current_branch,
    get_push_remote,
    get_remotes,
    merge_would_conflict,
    rebase_in_progress,
    resolve_branch_upstream,
    split_remote_branch_ref,
)
from lib.dialogs import ProgressDialog, PullDialog, PushDialog, RefTargetDialog
from lib.app_window.workers import GitWorker, _NET_TIMEOUT, ABORTED
from lib.app_window.helpers import _log


class ResetMixin:
    def handle_git_fetch(self, remote=None):
        """Runs git fetch, optionally from a specific remote."""
        if not isinstance(remote, str) or not remote.strip():
            remote = ""
        cmd = ["git", "fetch", "--progress"]
        if remote:
            cmd.append(remote)
        _log("Running git fetch" + (f" {remote}..." if remote else "..."))
        self.progress_dialog = ProgressDialog(
            "Git Fetching", "git fetch in progress...", self, abortable=True)

        if not hasattr(self, '_active_workers'):
            self._active_workers = set()

        worker = GitWorker(cmd, self.repo_path,
                           timeout=_NET_TIMEOUT, progress=True)
        self._active_workers.add(worker)
        worker.git_finished.connect(lambda *a: self._active_workers.discard(worker))
        worker.git_finished.connect(self.on_fetch_finished)
        worker.git_progress.connect(self.progress_dialog.set_progress)
        self.progress_dialog.abort_requested.connect(worker.abort)
        self.worker = worker
        _log("[thread] GitWorker.start()")
        worker.start()

        self.progress_dialog.exec()

    def on_fetch_finished(self, success, stdout, stderr):
        if hasattr(self, 'progress_dialog'):
            self.progress_dialog.close()

        if stderr == ABORTED:
            # user pressed Abort: nothing was changed, nothing to refresh
            QMessageBox.information(
                self, "Fetch Aborted", "The fetch was aborted. Nothing was updated.")
            return
        if success:
            QMessageBox.information(self, "Success", "Successfully ran 'git fetch'.")
            self.load_history()
        else:
            QMessageBox.critical(self, "Fetch Failed", f"Could not perform git fetch.\n\nError: {stderr}")

    def handle_git_pull(self):
        """Lets the user choose fetch / merge / rebase, then runs it.

        Pull options fetch first so remote-tracking refs are current; the pull
        is then previewed with 'git merge-tree' (read-only). If the preview
        shows any chance of conflict, the pull is NOT run and the user is
        asked to do it manually - the tool never leaves the repo in a
        conflicted state."""
        if not self._check_not_viewer_mode():
            return
        if not self._check_head_unchanged():
            return
        if not self._check_no_unstaged_changes():
            return

        branch = get_current_branch(self.repo_path)
        configured_upstream = get_branch_upstream(self.repo_path, branch)
        upstream = resolve_branch_upstream(self.repo_path, branch)
        fallback_fetch_remote = ""
        if upstream and not configured_upstream:
            fallback_fetch_remote, _ = split_remote_branch_ref(
                self.repo_path, upstream)
        dialog = PullDialog(self, branch=branch, upstream=upstream)
        if dialog.exec() != QDialog.Accepted:
            return
        option = dialog.get_selected_option()

        if option == PullDialog.OPTION_FETCH:
            self.handle_git_fetch(fallback_fetch_remote or None)
            return

        if not branch or branch in ("DETACHED", "Unknown"):
            QMessageBox.warning(self, "Pull", "Not currently on a branch; cannot pull.")
            return
        if not upstream:
            QMessageBox.warning(
                self, "Pull",
                f"No upstream branch found for '{branch}'.\n"
                "Fetch first, or set up an upstream for this branch."
            )
            return

        self._pull_rebase = option == PullDialog.OPTION_REBASE
        label = "git pull --rebase" if self._pull_rebase else "git pull"
        _log(f"Running {label} (fetch first)...")
        self.progress_dialog = ProgressDialog(
            "Git Pull", f"{label}: fetching remote...", self, abortable=True)

        if not hasattr(self, '_active_workers'):
            self._active_workers = set()

        fetch_cmd = ["git", "fetch", "--progress"]
        if fallback_fetch_remote:
            fetch_cmd.append(fallback_fetch_remote)
        worker = GitWorker(fetch_cmd, self.repo_path,
                           timeout=_NET_TIMEOUT, progress=True)
        self._active_workers.add(worker)
        worker.git_finished.connect(lambda *a: self._active_workers.discard(worker))
        worker.git_finished.connect(self._on_pull_fetch_finished)
        worker.git_progress.connect(self.progress_dialog.set_progress)
        self.progress_dialog.abort_requested.connect(worker.abort)
        self.worker = worker
        _log("[thread] GitWorker.start()")
        worker.start()

        self.progress_dialog.exec()

    def _on_pull_fetch_finished(self, success, stdout, stderr):
        if hasattr(self, 'progress_dialog'):
            self.progress_dialog.close()

        if stderr == ABORTED:
            # aborted before anything ran: no pull chain, no refresh
            QMessageBox.information(
                self, "Pull Aborted",
                "The pull was aborted during the fetch. Nothing was updated.")
            return

        if not success:
            QMessageBox.critical(
                self, "Pull Failed",
                f"git fetch (before pull) failed.\n\nError: {stderr}"
            )
            return

        branch = get_current_branch(self.repo_path)
        if not branch or branch in ("DETACHED", "Unknown"):
            QMessageBox.warning(self, "Pull", "Not currently on a branch; cannot pull.")
            return
        upstream = resolve_branch_upstream(self.repo_path, branch)
        if not upstream:
            QMessageBox.warning(
                self, "Pull",
                f"No upstream branch found for '{branch}'.\n"
                "Fetch first, or set up an upstream for this branch."
            )
            return
        rebase = getattr(self, '_pull_rebase', False)
        label = "git pull --rebase" if rebase else "git pull"

        has_conflict, files = merge_would_conflict(self.repo_path, "HEAD", upstream)
        if has_conflict:
            detail = "\n".join(f"  {f}" for f in files) if files else "  (specific files could not be determined)"
            QMessageBox.warning(
                self, "Pull May Conflict",
                f"Pulling from '<b>{upstream}</b>' would likely cause conflicts "
                f"with your local commits.\n\n"
                f"Conflicting file(s):\n{detail}\n\n"
                f"The pull was <b>not</b> run. Please run '<b>{label}</b>' "
                "yourself and resolve any conflicts."
            )
            return

        _log(f"Conflict check clean; running {label}...")
        # Snapshot HEAD pre-pull so Undo reverts the pull itself, not
        # whatever operation ran before it (same pattern as reset/rebase).
        self.save_undo_state()
        # No Abort button here: killing `git pull --rebase` mid-flight would
        # leave the repository stuck mid-rebase. The fetch stage above IS
        # abortable; this stage is bounded by the stall watchdog instead.
        self.progress_dialog = ProgressDialog(
            "Git Pull", f"{label} in progress...", self)

        # git >= 2.27 refuses plain `git pull` on divergent branches without an
        # explicit strategy; --no-rebase (= merge) matches the default behavior.
        # Pass the resolved remote and branch explicitly so pull works even
        # when the upstream was resolved by fallback rather than branch config.
        strategy = "--rebase" if rebase else "--no-rebase"
        remote, remote_branch = split_remote_branch_ref(self.repo_path, upstream)
        cmd = ["git", "pull", strategy, "--progress"]
        if remote and remote_branch:
            cmd.extend([remote, remote_branch])
        worker = GitWorker(cmd, self.repo_path, timeout=_NET_TIMEOUT, progress=True)
        self._active_workers.add(worker)
        worker.git_finished.connect(lambda *a: self._active_workers.discard(worker))
        worker.git_finished.connect(self._on_pull_finished)
        worker.git_progress.connect(self.progress_dialog.set_progress)
        self.worker = worker
        _log("[thread] GitWorker.start()")
        worker.start()

        self.progress_dialog.exec()

    def _on_pull_finished(self, success, stdout, stderr):
        if hasattr(self, 'progress_dialog'):
            self.progress_dialog.close()

        if stderr == ABORTED:
            # only reachable via closeEvent (no Abort button on this stage):
            # nothing to refresh, and the shutdown is about to happen anyway
            QMessageBox.information(self, "Pull Aborted", "The pull was aborted.")
            return

        rebase = getattr(self, '_pull_rebase', False)
        label = "git pull --rebase" if rebase else "git pull"
        if success:
            QMessageBox.information(self, "Success", f"Successfully ran '{label}'.")
        else:
            QMessageBox.critical(
                self, "Pull Failed",
                f"Could not perform '{label}'.\n\nError: {stderr}"
            )
        self.load_history()
        self._notify_browse_windows()


    def handle_git_reset_hard_origin(self):
        """Runs git reset --hard to the current branch's resolved upstream."""
        if not self._check_not_viewer_mode():
            return
        branch = get_current_branch(self.repo_path)
        if not branch or branch in ("DETACHED", "Unknown"):
            QMessageBox.warning(self, "Reset", "Not currently on a branch; cannot reset to upstream.")
            return
        upstream_ref = resolve_branch_upstream(self.repo_path, branch)
        if not upstream_ref:
            QMessageBox.warning(
                self, "No Upstream",
                f"No upstream branch found for '{branch}'.\n"
                "Fetch first, or set up an upstream for this branch."
            )
            return

        # Check if HEAD is already at the upstream ref.
        try:
            head_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.repo_path).decode('utf-8').strip()
            upstream_sha = subprocess.check_output(["git", "rev-parse", upstream_ref], cwd=self.repo_path).decode('utf-8').strip()
            if head_sha == upstream_sha:
                QMessageBox.information(self, "Nothing to do", f"Current HEAD is same as {upstream_ref} HEAD. Nothing to do.")
                return
        except Exception:
            pass # Delegate any missing-ref failure to the confirmation/reset path.

        reply = QMessageBox.question(
            self,
            "Confirm Reset to Upstream",
            f"Are you sure you want to <b>reset --hard {upstream_ref}</b>?<br><br>"
            f"This will discard all uncommitted changes and move your branch to '{upstream_ref}'.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self.save_undo_state()
            _log(f"Resetting hard to {upstream_ref}...")

            self.progress_dialog = ProgressDialog("Resetting", f"Resetting hard to {upstream_ref}...", self)
            self.worker = GitWorker(["git", "reset", "--hard", upstream_ref], self.repo_path)

            def on_origin_reset_finished(success, stdout, stderr):
                if hasattr(self, 'progress_dialog'):
                    self.progress_dialog.close()

                if success:
                    QMessageBox.information(self, "Success", f"Successfully reset --hard to {upstream_ref}.")
                else:
                    QMessageBox.critical(self, "Reset Failed", f"Could not perform reset to {upstream_ref}.\n\nError: {stderr}")

                self.load_history()

            self.worker.git_finished.connect(on_origin_reset_finished)
            _log("[thread] GitWorker.start()")
            self.worker.start()
            self.progress_dialog.exec()
        else:
            _log(f"Cancelled reset hard to {upstream_ref}.")

    def handle_git_push_force(self):
        """Opens push options dialog and executes the chosen git push command."""
        if not self._check_not_viewer_mode():
            return

        branch = get_current_branch(self.repo_path)
        if not branch or branch in ("DETACHED", "Unknown"):
            QMessageBox.warning(self, "Push", "Not currently on a branch; cannot push.")
            return
        remotes = get_remotes(self.repo_path)
        remote = get_push_remote(self.repo_path, branch)
        dlg = PushDialog(
            parent=self, is_dark=getattr(self, 'is_dark_theme', False),
            remote=remote, remotes=remotes, branch=branch)
        if dlg.exec() != QDialog.Accepted:
            _log("Cancelled push.")
            return

        cmd, cmd_label = dlg.get_git_command()
        # --progress is not one of the dialog's options; it only makes git
        # report percentages (the label stays as the dialog worded it).
        cmd = [*cmd, "--progress"]
        _log(f"Performing {cmd_label}...")
        self.progress_dialog = ProgressDialog(
            "Git Pushing", f"{cmd_label} in progress...", self, abortable=True)

        if not hasattr(self, '_active_workers'):
            self._active_workers = set()

        worker = GitWorker(cmd, self.repo_path, timeout=_NET_TIMEOUT, progress=True)
        self._active_workers.add(worker)
        worker.git_finished.connect(lambda *a: self._active_workers.discard(worker))
        worker.git_finished.connect(lambda success, stdout, stderr, lbl=cmd_label: self.on_push_finished(success, stdout, stderr, lbl))
        worker.git_progress.connect(self.progress_dialog.set_progress)
        self.progress_dialog.abort_requested.connect(worker.abort)
        self.worker = worker
        _log("[thread] GitWorker.start()")
        worker.start()

        self.progress_dialog.exec()

    def on_push_finished(self, success, stdout, stderr, cmd_label="git push"):
        if hasattr(self, 'progress_dialog'):
            self.progress_dialog.close()

        if stderr == ABORTED:
            QMessageBox.information(
                self, "Push Aborted", f"{cmd_label} was aborted. Nothing was pushed.")
            return
        if success:
            QMessageBox.information(self, "Success", f"Successfully ran '{cmd_label}'.")
            self.load_history()
        else:
            QMessageBox.critical(self, "Push Failed", f"Could not perform {cmd_label}.\n\nError: {stderr}")


    def update_rebase_buttons(self):
        """Updates the enabled state of rebase buttons based on branch existence."""
        has_master = branch_exists(self.repo_path, "master")
        has_main = branch_exists(self.repo_path, "main")

        self.rebase_master_btn.setEnabled(has_master)
        self.rebase_master_btn.setText("git rebase master" if has_master else "git rebase master (NA)")

        self.rebase_main_btn.setEnabled(has_main)
        self.rebase_main_btn.setText("git rebase main" if has_main else "git rebase main (NA)")

    def handle_git_rebase_master(self):
        if not self._check_not_viewer_mode():
            return
        self.perform_rebase("master")

    def handle_git_rebase_main(self):
        if not self._check_not_viewer_mode():
            return
        self.perform_rebase("main")

    def handle_git_rebase_custom(self):
        if not self._check_not_viewer_mode():
            return
        dlg = RefTargetDialog(
            self.repo_path, "Rebase On Top Of",
            "Rebase current branch on top of:",
            ok_text="Rebase", exclude_current=True, parent=self)
        if dlg.exec() == QDialog.Accepted:
            self.perform_rebase(dlg.ref)

    def perform_rebase(self, target):
        """Performs git rebase <target> with confirmation."""
        if not self._check_not_viewer_mode():
            return
        reply = QMessageBox.question(
            self,
            "Confirm Rebase",
            f"Are you sure you want to <b>rebase</b> current branch on top of <b>{target}</b>?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return
        if not self._check_head_unchanged():
            return
        if not self._check_no_unstaged_changes():
            return
        if not self._check_staged_changes():
            return
        self.save_undo_state()
        old_head = self.get_head_sha()
        _log(f"Rebasing onto {target}...")

        self.progress_dialog = ProgressDialog(
            "Rebasing", f"Rebasing current branch onto {target}...", self)
        self.worker = GitWorker(["git", "rebase", target], self.repo_path)

        def on_rebase_finished(success, stdout, stderr):
            if hasattr(self, 'progress_dialog'):
                self.progress_dialog.close()
            if success:
                self.load_history()
                new_head = self.get_head_sha()
                self.log_action(target, f"rebased onto {target}", old_head, new_head)
                QMessageBox.information(self, "Success", f"Successfully rebased onto {target}.")
            else:
                # A failed rebase may have stopped mid-way (e.g. conflicts).
                # Abort it and verify the repository is clean again, mirroring
                # the recovery behavior of the interactive-rebase operations.
                ok, detail = self._abort_rebase_safely()
                if not ok:
                    self._warn_rebase_abort_failure(detail)
                self._sync_cached_head()
                self.load_history()
                QMessageBox.critical(
                    self, "Rebase Failed",
                    f"Could not perform rebase onto {target}.\n\n"
                    f"Error: {stderr}\n\n"
                    f"The rebase was aborted and the repository restored."
                )

        self.worker.git_finished.connect(on_rebase_finished)
        _log("[thread] GitWorker.start()")
        self.worker.start()
        self.progress_dialog.exec()

    def handle_reset(self, item):
        sha = item.text().split()[0]
        if not self._check_no_unstaged_changes():
            return
        if not self._check_staged_changes():
            return
        reply = QMessageBox.question(
            self,
            "Confirm Reset Hard",
            f"Are you sure you want to <b>reset --hard</b> to commit <b>{sha}</b>?<br><br>"
            "This will discard all uncommitted changes and move your branch to this state.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            self.perform_reset(sha)
        else:
            _log(f"Cancelled reset to {sha}.")

    def perform_reset(self, sha):
        if not self._check_not_viewer_mode():
            return
        old_head = self.get_head_sha()
        _log(f"Resetting hard to {sha}...")
        self.save_undo_state()

        self.progress_dialog = ProgressDialog("Resetting", f"Resetting hard to {sha[:10]}...", self)

        self.worker = GitWorker(["git", "reset", "--hard", sha], self.repo_path)

        def on_reset_finished(success, stdout, stderr):
            if hasattr(self, 'progress_dialog'):
                self.progress_dialog.close()

            if success:
                self.load_history()
                new_head = self.get_head_sha()
                self.log_action(sha, "reset hard to", old_head, new_head)
                QMessageBox.information(self, "Success", f"Successfully reset --hard to {sha[:10]}.")
            else:
                QMessageBox.critical(self, "Reset Failed", f"Could not perform reset.\n\nError: {stderr}")

        self.worker.git_finished.connect(on_reset_finished)
        _log("[thread] GitWorker.start()")
        self.worker.start()
        self.progress_dialog.exec()

    def handle_reset_to_here(self, item):
        """Resets HEAD (git reset --mixed) to a selected commit, keeping the
        changes of the removed commits as unstaged working-tree changes."""
        index = self.list_widget.row(item)
        sha = item.text().split()[0]

        # Standard safety validations used by all history-modifying operations.
        if not self._check_not_viewer_mode():
            return
        if not self._check_head_unchanged():
            return
        if not self._check_no_unstaged_changes():
            return
        if not self._check_staged_changes():
            return

        # Edge case: the selected commit is already HEAD, nothing to remove.
        if index == 0:
            QMessageBox.information(
                self,
                "Already at HEAD",
                f"The selected commit ({sha[:8]}) is already HEAD.\n\n"
                "Nothing to reset.\n\n"
                "Tip: To unstage the HEAD commit's changes, right-click the "
                "commit below it (its parent, if any) and choose "
                "'Reset HEAD to Here'."
            )
            return

        next_item = self.list_widget.item(index - 1)
        next_short = next_item.text().split()[0][:8] if next_item else sha[:8]
        head_short = self.get_head_sha()[:8]

        # When the selected commit is HEAD^ (the parent of HEAD), only the
        # HEAD commit itself is removed, so name it directly.
        removed_part = (
            f"HEAD commit ({head_short})"
            if index == 1 else
            f"All commits after the selected commit ({next_short} .. {head_short})"
        )

        box = QMessageBox(self)
        box.setWindowTitle("Reset HEAD to Here")
        box.setText(
            f"This will move HEAD to the selected commit.\n\n"
            f"{removed_part} will be removed from the current branch, but the "
            f"changes will be preserved as unstaged changes in the working tree.\n\n"
            f"Do you want to continue?"
        )
        reset_btn = box.addButton("Yes, Reset", QMessageBox.AcceptRole)
        cancel_btn = box.addButton("Cancel", QMessageBox.RejectRole)
        box.setDefaultButton(cancel_btn)
        box.exec()

        if box.clickedButton() != reset_btn:
            _log(f"Cancelled reset HEAD to here ({sha}).")
            return

        old_head = self.get_head_sha()
        self.save_undo_state()
        _log(f"Resetting HEAD (mixed) to {sha}...")

        self.progress_dialog = ProgressDialog("Resetting", f"Resetting HEAD to {sha[:10]}...", self)
        self.worker = GitWorker(["git", "reset", "--mixed", sha], self.repo_path)

        def on_reset_here_finished(success, stdout, stderr):
            if hasattr(self, 'progress_dialog'):
                self.progress_dialog.close()

            if success:
                self.load_history()
                new_head = self.get_head_sha()
                self.log_action(sha, "reset HEAD to here (mixed)", old_head, new_head)
                QMessageBox.information(
                    self, "Success",
                    f"Successfully reset HEAD to {sha[:10]}. Changes kept as unstaged."
                )
            else:
                QMessageBox.critical(
                    self, "Reset Failed",
                    f"Could not perform reset.\n\nError: {stderr}"
                )

        self.worker.git_finished.connect(on_reset_here_finished)
        _log("[thread] GitWorker.start()")
        self.worker.start()
        self.progress_dialog.exec()

    def handle_custom_reset(self):
        dlg = RefTargetDialog(
            self.repo_path, "Reset --hard",
            "Commit to reset --hard to:",
            ok_text="Reset", exclude_current=True, parent=self)
        if dlg.exec() != QDialog.Accepted:
            return
        sha = dlg.ref
        reply = QMessageBox.question(
            self,
            "Confirm Custom Reset",
            f"Are you sure you want to <b>reset --hard</b> to <b>{sha}</b>?<br><br>"
            "This will discard all uncommitted changes and move your branch to this state.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self.perform_reset(sha)
        else:
            _log(f"Cancelled custom reset to {sha}.")
