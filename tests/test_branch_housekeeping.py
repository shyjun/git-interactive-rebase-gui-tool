"""Tests for lightweight branch housekeeping (create, rename, delete)."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Import lib.app_window first, matching the app's import order.
import lib.app_window.helpers  # noqa: F401


def _git(cwd, *args):
    return subprocess.run(
        ["git"] + list(args), cwd=cwd, check=True,
        capture_output=True, text=True,
    )


try:
    from PySide6.QtWidgets import QApplication, QDialog
    HAS_PYSIDE = True
except ImportError:
    HAS_PYSIDE = False


class BranchRepoFixture(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix="branch_housekeeping_")
        self.addCleanup(shutil.rmtree, self.repo, True)
        _git(self.repo, "init", "-qb", "main")
        _git(self.repo, "config", "user.name", "Test User")
        _git(self.repo, "config", "user.email", "test@example.com")
        self.root_sha = self._commit("root.txt", "Root")
        self.base_sha = self._commit("base.txt", "Base")

    def _commit(self, filename, subject):
        with open(os.path.join(self.repo, filename), "w") as f:
            f.write(subject + "\n")
        _git(self.repo, "add", filename)
        _git(self.repo, "commit", "-qm", subject)
        return _git(self.repo, "rev-parse", "HEAD").stdout.strip()

    def _branch_sha(self, name):
        return _git(
            self.repo, "rev-parse", "--verify", f"refs/heads/{name}",
        ).stdout.strip()

    def _current_branch(self):
        return _git(
            self.repo, "rev-parse", "--abbrev-ref", "HEAD",
        ).stdout.strip()


class TestCreateBranchHelpers(BranchRepoFixture):
    def test_validate_branch_name(self):
        from lib.git_helpers import validate_branch_name

        ok, err = validate_branch_name(self.repo, "feature/new-thing")
        self.assertTrue(ok, err)
        for bad in ("", "   ", "bad name", "-bad", "a..b"):
            ok, err = validate_branch_name(self.repo, bad)
            self.assertFalse(ok, bad)
            self.assertTrue(err, bad)

    def test_create_branch_at_selected_commit_without_checkout(self):
        from lib.git_helpers import create_branch, local_branch_exists

        ok, err = create_branch(self.repo, "feature/root", self.root_sha)
        self.assertTrue(ok, err)
        self.assertEqual(self._branch_sha("feature/root"), self.root_sha)
        self.assertEqual(self._current_branch(), "main")
        self.assertEqual(
            self._branch_sha("main"), self.base_sha)
        self.assertTrue(local_branch_exists(self.repo, "feature/root"))

        ok2, err2 = create_branch(self.repo, "feature/root", self.base_sha)
        self.assertFalse(ok2)
        self.assertIn("already exists", err2)


class TestBranchHousekeepingHelpers(BranchRepoFixture):
    def test_list_local_branches_current_first_then_alphabetical(self):
        from lib.git_helpers import list_local_branches

        _git(self.repo, "branch", "zeta", self.base_sha)
        _git(self.repo, "branch", "alpha", self.root_sha)
        branches = list_local_branches(self.repo)
        self.assertEqual(
            [b["name"] for b in branches], ["main", "alpha", "zeta"])
        self.assertTrue(branches[0]["is_current"])
        self.assertEqual(branches[0]["sha"], self.base_sha[:7])
        self.assertEqual(branches[0]["subject"], "Base")
        self.assertFalse(branches[1]["is_current"])
        self.assertEqual(branches[1]["sha"], self.root_sha[:7])

    def test_rename_branch_current_and_non_current(self):
        from lib.git_helpers import rename_branch

        _git(self.repo, "branch", "topic", self.root_sha)
        ok, err = rename_branch(self.repo, "topic", "renamed/topic")
        self.assertTrue(ok, err)
        self.assertEqual(self._branch_sha("renamed/topic"), self.root_sha)
        with self.assertRaises(subprocess.CalledProcessError):
            _git(self.repo, "rev-parse", "--verify", "refs/heads/topic")

        ok, err = rename_branch(self.repo, "main", "trunk")
        self.assertTrue(ok, err)
        self.assertEqual(self._current_branch(), "trunk")
        self.assertEqual(self._branch_sha("trunk"), self.base_sha)

        ok, err = rename_branch(self.repo, "trunk", "renamed/topic")
        self.assertFalse(ok)
        self.assertIn("already exists", err)
        ok, err = rename_branch(self.repo, "trunk", "trunk")
        self.assertFalse(ok)
        self.assertIn("different", err)
        ok, err = rename_branch(self.repo, "missing", "new-name")
        self.assertFalse(ok)
        self.assertIn("does not exist", err)

    def test_delete_branch_safe_force_and_current_refusal(self):
        from lib.git_helpers import delete_branch

        ok, err = delete_branch(self.repo, "main")
        self.assertFalse(ok)
        self.assertIn("current branch", err)

        _git(self.repo, "branch", "merged", self.root_sha)
        ok, err = delete_branch(self.repo, "merged")
        self.assertTrue(ok, err)

        _git(self.repo, "checkout", "-qb", "unmerged")
        unmerged_sha = self._commit("unmerged.txt", "Unmerged")
        _git(self.repo, "checkout", "-q", "main")
        ok, err = delete_branch(self.repo, "unmerged")
        self.assertFalse(ok)
        self.assertIn("not fully merged", err.lower())
        self.assertEqual(self._branch_sha("unmerged"), unmerged_sha)
        ok, err = delete_branch(self.repo, "unmerged", force=True)
        self.assertTrue(ok, err)
        with self.assertRaises(subprocess.CalledProcessError):
            _git(self.repo, "rev-parse", "--verify", "refs/heads/unmerged")


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestCreateBranchDialog(BranchRepoFixture):
    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    def test_dialog_validates_and_accepts_valid_branch_name(self):
        from lib.dialogs import CreateBranchDialog

        dlg = CreateBranchDialog(self.repo, self.base_sha, "Base subject")
        self.addCleanup(dlg.deleteLater)
        self.assertEqual(dlg.sha, self.base_sha)
        self.assertTrue(dlg.error_label.isHidden())

        dlg.branch_edit.setText("bad name")
        dlg.create_btn.click()
        self.assertNotEqual(dlg.result(), QDialog.Accepted)
        self.assertFalse(dlg.error_label.isHidden())
        self.assertTrue(dlg.error_label.text())

        dlg.branch_edit.setText("feature/new")
        dlg.create_btn.click()
        self.assertEqual(dlg.result(), QDialog.Accepted)
        self.assertEqual(dlg.branch_name, "feature/new")

    def test_dialog_rejects_existing_local_branch(self):
        from lib.dialogs import CreateBranchDialog

        _git(self.repo, "branch", "existing", self.base_sha)
        dlg = CreateBranchDialog(self.repo, self.base_sha, "Base subject")
        self.addCleanup(dlg.deleteLater)
        dlg.branch_edit.setText("existing")
        dlg.create_btn.click()
        self.assertNotEqual(dlg.result(), QDialog.Accepted)
        self.assertIn("already exists", dlg.error_label.text())


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestCreateBranchHandler(BranchRepoFixture):
    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    def _host(self):
        from lib.app_window.commit_ops_mixin import CommitOpsMixin

        host = CommitOpsMixin()
        host.repo_path = self.repo
        host._check_not_viewer_mode = mock.MagicMock(return_value=True)
        host.load_history = mock.MagicMock()
        host.current_font_size = 10
        host.current_font_family = None
        return host

    class _Item:
        def __init__(self, sha):
            self._sha = sha

        def text(self):
            return f"{self._sha} Base subject"

    def test_handler_creates_branch_at_selected_commit(self):
        host = self._host()
        captured = {}

        class _FakeDialog:
            branch_name = "created/here"

            def __init__(self, repo_path, sha, subject, parent):
                captured.update(
                    repo_path=repo_path, sha=sha, subject=subject,
                    parent=parent)

            def exec(self):
                return QDialog.Accepted

        with mock.patch(
            "lib.app_window.commit_ops_mixin.CreateBranchDialog",
            _FakeDialog,
        ), mock.patch(
            "lib.app_window.commit_ops_mixin.rebase_in_progress",
            return_value=False,
        ), mock.patch(
            "lib.app_window.commit_ops_mixin.get_commit_subject",
            return_value="Base subject",
        ), mock.patch(
            "lib.app_window.commit_ops_mixin.QMessageBox.information"
        ), mock.patch(
            "lib.app_window.commit_ops_mixin.QMessageBox.critical"
        ):
            host.handle_create_branch_at_commit(self._Item(self.root_sha))

        self.assertEqual(captured["sha"], self.root_sha)
        self.assertEqual(captured["repo_path"], self.repo)
        self.assertEqual(captured["subject"], "Base subject")
        self.assertEqual(self._branch_sha("created/here"), self.root_sha)
        self.assertEqual(self._current_branch(), "main")
        host.load_history.assert_called_once()

    def test_handler_blocks_viewer_mode_and_active_rebase(self):
        host = self._host()
        host._check_not_viewer_mode.return_value = False
        with mock.patch(
            "lib.app_window.commit_ops_mixin.CreateBranchDialog",
        ) as mock_dlg:
            host.handle_create_branch_at_commit(self._Item(self.root_sha))
        mock_dlg.assert_not_called()

        host = self._host()
        with mock.patch(
            "lib.app_window.commit_ops_mixin.CreateBranchDialog",
        ) as mock_dlg, mock.patch(
            "lib.app_window.commit_ops_mixin.rebase_in_progress",
            return_value=True,
        ), mock.patch(
            "lib.app_window.commit_ops_mixin.QMessageBox.warning"
        ) as mock_warn:
            host.handle_create_branch_at_commit(self._Item(self.root_sha))
        mock_dlg.assert_not_called()
        mock_warn.assert_called_once()

    def test_context_menu_places_create_branch_last_after_clipboard_separator(self):
        source = Path(
            "lib/app_window/menus_mixin.py").read_text(encoding="utf-8")
        start = source.index("def show_context_menu")
        end = source.index("def handle_move_info", start)
        menu_src = source[start:end]
        copy_idx = menu_src.index("menu.addAction(copy_sha_msg_action)")
        tail = menu_src[copy_idx:]
        sep_idx = tail.index("menu.addSeparator()")
        action_idx = tail.index("menu.addAction(create_branch_action)")
        exec_idx = tail.index("menu.exec(")
        self.assertLess(sep_idx, action_idx)
        self.assertLess(action_idx, exec_idx)
        between = tail[action_idx + len(
            "menu.addAction(create_branch_action)"):exec_idx]
        self.assertNotIn("menu.addAction(", between)


if __name__ == "__main__":
    unittest.main()
