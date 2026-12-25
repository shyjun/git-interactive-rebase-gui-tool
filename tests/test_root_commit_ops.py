"""Integration tests for root-commit handling across split/move/drop operations."""

import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import lib.app_window.helpers  # noqa: F401
from PySide6.QtWidgets import QApplication, QDialog, QListWidget, QWidget

from lib.app_window.init_mixin import InitMixin
from lib.app_window.split_bulk_mixin import SplitBulkMixin
from lib.app_window.split_file_mixin import SplitFileMixin


def _git(repo, *args):
    return subprocess.run(
        ["git"] + list(args), cwd=repo, check=True, capture_output=True, text=True
    )


def _out(repo, *args):
    return _git(repo, *args).stdout.strip()


def _write(repo, name, content):
    path = os.path.join(repo, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def _init_repo():
    repo = tempfile.mkdtemp(prefix="test_root_ops_")
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Tester")
    return repo


class _FakeProgress:
    """Headless stand-in for ProgressDialog so exec() pumps events until close()."""

    def __init__(self, *args, **kwargs):
        self._closed = False

    def isVisible(self):
        return not self._closed

    def close(self):
        self._closed = True

    def exec(self):
        deadline = time.monotonic() + 3.0
        while not self._closed:
            if time.monotonic() > deadline:
                raise TimeoutError("ProgressDialog timed out waiting for worker")
            QApplication.processEvents()
            time.sleep(0.01)


class _Harness(QWidget, SplitFileMixin, SplitBulkMixin, InitMixin):
    """Minimal host mixing in SplitFileMixin and SplitBulkMixin against a real temp repo."""

    def __init__(self, repo_path):
        super().__init__()
        self.repo_path = repo_path
        self.commit_sha = self.get_head_sha()
        self.viewer_mode = False
        self.cli_mode = False
        self.multi_select_mode = False
        self.browse_windows = []
        self.load_history_calls = 0
        self.list_widget = QListWidget()
        self.load_history()
        self.cached_current_head_full_sha = self.get_head_sha()
        self.current_font_size = 10
        self.current_font_family = "monospace"

    def save_undo_state(self):
        pass

    def load_history(self):
        self.load_history_calls += 1
        self.list_widget.clear()
        for sha in self.get_commit_shas():
            self.list_widget.addItem(f"{sha} msg")

    def log_action(self, *args, **kwargs):
        pass

    def _notify_browse_windows(self):
        pass

    def _abort_rebase_safely(self):
        return True, ""

    def _warn_rebase_abort_failure(self, detail):
        pass

    def _check_not_viewer_mode(self):
        return True

    def _check_head_unchanged(self):
        return True

    def _check_no_unstaged_changes(self):
        return True

    def _check_staged_changes(self):
        return True

    def get_commit_shas(self):
        out = _out(self.repo_path, "log", "--format=%H")
        return out.splitlines() if out else []

    def get_commit_count(self):
        return self.list_widget.count()


class TestRootCommitOps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _assert_clean_and_valid_root(self, repo):
        self.assertEqual(_out(repo, "status", "--porcelain"), "")
        self.assertFalse(os.path.exists(os.path.join(repo, ".git", "rebase-merge")))
        self.assertFalse(os.path.exists(os.path.join(repo, ".git", "rebase-apply")))
        root_sha = _out(repo, "rev-list", "--max-parents=0", "HEAD")
        self.assertEqual(len(root_sha.splitlines()), 1)
        # Root commit must have zero parents
        parents = _out(repo, "rev-list", "--parents", "-n", "1", root_sha).split()
        self.assertEqual(len(parents), 1)
        return root_sha

    def test_move_file_out_of_root_commit(self):
        repo = _init_repo()
        self.addCleanup(shutil.rmtree, repo, True)
        _write(repo, "keep.txt", "keep\n")
        _write(repo, "move.txt", "move\n")
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "initial root")
        root_sha = _out(repo, "rev-parse", "HEAD")

        h = _Harness(repo)
        with patch("lib.dialogs.diff_viewer_dialog.DiffViewerDialog") as mock_dlg, \
             patch("lib.app_window.split_file_mixin.ProgressDialog", _FakeProgress), \
             patch("lib.app_window.split_file_mixin.QMessageBox.information"), \
             patch("lib.app_window.split_file_mixin.QMessageBox.critical", side_effect=lambda *a: self.fail(f"QMessageBox.critical: {a}")):
            mock_dlg.return_value.exec.return_value = QDialog.Accepted
            h.perform_move_file_out(root_sha, ["move.txt"])

        shas = _out(repo, "rev-list", "--reverse", "HEAD").splitlines()
        self.assertEqual(len(shas), 2)
        new_root, child = shas
        self._assert_clean_and_valid_root(repo)

        self.assertEqual(_out(repo, "show", "--format=%s", "-s", new_root), "initial root")
        self.assertEqual(_out(repo, "ls-tree", "-r", "--name-only", new_root).splitlines(), ["keep.txt"])
        self.assertIn("Changes of move.txt moved out of", _out(repo, "show", "--format=%s", "-s", child))
        self.assertEqual(
            sorted(_out(repo, "ls-tree", "-r", "--name-only", child).splitlines()),
            ["keep.txt", "move.txt"],
        )

    def test_drop_file_from_root_commit(self):
        repo = _init_repo()
        self.addCleanup(shutil.rmtree, repo, True)
        _write(repo, "keep.txt", "keep\n")
        _write(repo, "drop.txt", "drop\n")
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "initial root")
        root_sha = _out(repo, "rev-parse", "HEAD")

        h = _Harness(repo)
        with patch("lib.app_window.split_file_mixin.ConfirmDropFileDialog") as mock_dlg, \
             patch("lib.app_window.split_file_mixin.QMessageBox.information"), \
             patch("lib.app_window.split_file_mixin.QMessageBox.critical", side_effect=lambda *a: self.fail(f"QMessageBox.critical: {a}")):
            mock_dlg.return_value.exec.return_value = QDialog.Accepted
            h.perform_drop_file_from_commit(root_sha, ["drop.txt"])

        shas = _out(repo, "rev-list", "--reverse", "HEAD").splitlines()
        self.assertEqual(len(shas), 1)
        new_root = shas[0]
        self._assert_clean_and_valid_root(repo)
        self.assertEqual(_out(repo, "show", "--format=%s", "-s", new_root), "initial root")
        self.assertEqual(_out(repo, "ls-tree", "-r", "--name-only", new_root).splitlines(), ["keep.txt"])
        self.assertFalse(os.path.exists(os.path.join(repo, "drop.txt")))

    def test_split_all_hunks_of_root_commit(self):
        repo = _init_repo()
        self.addCleanup(shutil.rmtree, repo, True)
        _write(repo, "solo.txt", "line1\nline2\n")
        _git(repo, "add", "solo.txt")
        _git(repo, "commit", "-m", "solo root")
        root_sha = _out(repo, "rev-parse", "HEAD")

        h = _Harness(repo)
        with patch("lib.app_window.split_bulk_mixin.ProgressDialog", _FakeProgress), \
             patch("lib.app_window.split_bulk_mixin.QMessageBox.information"), \
             patch("lib.app_window.split_bulk_mixin.QMessageBox.critical", side_effect=lambda *a: self.fail(f"QMessageBox.critical: {a}")):
            h.perform_split_all_commits(root_sha, "solo.txt")

        shas = _out(repo, "rev-list", "--reverse", "HEAD").splitlines()
        self.assertEqual(len(shas), 1)
        self._assert_clean_and_valid_root(repo)
        self.assertIn("change-1 of", _out(repo, "show", "--format=%s", "-s", shas[0]))
        with open(os.path.join(repo, "solo.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "line1\nline2\n")

    def test_split_per_file_of_root_commit(self):
        repo = _init_repo()
        self.addCleanup(shutil.rmtree, repo, True)
        _write(repo, "a.txt", "aaa\n")
        _write(repo, "b.txt", "bbb\n")
        _write(repo, "c.txt", "ccc\n")
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "multi root")
        root_sha = _out(repo, "rev-parse", "HEAD")

        h = _Harness(repo)
        with patch("lib.app_window.split_bulk_mixin.ProgressDialog", _FakeProgress), \
             patch("lib.app_window.split_bulk_mixin.QMessageBox.information"), \
             patch("lib.app_window.split_bulk_mixin.QMessageBox.critical", side_effect=lambda *a: self.fail(f"QMessageBox.critical: {a}")):
            h.perform_split_per_file(root_sha, ["a.txt", "b.txt", "c.txt"])

        shas = _out(repo, "rev-list", "--reverse", "HEAD").splitlines()
        self.assertEqual(len(shas), 3)
        self._assert_clean_and_valid_root(repo)
        self.assertEqual(_out(repo, "show", "--format=%s", "-s", shas[0]), "multi root")
        self.assertEqual(_out(repo, "ls-tree", "-r", "--name-only", shas[0]).splitlines(), ["a.txt"])
        self.assertIn("b.txt changes separated out from", _out(repo, "show", "--format=%s", "-s", shas[1]))
        self.assertEqual(_out(repo, "ls-tree", "-r", "--name-only", shas[1]).splitlines(), ["a.txt", "b.txt"])
        self.assertIn("c.txt changes separated out from", _out(repo, "show", "--format=%s", "-s", shas[2]))
        self.assertEqual(
            sorted(_out(repo, "ls-tree", "-r", "--name-only", shas[2]).splitlines()),
            ["a.txt", "b.txt", "c.txt"],
        )

    def test_non_root_move_out_and_drop_regression(self):
        repo = _init_repo()
        self.addCleanup(shutil.rmtree, repo, True)
        _write(repo, "base.txt", "base\n")
        _git(repo, "add", "base.txt")
        _git(repo, "commit", "-m", "base")

        _write(repo, "keep2.txt", "k2\n")
        _write(repo, "move2.txt", "m2\n")
        _write(repo, "drop2.txt", "d2\n")
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "second commit")
        second_sha = _out(repo, "rev-parse", "HEAD")

        h = _Harness(repo)
        with patch("lib.dialogs.diff_viewer_dialog.DiffViewerDialog") as mock_move, \
             patch("lib.app_window.split_file_mixin.ProgressDialog", _FakeProgress), \
             patch("lib.app_window.split_file_mixin.QMessageBox.information"), \
             patch("lib.app_window.split_file_mixin.QMessageBox.critical", side_effect=lambda *a: self.fail(f"QMessageBox.critical: {a}")):
            mock_move.return_value.exec.return_value = QDialog.Accepted
            h.perform_move_file_out(second_sha, ["move2.txt"])

        shas = _out(repo, "rev-list", "--reverse", "HEAD").splitlines()
        self.assertEqual(len(shas), 3)
        self._assert_clean_and_valid_root(repo)
        self.assertNotIn("move2.txt", _out(repo, "ls-tree", "-r", "--name-only", shas[1]).splitlines())
        self.assertIn("move2.txt", _out(repo, "ls-tree", "-r", "--name-only", shas[2]).splitlines())

        # Now drop drop2.txt from the middle commit
        with patch("lib.app_window.split_file_mixin.ConfirmDropFileDialog") as mock_drop, \
             patch("lib.app_window.split_file_mixin.QMessageBox.information"), \
             patch("lib.app_window.split_file_mixin.QMessageBox.critical", side_effect=lambda *a: self.fail(f"QMessageBox.critical: {a}")):
            mock_drop.return_value.exec.return_value = QDialog.Accepted
            h.perform_drop_file_from_commit(shas[1], ["drop2.txt"])

        self._assert_clean_and_valid_root(repo)
        self.assertFalse(os.path.exists(os.path.join(repo, "drop2.txt")))


if __name__ == "__main__":
    unittest.main()
