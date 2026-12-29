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


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestBranchesDialog(BranchRepoFixture):
    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    def _row_for(self, dlg, name):
        return [b["name"] for b in dlg.branches].index(name)

    def test_dialog_lists_local_branches_and_guards_current_delete(self):
        from lib.dialogs import BranchesDialog

        _git(self.repo, "branch", "zeta", self.base_sha)
        _git(self.repo, "branch", "alpha", self.root_sha)
        dlg = BranchesDialog(self.repo)
        self.addCleanup(dlg.deleteLater)
        self.assertEqual(
            [b["name"] for b in dlg.branches], ["main", "alpha", "zeta"])
        self.assertEqual(dlg.table.rowCount(), 3)
        self.assertEqual(dlg.table.item(0, 1).text(), "main")
        self.assertEqual(dlg.table.item(0, 0).text(), "●")
        self.assertEqual(dlg.table.item(1, 0).text(), "")
        self.assertEqual(dlg.selected_branch["name"], "main")
        self.assertTrue(dlg.rename_btn.isEnabled())
        self.assertTrue(dlg.browse_btn.isEnabled())
        self.assertFalse(dlg.switch_btn.isEnabled())
        self.assertFalse(dlg.delete_btn.isEnabled())

        dlg.table.selectRow(self._row_for(dlg, "alpha"))
        self.assertTrue(dlg.delete_btn.isEnabled())
        self.assertTrue(dlg.rename_btn.isEnabled())
        self.assertTrue(dlg.switch_btn.isEnabled())
        self.assertTrue(dlg.browse_btn.isEnabled())

    def test_dialog_renames_non_current_and_current_branch(self):
        from lib.dialogs import BranchesDialog

        _git(self.repo, "branch", "topic", self.root_sha)
        dlg = BranchesDialog(self.repo)
        self.addCleanup(dlg.deleteLater)
        changes = []
        dlg.changed.connect(lambda: changes.append(1))

        dlg.table.selectRow(self._row_for(dlg, "topic"))
        with mock.patch(
            "lib.dialogs.history_branch_dialogs.QInputDialog.getText",
            return_value=("renamed/topic", True),
        ):
            dlg.rename_btn.click()
        self.assertEqual(self._branch_sha("renamed/topic"), self.root_sha)
        self.assertEqual(dlg.selected_branch["name"], "renamed/topic")
        self.assertEqual(len(changes), 1)

        dlg.table.selectRow(self._row_for(dlg, "main"))
        with mock.patch(
            "lib.dialogs.history_branch_dialogs.QInputDialog.getText",
            return_value=("trunk", True),
        ):
            dlg.rename_btn.click()
        self.assertEqual(self._current_branch(), "trunk")
        self.assertEqual(dlg.branches[0]["name"], "trunk")
        self.assertTrue(dlg.branches[0]["is_current"])
        self.assertEqual(len(changes), 2)

    def test_dialog_rename_keeps_prompting_on_invalid_or_duplicate_name(self):
        from lib.dialogs import BranchesDialog

        _git(self.repo, "branch", "existing", self.base_sha)
        dlg = BranchesDialog(self.repo)
        self.addCleanup(dlg.deleteLater)
        dlg.table.selectRow(self._row_for(dlg, "main"))
        with mock.patch(
            "lib.dialogs.history_branch_dialogs.QInputDialog.getText",
            side_effect=[
                ("", True),
                ("bad name", True),
                ("existing", True),
                ("trunk", True),
            ],
        ), mock.patch(
            "lib.dialogs.history_branch_dialogs.QMessageBox.warning"
        ) as mock_warn:
            dlg.rename_btn.click()
        self.assertEqual(mock_warn.call_count, 3)
        self.assertEqual(self._current_branch(), "trunk")

    def test_dialog_deletes_merged_branch_and_refreshes(self):
        from lib.dialogs import BranchesDialog

        _git(self.repo, "branch", "topic", self.root_sha)
        dlg = BranchesDialog(self.repo)
        self.addCleanup(dlg.deleteLater)
        changes = []
        dlg.changed.connect(lambda: changes.append(1))
        dlg.table.selectRow(self._row_for(dlg, "topic"))
        with mock.patch(
            "lib.dialogs.history_branch_dialogs.QMessageBox.question",
            return_value=__import__("PySide6.QtWidgets", fromlist=["QMessageBox"]).QMessageBox.Yes,
        ):
            dlg.delete_btn.click()
        with self.assertRaises(subprocess.CalledProcessError):
            _git(self.repo, "rev-parse", "--verify", "refs/heads/topic")
        self.assertEqual(len(changes), 1)
        self.assertEqual(dlg.selected_branch["name"], "main")

    def test_dialog_unmerged_delete_needs_explicit_force_confirmation(self):
        from PySide6.QtWidgets import QMessageBox
        from lib.dialogs import BranchesDialog

        _git(self.repo, "checkout", "-qb", "unmerged")
        self._commit("unmerged.txt", "Unmerged")
        _git(self.repo, "checkout", "-q", "main")
        dlg = BranchesDialog(self.repo)
        self.addCleanup(dlg.deleteLater)
        changes = []
        dlg.changed.connect(lambda: changes.append(1))
        dlg.table.selectRow(self._row_for(dlg, "unmerged"))
        with mock.patch(
            "lib.dialogs.history_branch_dialogs.QMessageBox.question",
            return_value=QMessageBox.Yes,
        ), mock.patch(
            "lib.dialogs.history_branch_dialogs.QMessageBox.warning",
            side_effect=[QMessageBox.No, QMessageBox.Yes],
        ) as mock_warn:
            dlg.delete_btn.click()
            self.assertTrue(self._branch_sha("unmerged"))
            self.assertEqual(len(changes), 0)
            dlg.delete_btn.click()
        self.assertEqual(mock_warn.call_count, 2)
        self.assertEqual(len(changes), 1)
        with self.assertRaises(subprocess.CalledProcessError):
            _git(self.repo, "rev-parse", "--verify", "refs/heads/unmerged")

    def test_dialog_switch_and_browse_signals(self):
        from lib.dialogs import BranchesDialog

        _git(self.repo, "branch", "topic", self.root_sha)
        dlg = BranchesDialog(self.repo)
        self.addCleanup(dlg.deleteLater)
        switches = []
        browses = []
        dlg.switch_requested.connect(switches.append)
        dlg.browse_requested.connect(browses.append)

        dlg.table.selectRow(self._row_for(dlg, "topic"))
        dlg.switch_btn.click()
        dlg.browse_btn.click()
        self.assertEqual(switches, ["topic"])
        self.assertEqual(browses, ["topic"])

        dlg.table.selectRow(self._row_for(dlg, "main"))
        self.assertFalse(dlg.switch_btn.isEnabled())
        self.assertTrue(dlg.browse_btn.isEnabled())

    def test_dialog_read_only_disables_actions(self):
        from lib.dialogs import BranchesDialog

        _git(self.repo, "branch", "topic", self.root_sha)
        dlg = BranchesDialog(self.repo, can_modify=False)
        self.addCleanup(dlg.deleteLater)
        dlg.table.selectRow(self._row_for(dlg, "topic"))
        self.assertFalse(dlg.rename_btn.isEnabled())
        self.assertFalse(dlg.delete_btn.isEnabled())
        self.assertFalse(dlg.switch_btn.isEnabled())
        self.assertTrue(dlg.browse_btn.isEnabled())
        self.assertIn("disabled", dlg.header.text().lower())

    def test_dialog_refresh_state_updates_permissions_from_provider(self):
        from lib.dialogs import BranchesDialog

        _git(self.repo, "branch", "topic", self.root_sha)
        editable = [True]
        dlg = BranchesDialog(
            self.repo,
            can_modify=True,
            can_modify_provider=lambda: editable[0],
        )
        self.addCleanup(dlg.deleteLater)
        dlg.table.selectRow(self._row_for(dlg, "topic"))
        self.assertTrue(dlg.rename_btn.isEnabled())
        self.assertTrue(dlg.delete_btn.isEnabled())
        self.assertTrue(dlg.switch_btn.isEnabled())
        self.assertNotIn("disabled", dlg.header.text().lower())

        editable[0] = False
        dlg.refresh_state()
        self.assertFalse(dlg.rename_btn.isEnabled())
        self.assertFalse(dlg.delete_btn.isEnabled())
        self.assertFalse(dlg.switch_btn.isEnabled())
        self.assertTrue(dlg.browse_btn.isEnabled())
        self.assertIn("disabled", dlg.header.text().lower())

        editable[0] = True
        dlg.refresh_state()
        self.assertTrue(dlg.rename_btn.isEnabled())
        self.assertTrue(dlg.delete_btn.isEnabled())
        self.assertTrue(dlg.switch_btn.isEnabled())
        self.assertTrue(dlg.browse_btn.isEnabled())
        self.assertNotIn("disabled", dlg.header.text().lower())


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestBranchWindowHandler(BranchRepoFixture):
    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    def _host(self, viewer_mode=False):
        from lib.app_window.branch_mixin import BranchMixin

        host = BranchMixin()
        host.repo_path = self.repo
        host.viewer_mode = viewer_mode
        host.current_font_size = 10
        host.current_font_family = None
        host.load_history = mock.MagicMock()
        host.update_window_title = mock.MagicMock()
        return host

    def _fake_dialog_class(self, created):
        class _FakeDialog:
            def __init__(self, *args, **kwargs):
                self.args = args
                self.kwargs = kwargs
                self.changed = mock.MagicMock()
                self.switch_requested = mock.MagicMock()
                self.browse_requested = mock.MagicMock()
                self.finished = mock.MagicMock()
                self.accept = mock.MagicMock()
                self.setModal = mock.MagicMock()
                self.show = mock.MagicMock()
                self.refresh_state = mock.MagicMock()
                self.raise_ = mock.MagicMock()
                self.activateWindow = mock.MagicMock()
                created.append(self)

        return _FakeDialog

    def test_handler_opens_modeless_window_and_refreshes_on_change(self):
        created = []
        _FakeDialog = self._fake_dialog_class(created)
        host = self._host()
        with mock.patch(
            "lib.app_window.branch_mixin.BranchesDialog", _FakeDialog,
        ), mock.patch(
            "lib.app_window.branch_mixin.rebase_in_progress",
            return_value=False,
        ):
            host.handle_branches()
        dlg = created[0]
        self.assertEqual(dlg.args[0], self.repo)
        self.assertTrue(dlg.kwargs["can_modify"])
        self.assertIs(dlg.kwargs["parent"], host)
        provider = dlg.kwargs["can_modify_provider"]
        self.assertIs(provider.__self__, host)
        self.assertEqual(
            provider.__func__, host._branches_can_modify.__func__)
        dlg.setModal.assert_called_once_with(False)
        dlg.show.assert_called_once()
        self.assertIs(host.branches_dialog, dlg)
        callback = dlg.changed.connect.call_args[0][0]
        callback()
        host.load_history.assert_called_once()
        host.update_window_title.assert_called_once()

    def test_handler_disables_modify_in_viewer_mode_or_during_rebase(self):
        created = []
        _FakeDialog = self._fake_dialog_class(created)

        with mock.patch(
            "lib.app_window.branch_mixin.BranchesDialog", _FakeDialog,
        ), mock.patch(
            "lib.app_window.branch_mixin.rebase_in_progress",
            return_value=False,
        ):
            self._host(viewer_mode=True).handle_branches()
        self.assertFalse(created[-1].kwargs["can_modify"])

        with mock.patch(
            "lib.app_window.branch_mixin.BranchesDialog", _FakeDialog,
        ), mock.patch(
            "lib.app_window.branch_mixin.rebase_in_progress",
            return_value=True,
        ):
            self._host(viewer_mode=False).handle_branches()
        self.assertFalse(created[-1].kwargs["can_modify"])

    def test_handler_routes_switch_and_browse_and_closes_after_switch(self):
        created = []
        _FakeDialog = self._fake_dialog_class(created)
        host = self._host()
        host.handle_checkout_branch = mock.MagicMock(return_value=True)
        host.handle_browse_branch = mock.MagicMock(return_value=True)
        with mock.patch(
            "lib.app_window.branch_mixin.BranchesDialog", _FakeDialog,
        ), mock.patch(
            "lib.app_window.branch_mixin.rebase_in_progress",
            return_value=False,
        ):
            host.handle_branches()
        dlg = created[0]
        switch_cb = dlg.switch_requested.connect.call_args[0][0]
        browse_cb = dlg.browse_requested.connect.call_args[0][0]

        switch_cb("feature")
        host.handle_checkout_branch.assert_called_once_with(
            branch_name="feature")
        dlg.accept.assert_called_once()

        dlg.accept.reset_mock()
        host.handle_checkout_branch.reset_mock()
        host.handle_checkout_branch.return_value = False
        switch_cb("other")
        host.handle_checkout_branch.assert_called_once_with(
            branch_name="other")
        dlg.accept.assert_not_called()

        # Browse opens a read-only viewer without closing the Branches window.
        dlg.accept.reset_mock()
        dlg.refresh_state.reset_mock()
        browse_cb("topic")
        host.handle_browse_branch.assert_called_once_with(
            branch_name="topic")
        dlg.accept.assert_not_called()
        dlg.refresh_state.assert_not_called()

        # If browsing fails (e.g. a stale entry), refresh the branch list.
        host.handle_browse_branch.return_value = False
        browse_cb("gone")
        dlg.refresh_state.assert_called_once()

    def test_handler_reuses_open_modeless_window_and_clears_on_finish(self):
        created = []
        _FakeDialog = self._fake_dialog_class(created)
        host = self._host()
        with mock.patch(
            "lib.app_window.branch_mixin.BranchesDialog", _FakeDialog,
        ), mock.patch(
            "lib.app_window.branch_mixin.rebase_in_progress",
            return_value=False,
        ):
            host.handle_branches()
            dlg = created[0]
            host.handle_branches()
            self.assertEqual(len(created), 1)
            self.assertIs(host.branches_dialog, dlg)
            self.assertGreaterEqual(dlg.refresh_state.call_count, 1)
            self.assertGreaterEqual(dlg.show.call_count, 2)
            self.assertGreaterEqual(dlg.raise_.call_count, 1)
            self.assertGreaterEqual(dlg.activateWindow.call_count, 2)

            finish_cb = dlg.finished.connect.call_args[0][0]
            finish_cb()
            self.assertIsNone(host.branches_dialog)
            host.handle_branches()
        self.assertEqual(len(created), 2)
        self.assertIs(host.branches_dialog, created[1])


if __name__ == "__main__":
    unittest.main()
