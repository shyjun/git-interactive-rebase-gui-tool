import os
import re
import subprocess
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QMessageBox,
)
from lib.git_helpers import (
    apply_patch_file,
    create_branch,
    get_commit_files_with_status,
    get_commit_subject,
    get_full_commit_message,
    get_revert_commit_message,
    rebase_in_progress,
    resolve_ref,
)
from lib.dialogs import (
    ApplyPatchDialog,
    CreateBranchDialog,
    NewCommitMessageDialog,
    ProgressDialog,
    RefTargetDialog,
    RevertCommitDialog,
    SingleCommitViewDialog,
    TagCommitDialog,
)
from lib.app_window.help_dialog import HelpDialog
from lib.app_window.helpers import _log


class CommitOpsMixin:
    def handle_apply_patch(self):
        """Applies a patch file to the repository, optionally committing the
        changes using the patch's own commit message."""
        if not self._check_not_viewer_mode():
            return
        if not self._check_head_unchanged():
            return

        dialog = ApplyPatchDialog(parent=self)
        if dialog.exec() != QDialog.Accepted:
            return

        patch_path = dialog.patch_path
        commit_wanted = dialog.commit_wanted
        if not patch_path:
            QMessageBox.warning(self, "No patch file",
                                "Please select a patch file to apply.")
            return
        if not os.path.isfile(patch_path):
            QMessageBox.critical(self, "Patch file does not exist",
                                 f"The file '{patch_path}' does not exist.")
            return

        _log(f"[commit] Applying patch: '{patch_path}', commit={commit_wanted}")
        progress = ProgressDialog("Apply Patch", "Applying patch...", self)
        progress.show()
        QApplication.processEvents()
        try:
            ok, detail = apply_patch_file(self.repo_path, patch_path, commit_wanted)
        finally:
            progress.close()

        if not ok:
            _log(f"[commit] Patch apply FAILED: {detail}")
            QMessageBox.critical(
                self, "Apply Patch Failed",
                f"Patch could not be applied.\n\n{detail}\n\n"
                f"The repository was left unchanged."
            )
            return

        _log("[commit] Patch applied successfully")
        self.load_history()
        QMessageBox.information(
            self, "Patch Applied",
            f"Patch applied successfully.\n\n{detail}\n\n"
            f"Click 'Rescan Repo' to handle the new changes."
        )
        self.handle_rescan_repo()

    def handle_rephrase(self, item):
        """Handles the rephrase action."""
        sha = item.text().split()[0]
        if not self._check_no_unstaged_changes():
            return
        if not self._check_staged_changes():
            return
        _log(f"Preparing to rephrase {sha}...")
        try:
            current_message = get_full_commit_message(self.repo_path, sha)
            dialog = NewCommitMessageDialog(
                f"Rephrase Commit: {sha}",
                f"Edit commit message for: <b>{sha}</b>",
                current_message,
                self.current_font_size,
                self.current_font_family,
                self,
                repo_path=self.repo_path,
                show_signoff=True,
            )
            if dialog.exec() == QDialog.Accepted:
                new_message = dialog.get_message()
                signoff = dialog.get_signoff()
                if new_message != current_message or signoff:
                    self.perform_rephrase(sha, new_message, signoff=signoff)
            else:
                _log(f"Cancelled rephrase {sha}.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not fetch commit message: {str(e)}")

    def perform_rephrase(self, sha, new_message, signoff=False):
        """Executes the rephrase using unified rebase logic."""
        if not self._check_not_viewer_mode():
            return
        if not self._check_head_unchanged():
            return
        if not self._check_no_unstaged_changes():
            return
        if not self._check_staged_changes():
            return
        old_head = self.get_head_sha()
        try:
            # Current list of SHAs in UI
            current_shas = self.get_commit_shas()

            if self.run_interactive_rebase(
                current_shas,
                rephrase_map={sha: new_message},
                signoff_shas=[sha] if signoff else None,
                progress_title="Rephrasing Commit",
                progress_text=f"Rephrasing commit {sha}. Please wait...",
            ):
                self.load_history()
                new_head = self.get_head_sha()
                self.log_action(sha, "rephrased", old_head, new_head)
                QMessageBox.information(self, "Success", f"Commit {sha} rephrased successfully.")
                return

            self.load_history()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An error occurred while rephrasing: {str(e)}")
            self.load_history()

    def handle_revert_commit(self, item):
        """Handles the 'Revert this commit' context menu action."""
        sha = item.text().split()[0]
        if not self._check_no_unstaged_changes():
            return
        if not self._check_staged_changes():
            return
        _log(f"[commit] Preparing to revert {sha[:10]}...")
        try:
            default_message = get_revert_commit_message(self.repo_path, sha)
            dialog = RevertCommitDialog(sha, default_message, self.current_font_size, self.current_font_family, self)
            if dialog.exec() == QDialog.Accepted:
                revert_message = dialog.get_message()
                self.perform_revert_commit(sha, revert_message)
            else:
                _log(f"[commit] Cancelled revert {sha[:10]}.")
        except Exception as e:
            _log(f"[commit] Revert prepare FAILED: {e}")
            QMessageBox.critical(self, "Error", f"Could not prepare revert: {str(e)}")

    def perform_revert_commit(self, sha, revert_message):
        """Executes git revert --no-commit then commits with the edited message."""
        if not self._check_not_viewer_mode():
            return
        if not self._check_head_unchanged():
            return
        if not self._check_no_unstaged_changes():
            return
        if not self._check_staged_changes():
            return
        self.save_undo_state()
        old_head = self.get_head_sha()
        progress = ProgressDialog("Reverting Commit", f"Reverting {sha}...", self)
        progress.show()
        QApplication.processEvents()
        try:
            # Revert without auto-committing so we can supply our own message
            subprocess.run(
                ["git", "revert", "--no-commit", sha],
                cwd=self.repo_path, check=True, capture_output=True, text=True
            )
            # Commit with the (possibly edited) revert message
            progress.label.setText("Committing revert...")
            QApplication.processEvents()
            subprocess.run(
                ["git", "commit", "-m", revert_message],
                cwd=self.repo_path, check=True, capture_output=True, text=True
            )
            progress.close()
            self.load_history()
            new_head = self.get_head_sha()
            self.log_action(sha, "reverted", old_head, new_head)
            QMessageBox.information(self, "Success", f"Commit {sha} reverted successfully.")
        except subprocess.CalledProcessError as e:
            progress.close()
            # Abort any lingering revert state so the repo stays clean
            subprocess.run(["git", "revert", "--abort"], cwd=self.repo_path, capture_output=True)
            QMessageBox.critical(self, "Revert Failed",
                                 f"Could not revert commit {sha}.\n\nError: {e.stderr}")
            self.load_history()

    def handle_copy_sha(self, item):
        sha = item.text().split()[0]
        _log(f"Copying SHA {sha} to clipboard...")
        QApplication.clipboard().setText(sha)
        QMessageBox.information(self, "Copied", f"Copied {sha} to clipboard.")

    def handle_copy_message(self, item):
        sha = item.text().split()[0]
        _log(f"Copying message of {sha} to clipboard...")
        try:
            msg = get_full_commit_message(self.repo_path, sha)
            QApplication.clipboard().setText(msg)
            QMessageBox.information(self, "Copied", f"Copied commit message of {sha} to clipboard.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not fetch message: {str(e)}")

    def handle_copy_sha_and_message(self, item):
        sha = item.text().split()[0]
        _log(f"Copying SHA and message of {sha} to clipboard...")
        try:
            msg = get_full_commit_message(self.repo_path, sha)
            combined = f"{sha} {msg}"
            QApplication.clipboard().setText(combined)
            QMessageBox.information(self, "Copied", f"Copied SHA and commit message of {sha} to clipboard.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not fetch message: {str(e)}")

    def _open_viewer(self, dialog):
        """Shows a read-only viewer dialog non-modally so the main window stays usable while it is open."""
        # Turn the Dialog into a normal Window so the window manager doesn't
        # keep it permanently above the main window (transient-dialog behavior).
        flags = (dialog.windowFlags() & ~Qt.Dialog) | Qt.Window
        dialog.setWindowFlags(flags)
        self.viewer_windows.append(dialog)
        dialog.finished.connect(lambda: self._discard_viewer(dialog))
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _discard_viewer(self, dialog):
        try:
            self.viewer_windows.remove(dialog)
        except ValueError:
            pass

    def view_commit(self, item):
        """Helper to open the tabbed diff viewer for a commit item.
        The commit is from the current list/branch, so edit operations are allowed."""
        if not item:
            return
        sha = item.text().split()[0]
        _log(f"[commit] Viewing commit: {sha[:10]}")
        try:
            dialog = SingleCommitViewDialog(self.repo_path, sha, self.current_font_size, self.current_font_family, self, editable=True)
            self._open_viewer(dialog)
        except Exception as e:
            _log(f"[commit] View commit FAILED: {e}")
            QMessageBox.critical(self, "Error", f"Could not fetch commit diff: {str(e)}")

    def handle_create_patch(self, item):
        """Saves the selected commit as a format-patch file chosen by the user.
        The patch carries the commit's own message, so it can be re-applied via
        Repo → Apply Patch… (including as a commit)."""
        if not item:
            return
        sha = item.text().split()[0]
        _log(f"[commit] Creating patch for {sha[:10]}")
        subject = get_commit_subject(self.repo_path, sha) or ""
        slug = re.sub(r'[^A-Za-z0-9._-]+', '-', subject).strip('-').lower()[:40]
        default_name = f"{sha[:8]}-{slug}.patch" if slug else f"{sha[:8]}.patch"
        save_path, _ = QFileDialog.getSaveFileName(
            self, "Create Patch", default_name,
            "Patch files (*.patch);;All files (*)")
        if not save_path:
            _log("[commit] Patch creation cancelled")
            return

        try:
            result = subprocess.run(
                ["git", "format-patch", "-1", sha, "--stdout"],
                cwd=self.repo_path, capture_output=True, check=True,
                text=True, encoding='utf-8', errors='replace')
        except subprocess.CalledProcessError as e:
            QMessageBox.critical(
                self, "Create Patch Failed",
                f"Could not create a patch for commit {sha[:8]}.\n\n"
                f"{e.stderr or str(e)}")
            return
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not create patch: {str(e)}")
            return

        try:
            with open(save_path, 'w', encoding='utf-8') as f:
                f.write(result.stdout)
        except OSError as e:
            QMessageBox.critical(self, "Create Patch Failed",
                                 f"Could not write patch file:\n{e}")
            return

        QMessageBox.information(
            self, "Patch Created",
            f"Patch saved to:\n{save_path}\n\n"
            f"It can be re-applied via Repo → Apply Patch….")

    def handle_tag_commit(self, item):
        """Opens a dialog to create a git tag (lightweight or annotated) on the selected commit."""
        if not item:
            return
        sha = item.text().split()[0]
        _log(f"[commit] Tagging commit: {sha[:10]}")
        dlg = TagCommitDialog(sha, self)
        if dlg.exec() != QDialog.Accepted:
            _log("[commit] Tag creation cancelled")
            return
        tag_name = dlg.tag_name
        if not tag_name:
            QMessageBox.warning(self, "Tag", "Tag name cannot be empty.")
            return
        cmd = ["git", "tag"]
        if dlg.annotated:
            msg = dlg.message
            if not msg:
                QMessageBox.warning(self, "Tag", "Annotation message cannot be empty.")
                return
            cmd += ["-a", tag_name, "-m", msg]
        else:
            cmd.append(tag_name)
        cmd.append(sha)
        try:
            subprocess.run(cmd, cwd=self.repo_path, capture_output=True, check=True,
                           text=True, encoding='utf-8', errors='replace')
        except subprocess.CalledProcessError as e:
            QMessageBox.critical(self, "Tag Failed",
                                 f"Could not create tag '{tag_name}' on {sha[:8]}.\n\n"
                                 f"{e.stderr or str(e)}")
            return
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not create tag: {str(e)}")
            return
        QMessageBox.information(self, "Tag Created",
                                f"Tag '{tag_name}' created on commit {sha[:8]}.")
        self.load_history()

    def handle_create_branch_at_commit(self, item):
        """Creates a local branch at the selected commit without checking it out."""
        if not item:
            return
        if not self._check_not_viewer_mode():
            return
        if rebase_in_progress(self.repo_path):
            QMessageBox.warning(
                self, "Create Branch",
                "Cannot create a branch while a rebase is in progress.")
            return
        sha = item.text().split()[0]
        subject = get_commit_subject(self.repo_path, sha) or ""
        dlg = CreateBranchDialog(self.repo_path, sha, subject, self)
        if dlg.exec() != QDialog.Accepted:
            _log("[commit] Create branch cancelled")
            return
        branch_name = dlg.branch_name
        ok, error = create_branch(self.repo_path, branch_name, sha)
        if not ok:
            QMessageBox.critical(
                self, "Create Branch Failed",
                f"Could not create branch '{branch_name}' at commit "
                f"{sha[:8]}.\n\n{error}")
            return
        _log(f"[commit] Created branch '{branch_name}' at {sha[:10]}")
        QMessageBox.information(
            self, "Branch Created",
            f"Branch '{branch_name}' created at commit {sha[:8]}.")
        self.load_history()

    def handle_view_commit_by_sha(self):
        """Opens the file-wise view of any commit selected in the ref picker.
        The picker validates the SHA/ref exists before it can be accepted."""
        dlg = RefTargetDialog(
            self.repo_path, "View a Commit",
            "Commit SHA or ref to view:",
            ok_text="View", exclude_current=False, parent=self)
        if dlg.exec() != QDialog.Accepted:
            return
        ref = dlg.ref
        sha = resolve_ref(self.repo_path, ref)
        if not sha:
            QMessageBox.critical(self, "Commit not found", f"'{ref}' is not a valid SHA or ref in this repository.")
            return
        _log(f"[commit] Viewing commit by SHA: {ref} → {sha[:10]}")
        try:
            files = get_commit_files_with_status(self.repo_path, sha)
            if not files:
                QMessageBox.information(self, "No Files", f"Commit {sha[:10]} has no file changes to view.")
                return
            dialog = SingleCommitViewDialog(self.repo_path, sha, self.current_font_size, self.current_font_family, self)
            self._open_viewer(dialog)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not open file-wise view: {str(e)}")

    def toggle_mark_commit(self, item):
        sha = item.text().split()[0]

        if sha in self.marked_shas:
            self.marked_shas.remove(sha)
        else:
            self.marked_shas.add(sha)

        # Repaint to immediately apply the delegate's background fill
        self.list_widget.viewport().update()

    def _show_help_dialog(self):
        """Opens the Help dialog."""
        dialog = HelpDialog(self)
        dialog.exec()
