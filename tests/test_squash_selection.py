"""Unit tests verifying post-squash commit selection across all squash operations."""

import os
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

try:
    from PySide6.QtWidgets import QApplication, QDialog, QListWidget
    HAS_PYSIDE = True
except ImportError:
    HAS_PYSIDE = False


class _DummySquashHost:
    """Minimal host mixing in SquashMixin for testing post-squash selection."""
    pass


if HAS_PYSIDE:
    from lib.app_window.squash_mixin import SquashMixin

    class _SquashHost(SquashMixin):
        def __init__(self, initial_shas, post_squash_shas, current_row=0):
            self.repo_path = "/tmp/fake"
            self.current_font_size = 10
            self.current_font_family = None
            self.multi_select_mode = False
            self.list_widget = QListWidget()
            self._post_squash_shas = post_squash_shas
            for sha in initial_shas:
                self.list_widget.addItem(f"{sha} commit {sha}")
            self.list_widget.setCurrentRow(current_row)
            self.multi_select_btn = MagicMock()
            self.multiselect_menu_btn = MagicMock()
            self.update_side_diff = MagicMock()
            self.log_action = MagicMock()
            self.exit_multi_select_mode = MagicMock()

        def _check_not_viewer_mode(self):
            return True

        def _check_head_unchanged(self):
            return True

        def _check_no_unstaged_changes(self):
            return True

        def _check_staged_changes(self):
            return True

        def get_head_sha(self):
            return self.list_widget.item(0).text().split()[0]

        def get_commit_shas(self):
            return [
                self.list_widget.item(i).text().split()[0]
                for i in range(self.list_widget.count())
            ]

        def run_interactive_rebase(self, *args, **kwargs):
            return True

        def load_history(self):
            # Mimic RescanMixin.load_history() restoring old_row clamped
            old_row = self.list_widget.currentRow()
            self.list_widget.clear()
            for sha in self._post_squash_shas:
                self.list_widget.addItem(f"{sha} commit {sha}")
            if self.list_widget.count() > 0:
                new_row = max(0, min(old_row if old_row >= 0 else 0, self.list_widget.count() - 1))
                self.list_widget.setCurrentRow(new_row)


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestSquashSelection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    @patch("lib.app_window.squash_mixin.QMessageBox.information")
    def test_squash_above_selects_resulting_squashed_commit(self, _mock_info):
        # User is on C2 (row 2) and squashes C1 (row 1) into C2 -> C12 sits at row 1.
        host = _SquashHost(
            initial_shas=["C0", "C1", "C2", "C3", "C4"],
            post_squash_shas=["C0p", "C12", "C3", "C4"],
            current_row=2,
        )
        host.perform_squash("C1", "squashed msg")
        self.assertEqual(host.list_widget.currentRow(), 1)
        self.assertTrue(host.list_widget.currentItem().text().startswith("C12 "))

    @patch("lib.app_window.squash_mixin.QMessageBox.information")
    def test_squash_below_selects_resulting_squashed_commit(self, _mock_info):
        # User is on C2 (row 2) and squashes C2 into C3 (row 3) -> C23 sits at row 2.
        host = _SquashHost(
            initial_shas=["C0", "C1", "C2", "C3", "C4"],
            post_squash_shas=["C0p", "C1p", "C23", "C4"],
            current_row=2,
        )
        host.perform_squash("C2", "squashed msg")
        self.assertEqual(host.list_widget.currentRow(), 2)
        self.assertTrue(host.list_widget.currentItem().text().startswith("C23 "))

    @patch("lib.app_window.squash_mixin.QMessageBox.information")
    @patch("lib.app_window.squash_mixin.MultiSquashDialog")
    @patch("lib.app_window.squash_mixin.get_full_commit_message", return_value="msg")
    def test_multi_squash_selects_resulting_squashed_commit(self, _mock_msg, mock_dlg_cls, _mock_info):
        mock_dlg = mock_dlg_cls.return_value
        mock_dlg.exec.return_value = QDialog.Accepted
        mock_dlg.get_message.return_value = "combined msg"

        # User ticked C1, C2, C3 top-to-bottom so current_row was 3 (C3).
        # Resulting squashed commit C123 sits at row 1.
        host = _SquashHost(
            initial_shas=["C0", "C1", "C2", "C3", "C4"],
            post_squash_shas=["C0p", "C123", "C4"],
            current_row=3,
        )
        host.perform_multi_squash(["C1", "C2", "C3"])
        self.assertEqual(host.list_widget.currentRow(), 1)
        self.assertTrue(host.list_widget.currentItem().text().startswith("C123 "))


if __name__ == "__main__":
    unittest.main()
