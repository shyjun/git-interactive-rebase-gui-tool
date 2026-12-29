"""Status-bar version and update-check indicator."""

import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
# Import lib.app_window first, matching the app's import order.
import lib.app_window.helpers  # noqa: F401

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QLabel, QWidget
from lib.app_window.menus_mixin import MenusMixin
from lib.app_window.ui_mixin import UIMixin


class _StatusHarness(QWidget, UIMixin, MenusMixin):
    def __init__(self, local_short="5205107a", local_full=None):
        super().__init__()
        self.start_time_tool_head = local_short
        if local_full is not None:
            self.start_time_tool_full_head = local_full
        elif local_short:
            self.start_time_tool_full_head = (local_short + "0" * 40)[:40]
        else:
            self.start_time_tool_full_head = None
        self.update_label = QLabel(self)
        self.update_label.setVisible(False)
        self._update_status_timer = QTimer(self)
        self._update_status_timer.setSingleShot(True)
        self._update_status_timer.setInterval(UIMixin._UPDATE_STATUS_AUTO_HIDE_MS)
        self._update_status_timer.timeout.connect(self._clear_update_status)


class TestVersionStatus(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.win = _StatusHarness()

    def tearDown(self):
        self.win.close()
        self.win.deleteLater()

    def test_current_version_text(self):
        self.assertEqual(self.win._current_version_text(), "Version: 5205107a")
        self.win.start_time_tool_head = None
        self.assertEqual(self.win._current_version_text(), "Version: unknown")

    def test_auto_hide_interval_is_five_seconds(self):
        self.assertEqual(UIMixin._UPDATE_STATUS_AUTO_HIDE_MS, 5000)
        self.assertEqual(self.win._update_status_timer.interval(), 5000)

    def test_checking_then_idle(self):
        self.win._set_update_status("checking")
        self.assertFalse(self.win.update_label.isHidden())
        self.assertIn("Checking for updates", self.win.update_label.text())
        self.assertFalse(self.win._update_status_timer.isActive())

        self.win._set_update_status("idle")
        self.assertTrue(self.win.update_label.isHidden())
        self.assertEqual(self.win.update_label.text(), "")

    def test_update_available_is_persistent(self):
        self.win._set_update_status("available", "9f3c2d1e" + "a" * 32)
        self.assertFalse(self.win.update_label.isHidden())
        self.assertIn("Update available: 9f3c2d1e", self.win.update_label.text())
        self.assertIn("orange", self.win.update_label.styleSheet())
        self.assertFalse(self.win._update_status_timer.isActive())

    def test_up_to_date_auto_hides_after_timeout(self):
        self.win._set_update_status("up_to_date")
        self.assertFalse(self.win.update_label.isHidden())
        self.assertIn("Up to date", self.win.update_label.text())
        self.assertTrue(self.win._update_status_timer.isActive())

        self.win._update_status_timer.timeout.emit()
        self.assertTrue(self.win.update_label.isHidden())
        self.assertEqual(self.win.update_label.text(), "")

    def test_new_status_cancels_pending_auto_hide(self):
        self.win._set_update_status("up_to_date")
        self.assertTrue(self.win._update_status_timer.isActive())

        self.win._set_update_status("available", "9f3c2d1e")
        self.assertFalse(self.win._update_status_timer.isActive())
        self.assertIn("Update available", self.win.update_label.text())

    def test_failed_check_is_visible_and_persistent(self):
        self.win._set_update_status("failed")
        self.assertFalse(self.win.update_label.isHidden())
        self.assertIn("Update check failed", self.win.update_label.text())
        self.assertFalse(self.win._update_status_timer.isActive())

    def test_restart_required_is_visible_and_persistent(self):
        self.win._set_update_status("restart_required")
        self.assertFalse(self.win.update_label.isHidden())
        self.assertIn("Restart required", self.win.update_label.text())
        self.assertFalse(self.win._update_status_timer.isActive())

    def test_startup_result_up_to_date(self):
        local = "5205107a" + "b" * 32
        self.win.start_time_tool_full_head = local
        self.win._handle_startup_update_result(local)
        self.assertFalse(self.win.update_label.isHidden())
        self.assertIn("Up to date", self.win.update_label.text())
        self.assertTrue(self.win._update_status_timer.isActive())

    def test_startup_result_update_available(self):
        self.win.start_time_tool_full_head = "5205107a" + "b" * 32
        self.win._handle_startup_update_result("9f3c2d1e" + "c" * 32)
        self.assertFalse(self.win.update_label.isHidden())
        self.assertIn("Update available: 9f3c2d1e", self.win.update_label.text())

    def test_startup_result_local_checkout_ahead_is_up_to_date(self):
        local = "5205107a" + "b" * 32
        remote = "9f3c2d1e" + "c" * 32
        self.win.start_time_tool_full_head = local
        self.win._tool_repo_path = os.path.dirname(os.path.dirname(__file__))
        with patch(
            "lib.app_window.menus_mixin.local_contains_remote_commit",
            return_value=True,
        ) as contains:
            self.win._handle_startup_update_result(remote)
        self.assertFalse(self.win.update_label.isHidden())
        self.assertIn("Up to date", self.win.update_label.text())
        contains.assert_called_once_with(
            self.win._tool_repo_path, remote, local)

    def test_startup_result_failure(self):
        self.win._handle_startup_update_result("")
        self.assertFalse(self.win.update_label.isHidden())
        self.assertIn("Update check failed", self.win.update_label.text())

    def test_startup_result_clears_update_in_flight(self):
        self.win._update_in_flight = True
        self.win._handle_startup_update_result("")
        self.assertFalse(self.win._update_in_flight)

    def test_startup_check_skips_when_check_is_already_in_flight(self):
        self.win.browse_mode = False
        self.win._update_in_flight = True
        with patch.object(self.win, "_set_update_status") as set_status:
            self.win._check_updates_on_startup()
        set_status.assert_not_called()
        self.assertTrue(self.win._update_in_flight)


if __name__ == "__main__":
    unittest.main()
