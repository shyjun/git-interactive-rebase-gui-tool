"""Unit tests for the Checkout Branch menu item, dialog, and git helper."""

import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

try:
    from PySide6.QtWidgets import QApplication, QDialog, QSpinBox
    HAS_PYSIDE = True
except ImportError:
    HAS_PYSIDE = False


class TestCheckoutBranchHelper(unittest.TestCase):
    def test_checkout_local_branch_success_and_failure(self):
        from lib.git_helpers.branches import checkout_branch

        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init"], cwd=tmp, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=tmp, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp, check=True, capture_output=True)
            with open(os.path.join(tmp, "a.txt"), "w") as f:
                f.write("one\n")
            subprocess.run(["git", "add", "a.txt"], cwd=tmp, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=tmp, check=True, capture_output=True)
            subprocess.run(["git", "branch", "feature"], cwd=tmp, check=True, capture_output=True)

            ok, err = checkout_branch(tmp, "feature")
            self.assertTrue(ok)
            self.assertEqual(err, "")

            cur = subprocess.check_output(
                ["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=tmp, text=True
            ).strip()
            self.assertEqual(cur, "feature")

            ok2, err2 = checkout_branch(tmp, "nonexistent-branch")
            self.assertFalse(ok2)
            self.assertTrue(bool(err2))

    def test_checkout_origin_branch_creates_tracking_branch_and_refuses_duplicate(self):
        from lib.git_helpers.branches import checkout_branch

        with tempfile.TemporaryDirectory() as tmp:
            remote = os.path.join(tmp, "remote.git")
            work = os.path.join(tmp, "work")
            subprocess.run(["git", "init", "--bare", "-q", remote], check=True, capture_output=True)
            subprocess.run(["git", "init", "-q", work], check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=work, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=work, check=True, capture_output=True)
            with open(os.path.join(work, "a.txt"), "w") as f:
                f.write("one\n")
            subprocess.run(["git", "add", "a.txt"], cwd=work, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-qm", "init"], cwd=work, check=True, capture_output=True)
            subprocess.run(["git", "branch", "feature"], cwd=work, check=True, capture_output=True)
            subprocess.run(["git", "remote", "add", "origin", remote], cwd=work, check=True, capture_output=True)
            subprocess.run(["git", "push", "-q", "origin", "feature"], cwd=work, check=True, capture_output=True)
            subprocess.run(["git", "branch", "-D", "feature"], cwd=work, check=True, capture_output=True)

            ok, err = checkout_branch(work, "origin/feature")
            self.assertTrue(ok, err)
            cur = subprocess.check_output(
                ["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=work, text=True
            ).strip()
            self.assertEqual(cur, "feature")
            upstream = subprocess.run(
                ["git", "rev-parse", "--abbrev-ref", "feature@{upstream}"],
                cwd=work, capture_output=True, text=True,
            )
            self.assertEqual(upstream.stdout.strip(), "origin/feature")

            ok2, err2 = checkout_branch(work, "origin/feature")
            self.assertFalse(ok2)
            self.assertIn("already exists", err2)


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestCheckoutBranchDialogAndFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    @patch("lib.dialogs.history_branch_dialogs.get_branch_names", return_value=["main", "feature"])
    @patch("lib.dialogs.history_branch_dialogs.get_current_branch", return_value="main")
    def test_dialog_has_branch_dropdown_and_no_spinbox(self, _mock_cur, _mock_branches):
        from lib.dialogs import CheckoutBranchDialog

        dlg = CheckoutBranchDialog("/tmp/fake")
        self.assertEqual(dlg.windowTitle(), "Checkout Branch")
        self.assertEqual(dlg.findChildren(QSpinBox), [])
        items = [dlg.branch_combo.itemText(i) for i in range(dlg.branch_combo.count())]
        self.assertEqual(items, ["", "main", "feature"])
        dlg.branch_combo.setCurrentIndex(2)
        self.assertEqual(dlg.branch_name, "feature")

    @patch("lib.app_window.browse_mixin.QMessageBox.information")
    @patch("lib.app_window.browse_mixin.get_recent_history_start", return_value="abc123")
    @patch("lib.app_window.browse_mixin.get_full_head_sha", return_value="def456")
    @patch("lib.app_window.browse_mixin.get_head_sha", return_value="def4567")
    @patch("lib.app_window.browse_mixin.checkout_branch", return_value=(True, ""))
    @patch("lib.app_window.browse_mixin.branch_exists", return_value=True)
    @patch("lib.app_window.browse_mixin.get_current_branch", side_effect=["main", "feature"])
    @patch("lib.app_window.browse_mixin.CheckoutBranchDialog")
    def test_handle_checkout_branch_refreshes_repo_state(
        self, mock_dlg_cls, _mock_cur, _mock_exists, mock_checkout, _mock_get_head,
        _mock_full_head, _mock_start, _mock_info
    ):
        from lib.app_window.browse_mixin import BrowseMixin

        mock_dlg = mock_dlg_cls.return_value
        mock_dlg.exec.return_value = QDialog.Accepted
        mock_dlg.branch_name = "feature"

        host = BrowseMixin()
        host.repo_path = "/tmp/fake"
        host._check_not_viewer_mode = MagicMock(return_value=True)
        host._check_no_unstaged_changes = MagicMock(return_value=True)
        host._check_staged_changes = MagicMock(return_value=True)
        host._check_head_unchanged = MagicMock(return_value=True)
        host.load_history = MagicMock()
        host._detect_base_async = MagicMock()
        host.update_rebase_buttons = MagicMock()
        host.exit_multi_select_mode = MagicMock()
        host.last_head = "old_head"
        host.redo_head = "old_redo"
        host.best_commit_sha = "old_best"
        host.consolidated_diff_start_sha = "old_start"
        host._load_more_offset = 300
        host.multi_select_mode = True
        host.undo_btn = MagicMock()
        host.redo_btn = MagicMock()
        host.best_commit_btn = MagicMock()

        host.handle_checkout_branch()

        mock_checkout.assert_called_once_with("/tmp/fake", "feature")
        self.assertEqual(host.commit_sha, "abc123")
        self.assertIsNone(host.base_branch)
        self.assertTrue(host._showing_fallback)
        self.assertEqual(host.start_time_full_head, "def456")
        self.assertEqual(host.start_time_head, "def4567")
        self.assertEqual(host.cached_current_head_full_sha, "def456")
        self.assertIsNone(host.last_head)
        self.assertIsNone(host.redo_head)
        self.assertIsNone(host.best_commit_sha)
        self.assertIsNone(host.consolidated_diff_start_sha)
        self.assertEqual(host._load_more_offset, 0)
        host.undo_btn.setEnabled.assert_called_once_with(False)
        host.redo_btn.setEnabled.assert_called_once_with(False)
        host.best_commit_btn.setEnabled.assert_called_once_with(False)
        host.best_commit_btn.setText.assert_called_once_with(
            "Reset Hard to BEST_COMMITID (Not Set)"
        )
        host.exit_multi_select_mode.assert_called_once()
        host.load_history.assert_called_once()
        host._detect_base_async.assert_called_once()
        host.update_rebase_buttons.assert_called_once()

    @patch("lib.app_window.browse_mixin.QMessageBox.critical")
    @patch("lib.app_window.browse_mixin.branch_exists", return_value=False)
    @patch("lib.app_window.browse_mixin.get_current_branch", return_value="main")
    @patch("lib.app_window.browse_mixin.CheckoutBranchDialog")
    def test_handle_checkout_branch_stops_when_branch_missing(
        self, mock_dlg_cls, _mock_cur, _mock_exists, mock_critical
    ):
        from lib.app_window.browse_mixin import BrowseMixin

        mock_dlg = mock_dlg_cls.return_value
        mock_dlg.exec.return_value = QDialog.Accepted
        mock_dlg.branch_name = "missing"

        host = BrowseMixin()
        host.repo_path = "/tmp/fake"
        host._check_not_viewer_mode = MagicMock(return_value=True)
        host._check_no_unstaged_changes = MagicMock(return_value=True)
        host._check_staged_changes = MagicMock(return_value=True)
        host._check_head_unchanged = MagicMock(return_value=True)

        with patch("lib.app_window.browse_mixin.checkout_branch") as mock_checkout:
            host.handle_checkout_branch()

        mock_checkout.assert_not_called()
        mock_critical.assert_called_once()

    @patch("lib.app_window.browse_mixin.QMessageBox.critical")
    @patch("lib.app_window.browse_mixin.checkout_branch", return_value=(False, "boom"))
    @patch("lib.app_window.browse_mixin.branch_exists", return_value=True)
    @patch("lib.app_window.browse_mixin.get_current_branch", return_value="main")
    @patch("lib.app_window.browse_mixin.CheckoutBranchDialog")
    def test_handle_checkout_branch_reports_checkout_failure(
        self, mock_dlg_cls, _mock_cur, _mock_exists, _mock_checkout, mock_critical
    ):
        from lib.app_window.browse_mixin import BrowseMixin

        mock_dlg = mock_dlg_cls.return_value
        mock_dlg.exec.return_value = QDialog.Accepted
        mock_dlg.branch_name = "feature"

        host = BrowseMixin()
        host.repo_path = "/tmp/fake"
        host._check_not_viewer_mode = MagicMock(return_value=True)
        host._check_no_unstaged_changes = MagicMock(return_value=True)
        host._check_staged_changes = MagicMock(return_value=True)
        host._check_head_unchanged = MagicMock(return_value=True)
        host.load_history = MagicMock()

        host.handle_checkout_branch()

        mock_critical.assert_called_once()
        host.load_history.assert_not_called()

    def test_handle_checkout_branch_stops_when_dirty(self):
        from lib.app_window.browse_mixin import BrowseMixin

        host = BrowseMixin()
        host.repo_path = "/tmp/fake"
        host._check_not_viewer_mode = MagicMock(return_value=True)
        host._check_no_unstaged_changes = MagicMock(return_value=False)
        host._check_staged_changes = MagicMock(return_value=True)

        with patch("lib.app_window.browse_mixin.CheckoutBranchDialog") as mock_dlg_cls:
            host.handle_checkout_branch()
            mock_dlg_cls.assert_not_called()

    def test_handle_checkout_branch_preselected_skips_dialog_and_returns_true(self):
        from lib.app_window.browse_mixin import BrowseMixin

        host = BrowseMixin()
        host.repo_path = "/tmp/fake"
        host._check_not_viewer_mode = MagicMock(return_value=True)
        host._check_no_unstaged_changes = MagicMock(return_value=True)
        host._check_staged_changes = MagicMock(return_value=True)
        host._check_head_unchanged = MagicMock(return_value=True)
        host.load_history = MagicMock()
        host._detect_base_async = MagicMock()
        host.update_rebase_buttons = MagicMock()
        host.last_head = "old"
        host.redo_head = "old"
        host.best_commit_sha = "old"
        host.consolidated_diff_start_sha = "old"
        host._load_more_offset = 0
        host.multi_select_mode = False
        host.undo_btn = MagicMock()
        host.redo_btn = MagicMock()
        host.best_commit_btn = MagicMock()

        with patch(
            "lib.app_window.browse_mixin.QMessageBox.information"
        ), patch(
            "lib.app_window.browse_mixin.get_recent_history_start",
            return_value="abc123",
        ), patch(
            "lib.app_window.browse_mixin.get_full_head_sha",
            return_value="def456",
        ), patch(
            "lib.app_window.browse_mixin.get_head_sha",
            return_value="def4567",
        ), patch(
            "lib.app_window.browse_mixin.checkout_branch",
            return_value=(True, ""),
        ) as mock_checkout, patch(
            "lib.app_window.browse_mixin.branch_exists", return_value=True,
        ), patch(
            "lib.app_window.browse_mixin.get_current_branch",
            side_effect=["main", "feature"],
        ), patch(
            "lib.app_window.browse_mixin.rebase_in_progress",
            return_value=False,
        ), patch(
            "lib.app_window.browse_mixin.CheckoutBranchDialog",
        ) as mock_dlg_cls:
            result = host.handle_checkout_branch("feature")

        self.assertTrue(result)
        mock_dlg_cls.assert_not_called()
        mock_checkout.assert_called_once_with("/tmp/fake", "feature")
        host.load_history.assert_called_once()

    def test_handle_checkout_branch_blocks_during_rebase(self):
        from lib.app_window.browse_mixin import BrowseMixin

        host = BrowseMixin()
        host.repo_path = "/tmp/fake"
        host._check_not_viewer_mode = MagicMock(return_value=True)
        host._check_no_unstaged_changes = MagicMock(return_value=True)
        host._check_staged_changes = MagicMock(return_value=True)
        host._check_head_unchanged = MagicMock(return_value=True)

        with patch(
            "lib.app_window.browse_mixin.rebase_in_progress",
            return_value=True,
        ), patch(
            "lib.app_window.browse_mixin.QMessageBox.warning",
        ) as mock_warn, patch(
            "lib.app_window.browse_mixin.CheckoutBranchDialog",
        ) as mock_dlg_cls, patch(
            "lib.app_window.browse_mixin.checkout_branch",
        ) as mock_checkout:
            result = host.handle_checkout_branch("feature")

        self.assertFalse(result)
        mock_warn.assert_called_once()
        mock_dlg_cls.assert_not_called()
        mock_checkout.assert_not_called()

    def test_handle_browse_branch_preselected_skips_dialog(self):
        from lib.app_window.browse_mixin import BrowseMixin

        class _FakeViewer:
            def __init__(self, *args, **kwargs):
                self.args = args
                self.kwargs = kwargs
                self.is_dark_theme = True
                self.shown = False
                self.flags = None

            def windowFlags(self):
                return 0

            def setWindowFlags(self, flags):
                self.flags = flags

            def update_font(self):
                pass

            def show(self):
                self.shown = True

        host = BrowseMixin()
        host.repo_path = "/tmp/fake"
        host.commit_sha = "abc123"
        host.app_start_time = 0
        host.current_font_size = 10
        host.current_font_family = None
        host.is_dark_theme = True
        host.browse_windows = []

        with patch(
            "lib.app_window.browse_mixin.BrowseBranchDialog",
        ) as mock_dlg_cls, patch(
            "lib.app_window.browse_mixin.branch_exists", return_value=True,
        ), patch(
            "lib.app_window.browse_mixin.normalize_branch_ref",
            return_value="refs/heads/feature",
        ) as mock_normalize, patch(
            "lib.app_window.browse_mixin._get_app_class",
            return_value=_FakeViewer,
        ):
            result = host.handle_browse_branch(branch_name="feature")

        self.assertTrue(result)
        mock_dlg_cls.assert_not_called()
        mock_normalize.assert_called_once_with("/tmp/fake", "feature")
        self.assertEqual(len(host.browse_windows), 1)
        viewer = host.browse_windows[0]
        self.assertEqual(viewer.kwargs["browse_branch"], "refs/heads/feature")
        self.assertEqual(viewer.kwargs["browse_limit"], 50)
        self.assertTrue(viewer.shown)


if __name__ == "__main__":
    unittest.main()
