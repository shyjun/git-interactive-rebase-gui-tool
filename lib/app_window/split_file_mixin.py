import os
import subprocess
import tempfile
import time
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QLabel,
    QMessageBox,
)
from lib.git_helpers import (
    get_commit_files,
    get_file_diff_only_in_commit,
    get_full_commit_message,
)
from lib.dialogs import (
    AggressiveRemoveConfirmationDialog,
    ConfirmDropFileDialog,
    ConfirmMoveFileDialog,
    ConfirmRemoveFileOnwardsDialog,
    ConfirmRenameFileOnwardsDialog,
    DropFileFromCommitDialog,
    ProgressDialog,
    SplitCommitDialog,
)
from lib.app_window.workers import SplitWorker
from lib.app_window.helpers import (
    _log,
    _safe_unlink,
    _script_command,
)


class SplitFileMixin:
    """Split a single file out of / drop from / remove from a commit."""

    def handle_split_commit(self, item):
        """Opens SplitCommitDialog to allow moving file(s) out of a commit."""
        sha = item.text().split()[0]
        if not self._check_no_unstaged_changes():
            return
        if not self._check_staged_changes():
            return
        try:
            files = get_commit_files(self.repo_path, sha)
            if not files:
                QMessageBox.information(self, "No Files", f"Commit {sha} has no file changes to split.")
                return
            if len(files) == 1:
                QMessageBox.warning(self, "Warning", "This commit has changes only in 1 file.")
                return

            dialog = SplitCommitDialog(self.repo_path, sha, files, self.current_font_size, self.current_font_family, self)
            if dialog.exec() == QDialog.Accepted:
                selected_files = dialog.get_selected_files()
                if selected_files:
                    self.perform_move_file_out(sha, selected_files)
            else:
                _log(f"Cancelled split/move file from {sha}.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not open split dialog: {str(e)}")

    def perform_move_file_out(self, sha, filepaths):
        """
        Moves file(s) changes out of a commit into a new commit after it.
        filepaths: list of file paths to move out.
        """
        if not self._check_not_viewer_mode():
            return
        if not self._check_head_unchanged():
            return
        if not self._check_no_unstaged_changes():
            return
        if not self._check_staged_changes():
            return
        old_head = self.get_head_sha()
        self.save_undo_state()
        action_path = None
        editor_script = None
        try:
            all_files = get_commit_files(self.repo_path, sha)
            other_files = [f for f in all_files if f not in filepaths]
            short_sha = sha[:8]

            if not other_files:
                file_list_str = ", ".join(filepaths) if len(filepaths) <= 3 else f"{len(filepaths)} files"
                QMessageBox.information(self, "Info",
                    f"All changes in this commit are in the selected {file_list_str}. Nothing to split.")
                return

            # Show confirmation dialog with combined diff of selected files
            try:
                parts = []
                for fp in filepaths:
                    d = get_file_diff_only_in_commit(self.repo_path, sha, fp).rstrip("\n")
                    if d:
                        parts.append(d)
                diff_text = "\n\n".join(parts) + ("\n" if parts else "")
            except Exception:
                diff_text = "Could not load diff for selected files."

            if len(filepaths) == 1:
                confirm_title = f"Confirm Move File Out: {sha}"
                confirm_label = f"Move <b>{filepaths[0]}</b> out of commit <b>{sha}</b>?"
            else:
                file_list = "\n".join(f"  {f}" for f in filepaths)
                confirm_title = f"Confirm Move Files Out: {sha}"
                confirm_label = (f"Move <b>{len(filepaths)} files</b> out of commit <b>{sha}</b>?\n\n"
                                 f"<pre>{file_list}</pre>")

            from lib.dialogs.diff_viewer_dialog import DiffViewerDialog
            confirm_dialog = DiffViewerDialog(confirm_title, sha, diff_text,
                                              self.current_font_size, self.current_font_family, self)
            # Insert label at the top of the content area (inside the splitter)
            label = QLabel(confirm_label)
            label.setTextFormat(Qt.RichText)
            label.setWordWrap(True)
            confirm_dialog.layout.insertWidget(0, label)
            if confirm_dialog.exec() != QDialog.Accepted:
                return

            original_msg = get_full_commit_message(self.repo_path, sha)
            if len(filepaths) == 1:
                new_msg = f"Changes of {filepaths[0]} moved out of {short_sha}\n\n{original_msg}"
            else:
                file_list = "\n".join(f"  {fp}" for fp in filepaths)
                new_msg = f"Changes of {len(filepaths)} files moved out of {short_sha}\n\n{file_list}\n\n{original_msg}"

            # Write filepaths to a temp file for the action script
            fp_fd, fp_path = tempfile.mkstemp(prefix='git_split_files_', text=True)
            with os.fdopen(fp_fd, 'w', encoding='utf-8') as f:
                for fp in filepaths:
                    f.write(fp + '\n')

            # Action script content — reads filepaths from temp file
            action_script_content = f"""#!/usr/bin/env python3
import subprocess
import os
import tempfile
import sys

sha = {repr(sha)}
fp_path = {repr(fp_path)}
new_msg = {repr(new_msg)}

with open(fp_path, 'r') as f:
    filepaths = [line.strip() for line in f if line.strip()]

is_root = subprocess.run(
    ['git', 'rev-parse', '--verify', '--quiet', 'HEAD^'],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
).returncode != 0

if is_root:
    # Root commit has no parent to reset to: unstage target files while keeping
    # worktree files intact, then amend the root commit in place.
    for fp in filepaths:
        subprocess.check_call(['git', 'rm', '--cached', '--ignore-unmatch', '--', fp])
    subprocess.check_call(['git', 'commit', '--amend', '--allow-empty', '-C', sha])
else:
    # 1. Soft-reset to unstage the commit
    subprocess.check_call(['git', 'reset', '--soft', 'HEAD~1'])
    # 2. Un-stage all target files from the index
    for fp in filepaths:
        subprocess.check_call(['git', 'reset', 'HEAD', '--', fp])
    # 3. Re-commit the remaining files with the original commit message
    subprocess.check_call(['git', 'commit', '-C', sha])
# 4. Stage all target files
for fp in filepaths:
    subprocess.check_call(['git', 'add', '--all', '--', fp])
# 5. Commit the target files with the new descriptive message
msg_fd, msg_path = tempfile.mkstemp(prefix='git_msg_', text=True)
with os.fdopen(msg_fd, 'w', encoding='utf-8') as f:
    f.write(new_msg)
try:
    subprocess.check_call(['git', 'commit', '-F', msg_path])
finally:
    try:
        os.unlink(msg_path)
    except:
        pass
"""
            action_fd, action_path = tempfile.mkstemp(prefix='git_split_action_', suffix='.py', text=True)
            with os.fdopen(action_fd, 'w', encoding='utf-8') as f:
                f.write(action_script_content)

            single_exec = f"exec {_script_command(action_path)}"

            current_shas = self.get_commit_shas()

            with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.py') as f:
                f.write("#!/usr/bin/env python3\n")
                f.write("import sys\n")
                f.write(f"target_sha = {repr(sha)}\n")
                f.write(f"single_exec = {repr(single_exec)}\n")
                f.write("todo_path = sys.argv[1]\n")
                f.write("with open(todo_path, 'r') as tf:\n")
                f.write("    lines = tf.readlines()\n")
                f.write("output = []\n")
                f.write("for line in lines:\n")
                f.write("    output.append(line)\n")
                f.write("    stripped = line.strip()\n")
                f.write("    if not stripped.startswith('#') and len(stripped.split()) >= 2:\n")
                f.write("        todo_sha = stripped.split()[1]\n")
                f.write("        if todo_sha.startswith(target_sha) or target_sha.startswith(todo_sha):\n")
                f.write("            output.append(single_exec + '\\n')\n")
                f.write("with open(todo_path, 'w') as tf:\n")
                f.write("    tf.writelines(output)\n")
                editor_script = f.name


            sha_idx = current_shas.index(sha) if sha in current_shas else -1
            if sha_idx == len(current_shas) - 1:
                has_parent = False
                try:
                    subprocess.run(["git", "rev-parse", f"{sha}^"],
                                   cwd=self.repo_path, check=True, capture_output=True)
                    has_parent = True
                except Exception:
                    pass
                upstream = f"{sha}^" if has_parent else "--root"
            else:
                upstream = current_shas[sha_idx + 1]

            parent_sha = current_shas[sha_idx + 1] if sha_idx + 1 < len(current_shas) else None

            env = os.environ.copy()
            env["GIT_SEQUENCE_EDITOR"] = _script_command(editor_script)
            env["GIT_EDITOR"] = "true"

            if upstream == "--root":
                cmd = ["git", "rebase", "-i", "--root"]
            else:
                cmd = ["git", "rebase", "-i", upstream]

            if len(filepaths) == 1:
                progress_msg = f"Moving '{filepaths[0]}' out of commit {short_sha}..."
            else:
                progress_msg = f"Moving {len(filepaths)} files out of commit {short_sha}..."
            progress = ProgressDialog("Moving Files Out", progress_msg, self)
            self.split_worker = SplitWorker(cmd, self.repo_path, env)

            def on_split_finished(returncode, stdout, stderr):
                try:
                    if progress.isVisible():
                        progress.close()
                    try:
                        os.unlink(editor_script)
                        os.unlink(action_path)
                        os.unlink(fp_path)
                    except Exception:
                        pass

                    if returncode == 0:
                        self.load_history()
                        if parent_sha:
                            for i in range(self.list_widget.count()):
                                if self.list_widget.item(i).text().split()[0] == parent_sha:
                                    self.list_widget.setCurrentRow(max(0, i - 1))
                                    break
                        else:
                            self.list_widget.setCurrentRow(self.list_widget.count() - 1)
                        new_head = self.get_head_sha()
                        _log(f"[DBG-MOVE-FINISHED] HEAD before={old_head}, HEAD after={new_head}")
                        if len(filepaths) == 1:
                            self.log_action(sha, f"moved {filepaths[0]} out of", old_head, new_head)
                            QMessageBox.information(self, "Success",
                                f"File '{filepaths[0]}' has been moved out of commit {short_sha}.")
                        else:
                            self.log_action(sha, f"moved {len(filepaths)} files out of", old_head, new_head)
                            QMessageBox.information(self, "Success",
                                f"{len(filepaths)} files have been moved out of commit {short_sha}.")
                    else:
                        ok, detail = self._abort_rebase_safely()
                        if not ok:
                            self._warn_rebase_abort_failure(detail)
                        QMessageBox.critical(self, "Split Failed",
                            f"The split operation failed and has been aborted.\n\n"
                            f"Error: {stderr}")
                except Exception as e:
                    QMessageBox.critical(self, "Error", f"An error occurred during split: {str(e)}")

            self.split_worker.split_finished.connect(on_split_finished)
            _log("[thread] split_file split_worker.start()")
            self.split_worker.start()
            progress.exec()
        except Exception as e:
            _safe_unlink(editor_script, action_path)
            QMessageBox.critical(self, "Error", f"An error occurred during split: {str(e)}")
            self.load_history()

    def handle_split_drop_file(self, item):
        """Opens DropFileFromCommitDialog to allow dropping a file from a commit."""
        sha = item.text().split()[0]
        if not self._check_no_unstaged_changes():
            return
        if not self._check_staged_changes():
            return
        try:
            files = get_commit_files(self.repo_path, sha)
            if not files:
                QMessageBox.information(self, "No Files", f"Commit {sha} has no file changes to drop.")
                return
            if len(files) == 1:
                QMessageBox.warning(self, "Warning", "This commit has changes only in 1 file.")
                return

            dialog = DropFileFromCommitDialog(self.repo_path, sha, files, self.current_font_size, self.current_font_family, self)
            if dialog.exec() == QDialog.Accepted:
                selected_files = dialog.get_selected_files()
                if selected_files:
                    self.perform_drop_file_from_commit(sha, selected_files)
            else:
                _log(f"Cancelled drop file from {sha}.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not open drop file dialog: {str(e)}")

    def perform_drop_file_from_commit(self, sha, filepaths):
        """
        Drops file changes from a commit without moving them to a new one.
        filepaths can be a single filepath string or a list of filepath strings.
        """
        if not self._check_not_viewer_mode():
            return
        if not self._check_head_unchanged():
            return
        if not self._check_no_unstaged_changes():
            return
        if not self._check_staged_changes():
            return
        old_head = self.get_head_sha()
        self.save_undo_state()
        action_path = None
        editor_script = None
        try:
            if isinstance(filepaths, str):
                filepaths = [filepaths]
            all_files = get_commit_files(self.repo_path, sha)
            other_files = [f for f in all_files if f not in filepaths]
            short_sha = sha[:8]

            if not other_files:
                QMessageBox.information(self, "Info",
                    "All modified files in this commit are selected for dropping. "
                    "Dropping them means dropping the commit completely. Use Drop action instead.")
                return

            if len(filepaths) == 1:
                filepath = filepaths[0]
                try:
                    diff_text = get_file_diff_only_in_commit(self.repo_path, sha, filepath)
                except Exception:
                    diff_text = "Could not load diff for this file."
                confirm_dialog = ConfirmDropFileDialog(sha, filepath, diff_text, self.current_font_size, self.current_font_family, self)
                if confirm_dialog.exec() != QDialog.Accepted:
                    return
            else:
                file_list = "\n".join(f"  {f}" for f in filepaths)
                reply = QMessageBox.warning(
                    self, "Drop File Changes",
                    f"Drop changes for {len(filepaths)} files from commit {short_sha}?\n\n"
                    f"{file_list}",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
                if reply != QMessageBox.Yes:
                    return

            filepaths_repr = repr(filepaths)
            action_script_content = f"""#!/usr/bin/env python3
import subprocess
import sys

sha = {repr(sha)}
filepaths = {filepaths_repr}

is_root = subprocess.run(
    ['git', 'rev-parse', '--verify', '--quiet', 'HEAD^'],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
).returncode != 0

if is_root:
    # Root commit has no parent to reset to: unstage target files and amend root in place.
    for fp in filepaths:
        subprocess.check_call(['git', 'rm', '--cached', '--ignore-unmatch', '--', fp])
    subprocess.check_call(['git', 'commit', '--amend', '--allow-empty', '-C', sha])
else:
    # 1. Soft-reset to unstage the commit
    subprocess.check_call(['git', 'reset', '--soft', 'HEAD~1'])
    # 2. Un-stage the target files from the index so they won't be committed
    for fp in filepaths:
        subprocess.check_call(['git', 'reset', 'HEAD', '--', fp])
    # 3. Commit the remaining files with the original commit message
    subprocess.check_call(['git', 'commit', '-C', sha])
# 4. Discard the unstaged changes to drop them
subprocess.check_call(['git', 'reset', '--hard', 'HEAD'])
# 5. Clean untracked files (in case the dropped change was a new file)
for fp in filepaths:
    subprocess.check_call(['git', 'clean', '-fd', '--', fp])
"""
            import tempfile
            import os
            import stat
            action_fd, action_path = tempfile.mkstemp(prefix='git_drop_action_', suffix='.py', text=True)
            with os.fdopen(action_fd, 'w', encoding='utf-8') as f:
                f.write(action_script_content)

            single_exec = f"exec {_script_command(action_path)}"

            current_shas = self.get_commit_shas()

            with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.py') as f:
                f.write("#!/usr/bin/env python3\n")
                f.write("import sys\n")
                f.write(f"target_sha = {repr(sha)}\n")
                f.write(f"single_exec = {repr(single_exec)}\n")
                f.write("todo_path = sys.argv[1]\n")
                f.write("with open(todo_path, 'r') as tf:\n")
                f.write("    lines = tf.readlines()\n")
                f.write("output = []\n")
                f.write("matched = False\n")
                f.write("for line in lines:\n")
                f.write("    output.append(line)\n")
                f.write("    stripped = line.strip()\n")
                f.write("    if not stripped.startswith('#') and len(stripped.split()) >= 2:\n")
                f.write("        todo_sha = stripped.split()[1]\n")
                f.write("        if todo_sha.startswith(target_sha) or target_sha.startswith(todo_sha):\n")
                f.write("            output.append(single_exec + '\\n')\n")
                f.write("            matched = True\n")
                f.write("print(f'[DBG-SEQ-EDITOR-DROP] target_sha={target_sha} matched={matched}', flush=True)\n")
                f.write("with open(todo_path, 'w') as tf:\n")
                f.write("    tf.writelines(output)\n")
                editor_script = f.name


            sha_idx = current_shas.index(sha) if sha in current_shas else -1
            if sha_idx == len(current_shas) - 1:
                has_parent = False
                try:
                    subprocess.run(["git", "rev-parse", f"{sha}^"],
                                   cwd=self.repo_path, check=True, capture_output=True)
                    has_parent = True
                except Exception:
                    pass
                upstream = f"{sha}^" if has_parent else "--root"
            else:
                upstream = current_shas[sha_idx + 1]

            parent_sha = current_shas[sha_idx + 1] if sha_idx + 1 < len(current_shas) else None

            env = os.environ.copy()
            env["GIT_SEQUENCE_EDITOR"] = _script_command(editor_script)
            env["GIT_EDITOR"] = "true"

            if upstream == "--root":
                cmd = ["git", "rebase", "-i", "--root"]
            else:
                cmd = ["git", "rebase", "-i", upstream]

            result = subprocess.run(cmd, cwd=self.repo_path, env=env,
                                    capture_output=True, text=True)

            try:
                os.unlink(editor_script)
                os.unlink(action_path)
            except:
                pass

            if result.returncode == 0:
                self.load_history()
                new_head = self.get_head_sha()
                if len(filepaths) == 1:
                    self.log_action(sha, f"dropped {filepaths[0]} from", old_head, new_head)
                    QMessageBox.information(self, "Success",
                        f"File '{filepaths[0]}' changes have been dropped from commit {short_sha}.")
                else:
                    self.log_action(sha, f"dropped {len(filepaths)} files from", old_head, new_head)
                    file_list = "\n".join(f"  {f}" for f in filepaths)
                    QMessageBox.information(self, "Success",
                        f"Changes for {len(filepaths)} files have been dropped from commit {short_sha}:\n\n{file_list}")
                if parent_sha:
                    for i in range(self.list_widget.count()):
                        item = self.list_widget.item(i)
                        if item and item.data(Qt.UserRole + 9) != "load_more" and item.text().split()[0] == parent_sha:
                            self.list_widget.setCurrentRow(max(0, i - 1))
                            break
                else:
                    self.list_widget.setCurrentRow(self.get_commit_count() - 1)
            else:
                ok, detail = self._abort_rebase_safely()
                if not ok:
                    self._warn_rebase_abort_failure(detail)
                QMessageBox.critical(self, "Drop Failed",
                    f"The drop operation failed and has been aborted.\n\n"
                    f"Error: {result.stderr}")
        except Exception as e:
            _safe_unlink(editor_script, action_path)
            QMessageBox.critical(self, "Error", f"An error occurred during drop: {str(e)}")
        finally:
            self.load_history()

    def perform_remove_file_from_commit_onwards(self, sha, filepath):
        """
        Removes a file from the selected commit and ensures it stays removed
        in all subsequent commits. Useful for cleaning accidentally committed files.
        """
        if not self._check_not_viewer_mode():
            return
        if not self._check_head_unchanged():
            return
        if not self._check_no_unstaged_changes():
            return
        if not self._check_staged_changes():
            return
        _log(f"Remove file onwards: starting for file='{filepath}' commit={sha}")
        old_head = self.get_head_sha()
        _log(f"Remove file onwards: starting SHA={self.commit_sha}, selected commit={sha}, HEAD before={old_head}")
        self.save_undo_state()
        action_path = None
        editor_script = None
        deletion_path = None
        try:
            short_sha = sha[:8]

            current_shas = self.get_commit_shas()
            sha_idx = current_shas.index(sha) if sha in current_shas else -1

            commits_to_drop = []
            if sha_idx >= 0:
                # Items before sha_idx are newer commits (since list is newest-first)
                # This naturally processes commits chronologically backward (newest to oldest)
                for i in range(sha_idx + 1):
                    c_sha = current_shas[i]
                    try:
                        c_files = get_commit_files(self.repo_path, c_sha)
                        if filepath in c_files:
                            c_msg = get_full_commit_message(self.repo_path, c_sha)
                            will_be_empty = (len(c_files) == 1)
                            commits_to_drop.append((c_sha, c_msg, will_be_empty))
                    except Exception:
                        pass
            else:
                QMessageBox.warning(self, "Error", "Commit not found in list.")
                return

            later_modifications_detected = len(commits_to_drop) > 1
            has_empty_commits = any(w for _, _, w in commits_to_drop)

            # Show file diff for context
            try:
                diff_text = get_file_diff_only_in_commit(self.repo_path, sha, filepath)
            except Exception:
                diff_text = "Could not load diff for this file."

            confirm_dialog = ConfirmRemoveFileOnwardsDialog(
                sha, filepath, diff_text,
                later_modifications_detected=later_modifications_detected,
                font_size=self.current_font_size, font_family=self.current_font_family, parent=self
            )
            if confirm_dialog.exec() != QDialog.Accepted:
                return

            drop_empty_commits = False

            if later_modifications_detected:
                future_commits = [(s, m) for s, m, _ in commits_to_drop if s != sha]
                agg_dialog = AggressiveRemoveConfirmationDialog(
                    filepath, future_commits, has_empty_commits=has_empty_commits, font_size=self.current_font_size, font_family=self.current_font_family, parent=self
                )
                if agg_dialog.exec() != QDialog.Accepted:
                    return
                drop_empty_commits = agg_dialog.drop_empty_checkbox.isChecked() if has_empty_commits else False

            progress = ProgressDialog(
                f"Removing {filepath}",
                "Preparing history rewrite...",
                self
            )
            progress.show()
            for _ in range(5):
                QApplication.processEvents()
                time.sleep(0.02)

            empty_commits_dropped_count = 0

            import tempfile
            import os

            # commits_to_drop is newest-first; selected commit is LAST (oldest target)
            target_shas = [drop_sha for drop_sha, _, _ in commits_to_drop]
            should_drop_map = {}
            for drop_sha, _, will_be_empty in commits_to_drop:
                should_drop_map[drop_sha] = drop_empty_commits and will_be_empty
                if should_drop_map[drop_sha]:
                    empty_commits_dropped_count += 1

            # Upstream: parent of the selected (oldest) commit
            has_parent = False
            try:
                subprocess.run(["git", "rev-parse", f"{sha}^"], cwd=self.repo_path, check=True, capture_output=True)
                has_parent = True
            except:
                pass
            upstream = f"{sha}^" if has_parent else "--root"

            # Exec script: cherry-picks a commit, then removes the file from it
            action_script_content = f"""#!/usr/bin/env python3
import subprocess
import sys
import os
import tempfile

filepath = {repr(filepath)}
target_sha = sys.argv[1] if len(sys.argv) > 1 else None

try:
    if target_sha:
        subprocess.run(
            ['git', 'cherry-pick', '--no-commit', '--strategy-option=ours', target_sha],
            capture_output=True, text=True)

    original_msg = subprocess.check_output(
        ['git', 'log', '-1', '--format=%B', target_sha or 'HEAD']).decode('utf-8')

    subprocess.run(['git', 'rm', '-f', '--ignore-unmatch', '--', filepath], capture_output=True)
    subprocess.run(['git', 'add', '-A'], capture_output=True)

    msg_fd, msg_path = tempfile.mkstemp(prefix='git_msg_', text=True)
    with os.fdopen(msg_fd, 'w', encoding='utf-8') as f:
        f.write(original_msg)
    try:
        subprocess.check_call(['git', 'commit', '--allow-empty', '-F', msg_path])
    finally:
        try:
            os.unlink(msg_path)
        except:
            pass
except Exception as e:
    _log("FAILED to replace commit:", e)
    sys.exit(1)
"""
            action_fd, action_path = tempfile.mkstemp(prefix='git_remove_action_', suffix='.py', text=True)
            with os.fdopen(action_fd, 'w', encoding='utf-8') as f:
                f.write(action_script_content)
            single_exec = f"exec {_script_command(action_path)}"

            # Deletion exec script: actually removes the file from the tree
            deletion_script_content = f"""#!/usr/bin/env python3
import subprocess
import sys

filepath = {repr(filepath)}

try:
    result = subprocess.run(['git', 'rm', '-f', '--', filepath], capture_output=True, text=True)
    if result.returncode != 0:
        subprocess.run(['git', 'rm', '-f', '--ignore-unmatch', '--', filepath], capture_output=True)
    subprocess.check_call(['git', 'commit', '-m', 'Remove {filepath}'])
except Exception as e:
    _log("FAILED to create deletion commit:", e)
    sys.exit(1)
"""
            deletion_fd, deletion_path = tempfile.mkstemp(prefix='git_delete_commit_', suffix='.py', text=True)
            with os.fdopen(deletion_fd, 'w', encoding='utf-8') as f:
                f.write(deletion_script_content)
            deletion_exec = f"exec {_script_command(deletion_path)}"

            # Editor script: keep pick for selected, replace others with exec, insert deletion after selected
            with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.py') as f:
                f.write("#!/usr/bin/env python3\n")
                f.write("import sys\n")
                f.write(f"target_shas = {repr(target_shas)}\n")
                f.write(f"should_drop_map = {repr(should_drop_map)}\n")
                f.write(f"selected_sha = {repr(sha)}\n")
                f.write(f"single_exec = {repr(single_exec)}\n")
                f.write(f"deletion_exec = {repr(deletion_exec)}\n")
                f.write("todo_path = sys.argv[1]\n")
                f.write("with open(todo_path, 'r') as tf:\n")
                f.write("    lines = tf.readlines()\n")
                f.write("output = []\n")
                f.write("deletion_inserted = False\n")
                f.write("for line in lines:\n")
                f.write("    stripped = line.strip()\n")
                f.write("    is_target = False\n")
                f.write("    matched_sha = None\n")
                f.write("    if not stripped.startswith('#') and len(stripped.split()) >= 2:\n")
                f.write("        todo_sha = stripped.split()[1]\n")
                f.write("        for ts in target_shas:\n")
                f.write("            if todo_sha.startswith(ts) or ts.startswith(todo_sha):\n")
                f.write("                is_target = True\n")
                f.write("                matched_sha = ts\n")
                f.write("                break\n")
                f.write("    if is_target and should_drop_map.get(matched_sha, False):\n")
                f.write("        continue\n")
                f.write("    if is_target and matched_sha:\n")
                f.write("        if matched_sha == selected_sha:\n")
                f.write("            output.append(line)\n")
                f.write("            output.append(deletion_exec + '\\n')\n")
                f.write("            deletion_inserted = True\n")
                f.write("        else:\n")
                f.write("            output.append(single_exec + ' ' + matched_sha + '\\n')\n")
                f.write("    else:\n")
                f.write("        output.append(line)\n")
                f.write("with open(todo_path, 'w') as tf:\n")
                f.write("    tf.writelines(output)\n")
                editor_script = f.name

            env = os.environ.copy()
            env["GIT_SEQUENCE_EDITOR"] = _script_command(editor_script)
            env["GIT_EDITOR"] = "true"

            cmd = ["git", "rebase", "-i", upstream] if upstream != "--root" else ["git", "rebase", "-i", "--root"]
            result = subprocess.run(cmd, cwd=self.repo_path, env=env, capture_output=True, text=True)

            try:
                os.unlink(editor_script)
                os.unlink(action_path)
                os.unlink(deletion_path)
            except:
                pass

            if result.returncode != 0:
                ok, detail = self._abort_rebase_safely()
                if not ok:
                    self._warn_rebase_abort_failure(detail)
                progress.close()
                QMessageBox.critical(self, "Failed", f"Failed while processing {sha[:8]}. Aborted.\n\n{result.stderr}")
                self.load_history()
                return

            progress.close()
            self.load_history()
            new_head = self.get_head_sha()
            self.log_action(sha, f"removed {filepath} onwards completely", old_head, new_head)

            success_msg = f"File '{filepath}' has been perfectly removed from history from {short_sha} onwards."
            if empty_commits_dropped_count > 0:
                success_msg += f"\n\n{empty_commits_dropped_count} empty commit(s) were automatically dropped."

            QMessageBox.information(self, "Success", success_msg)
        except Exception as e:
            _safe_unlink(editor_script, action_path, deletion_path)
            QMessageBox.critical(self, "Error", f"An error occurred: {str(e)}")
        finally:
            self.load_history()

    def perform_rename_file_from_commit_onwards(self, sha, filepath):
        """
        Renames a file from the selected commit and ensures it stays renamed
        in all subsequent commits. Useful for fixing file names across history.
        """
        if not self._check_not_viewer_mode():
            return
        if not self._check_head_unchanged():
            return
        if not self._check_no_unstaged_changes():
            return
        if not self._check_staged_changes():
            return
        _log(f"Rename file onwards: starting for file='{filepath}' commit={sha}")
        old_head = self.get_head_sha()
        _log(f"Rename file onwards: starting SHA={self.commit_sha}, selected commit={sha}, HEAD before={old_head}")
        self.save_undo_state()
        action_path = None
        editor_script = None
        try:
            short_sha = sha[:8]

            current_shas = self.get_commit_shas()
            sha_idx = current_shas.index(sha) if sha in current_shas else -1

            commits_to_rename = []
            if sha_idx >= 0:
                # Items before sha_idx are newer commits (since list is newest-first)
                # This naturally processes commits chronologically backward (newest to oldest)
                for i in range(sha_idx + 1):
                    c_sha = current_shas[i]
                    try:
                        c_files = get_commit_files(self.repo_path, c_sha)
                        if filepath in c_files:
                            c_msg = get_full_commit_message(self.repo_path, c_sha)
                            commits_to_rename.append((c_sha, c_msg))
                    except Exception:
                        pass
            else:
                QMessageBox.warning(self, "Error", "Commit not found in list.")
                return

            later_modifications_detected = len(commits_to_rename) > 1

            # Show file diff for context
            try:
                diff_text = get_file_diff_only_in_commit(self.repo_path, sha, filepath)
            except Exception:
                diff_text = "Could not load diff for this file."

            confirm_dialog = ConfirmRenameFileOnwardsDialog(
                sha, filepath, diff_text,
                later_modifications_detected=later_modifications_detected,
                font_size=self.current_font_size, font_family=self.current_font_family, parent=self
            )
            if confirm_dialog.exec() != QDialog.Accepted:
                return

            new_filepath = confirm_dialog.get_new_filepath()
            if not new_filepath:
                return

            progress = ProgressDialog(
                f"Renaming {filepath} to {new_filepath}",
                "Preparing history rewrite...",
                self
            )
            progress.show()
            for _ in range(5):
                QApplication.processEvents()
                time.sleep(0.02)

            import tempfile
            import os

            # commits_to_rename is newest-first; selected commit is LAST (oldest target)
            target_shas = [rename_sha for rename_sha, _ in commits_to_rename]

            # Upstream: parent of the selected (oldest) commit
            has_parent = False
            try:
                subprocess.run(["git", "rev-parse", f"{sha}^"], cwd=self.repo_path, check=True, capture_output=True)
                has_parent = True
            except:
                pass
            upstream = f"{sha}^" if has_parent else "--root"

            # Exec script: cherry-picks a commit, then renames the file in it
            action_script_content = f"""#!/usr/bin/env python3
import subprocess
import sys
import os
import tempfile

old_filepath = {repr(filepath)}
new_filepath = {repr(new_filepath)}
target_sha = sys.argv[1] if len(sys.argv) > 1 else None

try:
    if target_sha:
        subprocess.run(
            ['git', 'cherry-pick', '--no-commit', '--strategy-option=ours', target_sha],
            capture_output=True, text=True)

    original_msg = subprocess.check_output(
        ['git', 'log', '-1', '--format=%B', target_sha or 'HEAD']).decode('utf-8')

    # Rename the file in the working tree and index
    subprocess.run(['git', 'mv', '--', old_filepath, new_filepath], capture_output=True)
    subprocess.run(['git', 'add', '-A'], capture_output=True)

    msg_fd, msg_path = tempfile.mkstemp(prefix='git_msg_', text=True)
    with os.fdopen(msg_fd, 'w', encoding='utf-8') as f:
        f.write(original_msg)
    try:
        subprocess.check_call(['git', 'commit', '--allow-empty', '-F', msg_path])
    finally:
        try:
            os.unlink(msg_path)
        except:
            pass
except Exception as e:
    _log("FAILED to replace commit:", e)
    sys.exit(1)
"""
            action_fd, action_path = tempfile.mkstemp(prefix='git_rename_action_', suffix='.py', text=True)
            with os.fdopen(action_fd, 'w', encoding='utf-8') as f:
                f.write(action_script_content)
            single_exec = f"exec {_script_command(action_path)}"

            # Editor script: replace target commits with exec script
            with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.py') as f:
                f.write("#!/usr/bin/env python3\n")
                f.write("import sys\n")
                f.write(f"target_shas = {repr(target_shas)}\n")
                f.write(f"selected_sha = {repr(sha)}\n")
                f.write(f"single_exec = {repr(single_exec)}\n")
                f.write("todo_path = sys.argv[1]\n")
                f.write("with open(todo_path, 'r') as tf:\n")
                f.write("    lines = tf.readlines()\n")
                f.write("output = []\n")
                f.write("for line in lines:\n")
                f.write("    stripped = line.strip()\n")
                f.write("    is_target = False\n")
                f.write("    matched_sha = None\n")
                f.write("    if not stripped.startswith('#') and len(stripped.split()) >= 2:\n")
                f.write("        todo_sha = stripped.split()[1]\n")
                f.write("        for ts in target_shas:\n")
                f.write("            if todo_sha.startswith(ts) or ts.startswith(todo_sha):\n")
                f.write("                is_target = True\n")
                f.write("                matched_sha = ts\n")
                f.write("                break\n")
                f.write("    if is_target and matched_sha:\n")
                f.write("        output.append(single_exec + ' ' + matched_sha + '\\n')\n")
                f.write("    else:\n")
                f.write("        output.append(line)\n")
                f.write("with open(todo_path, 'w') as tf:\n")
                f.write("    tf.writelines(output)\n")
                editor_script = f.name

            env = os.environ.copy()
            env["GIT_SEQUENCE_EDITOR"] = _script_command(editor_script)
            env["GIT_EDITOR"] = "true"

            cmd = ["git", "rebase", "-i", upstream] if upstream != "--root" else ["git", "rebase", "-i", "--root"]
            result = subprocess.run(cmd, cwd=self.repo_path, env=env, capture_output=True, text=True)

            try:
                os.unlink(editor_script)
                os.unlink(action_path)
            except:
                pass

            if result.returncode != 0:
                ok, detail = self._abort_rebase_safely()
                if not ok:
                    self._warn_rebase_abort_failure(detail)
                progress.close()
                QMessageBox.critical(self, "Failed", f"Failed while processing {sha[:8]}. Aborted.\n\n{result.stderr}")
                self.load_history()
                return

            progress.close()
            self.load_history()
            new_head = self.get_head_sha()
            self.log_action(sha, f"renamed {filepath} to {new_filepath} onwards", old_head, new_head)

            success_msg = f"File '{filepath}' has been renamed to '{new_filepath}' from {short_sha} onwards."
            if later_modifications_detected:
                success_msg += f"\n\n{len(commits_to_rename) - 1} subsequent commit(s) were also updated."

            QMessageBox.information(self, "Success", success_msg)
        except Exception as e:
            _safe_unlink(editor_script, action_path)
            QMessageBox.critical(self, "Error", f"An error occurred: {str(e)}")
        finally:
            self.load_history()
