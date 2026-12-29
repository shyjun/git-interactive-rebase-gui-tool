"""Update checks must compare the remote against the running (startup) version."""

import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
# Import lib.app_window first, matching the app's import order.
import lib.app_window.helpers  # noqa: F401

from PySide6.QtWidgets import QApplication, QWidget
from lib.app_window.help_dialog import HelpDialog
from lib.app_window.update_mixin import UpdateMixin


class _FakeSignal:
    def __init__(self):
        self.slots = []

    def connect(self, slot):
        self.slots.append(slot)

    def emit(self, *args):
        for slot in list(self.slots):
            slot(*args)


class _FakeWorker:
    instances = []

    def __init__(self, cmd, cwd, timeout=None, progress=False):
        self.cmd = cmd
        self.cwd = cwd
        self.git_finished = _FakeSignal()
        self.git_progress = _FakeSignal()
        _FakeWorker.instances.append(self)

    def start(self):
        pass

    def abort(self):
        pass


class _FakeProgressDialog:
    def __init__(self, *args, **kwargs):
        self.abort_requested = _FakeSignal()

    def exec(self):
        return 0

    def close(self):
        pass


class _FakeUpdateWorker:
    instances = []

    def __init__(self, tool_dir):
        self.tool_dir = tool_dir
        self.update_finished = _FakeSignal()
        _FakeUpdateWorker.instances.append(self)

    def start(self):
        pass


class _UpdateHarness(QWidget, UpdateMixin):
    def __init__(self, running_full, running_short=None):
        super().__init__()
        self.start_time_tool_full_head = running_full
        self.start_time_tool_head = (
            running_short or (running_full[:8] if running_full else None)
        )
        self._update_in_flight = False
        self.statuses = []

    def _set_update_status(self, state, remote_sha=None):
        self.statuses.append((state, remote_sha))


class TestUpdateCheckRunningVersion(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        _FakeWorker.instances.clear()

    def _run_check(self, running_full, disk_full, remote_full,
                   local_contains=False):
        win = _UpdateHarness(running_full)
        self.addCleanup(win.deleteLater)
        statuses = []
        with (
            patch(
                "lib.app_window.update_mixin._is_git_install",
                return_value=True,
            ),
            patch.object(
                win, "_disk_version_sha", return_value=disk_full,
            ),
            patch(
                "lib.app_window.update_mixin.local_contains_remote_commit",
                return_value=local_contains,
            ),
            patch(
                "lib.app_window.update_mixin.GitWorker", _FakeWorker,
            ),
            patch(
                "lib.app_window.update_mixin.ProgressDialog",
                _FakeProgressDialog,
            ),
            patch(
                "lib.app_window.update_mixin.QMessageBox",
            ) as msgbox,
        ):
            win.handle_check_for_updates(
                on_status=lambda state, sha=None: statuses.append(
                    (state, sha)),
            )
            worker = _FakeWorker.instances[-1]
            worker.git_finished.emit(
                True, f"{remote_full}\tHEAD\n", "")
        msgbox.warning.assert_not_called()
        return win, statuses, msgbox.information

    def test_running_version_matching_remote_is_up_to_date(self):
        running = "5205107a" + "0" * 32
        win, statuses, info = self._run_check(running, running, running)

        self.assertEqual(statuses[-1][0], "up_to_date")
        info.assert_called_once()
        title, message = info.call_args[0][1:]
        self.assertEqual(title, "No Updates")
        self.assertIn("5205107a", message)
        self.assertFalse(win._update_in_flight)

    def test_downloaded_update_newer_than_running_requires_restart(self):
        running = "d7198b6" + "1" * 32
        downloaded = "d03f4d61" + "2" * 32
        win, statuses, info = self._run_check(
            running, downloaded, downloaded)

        self.assertEqual(statuses[-1][0], "restart_required")
        info.assert_called_once()
        title, message = info.call_args[0][1:]
        self.assertEqual(title, "Restart Required")
        self.assertEqual(
            message, "Update downloaded — restart to load d03f4d61.")
        self.assertFalse(win._update_in_flight)

    def test_running_version_is_used_even_if_disk_has_newer_commit(self):
        running = "d7198b6" + "1" * 32
        disk = "d03f4d61" + "2" * 32
        remote = "aaaaaaa1" + "3" * 32
        win, statuses, info = self._run_check(running, disk, remote)

        self.assertEqual(statuses[-1][0], "available")
        self.assertEqual(statuses[-1][1], remote)
        info.assert_not_called()

    def test_local_checkout_ahead_of_remote_is_up_to_date(self):
        running = "d7198b6" + "1" * 32
        remote = "aaaaaaa1" + "3" * 32
        win, statuses, info = self._run_check(
            running, running, remote, local_contains=True)

        self.assertEqual(statuses[-1][0], "up_to_date")
        self.assertNotIn("available", [state for state, _ in statuses])
        info.assert_called_once()
        title, message = info.call_args[0][1:]
        self.assertEqual(title, "No Updates")
        self.assertIn("d7198b6", message)
        self.assertFalse(win._update_in_flight)

    def test_self_update_failure_sets_failed_status(self):
        _FakeUpdateWorker.instances.clear()
        win = _UpdateHarness("5205107a" + "0" * 32)
        self.addCleanup(win.deleteLater)
        callback_statuses = []
        with (
            patch(
                "lib.app_window.update_mixin.ProgressDialog",
                _FakeProgressDialog,
            ),
            patch(
                "lib.app_window.update_mixin.SelfUpdateWorker",
                _FakeUpdateWorker,
            ),
            patch("lib.app_window.update_mixin.QMessageBox") as msgbox,
        ):
            win._run_self_update(
                "/tmp/tool",
                on_status=lambda state, sha=None: callback_statuses.append(
                    (state, sha)),
            )
            worker = _FakeUpdateWorker.instances[-1]
            worker.update_finished.emit(False, "update failed")

        self.assertIn(("failed", None), win.statuses)
        self.assertIn(("failed", None), callback_statuses)
        msgbox.critical.assert_called_once()
        self.assertFalse(win._update_in_flight)

    def test_local_ahead_check_is_skipped_for_non_git_installs(self):
        running = "d7198b6" + "1" * 32
        remote = "aaaaaaa1" + "3" * 32
        with patch(
            "lib.app_window.update_mixin.local_contains_remote_commit",
            return_value=True,
        ) as contains:
            win = _UpdateHarness(running)
            self.addCleanup(win.deleteLater)
            statuses = []
            with (
                patch.object(
                    win, "_disk_version_sha", return_value=running),
                patch(
                    "lib.app_window.update_mixin._is_git_install",
                    return_value=False,
                ),
                patch(
                    "lib.app_window.update_mixin.GitWorker", _FakeWorker),
                patch(
                    "lib.app_window.update_mixin.ProgressDialog",
                    _FakeProgressDialog),
                patch(
                    "lib.app_window.update_mixin.QMessageBox"),
            ):
                win.handle_check_for_updates(
                    on_status=lambda state, sha=None: statuses.append(
                        (state, sha)))
                worker = _FakeWorker.instances[-1]
                worker.git_finished.emit(
                    True, f"{remote}\tHEAD\n", "")

        self.assertEqual(statuses[-1][0], "available")
        contains.assert_not_called()


class TestHelpDialogRunningVersion(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_help_uses_parent_startup_version(self):
        parent = QWidget()
        parent.start_time_tool_head = "5205107a"
        self.addCleanup(parent.deleteLater)
        with patch(
            "lib.git_helpers.get_head_sha", return_value="deadbeef"
        ) as live_head:
            dlg = HelpDialog(parent=parent)
            self.addCleanup(dlg.deleteLater)
            self.assertIn("5205107a", dlg.windowTitle())
            self.assertNotIn("deadbeef", dlg.windowTitle())
            live_head.assert_not_called()


if __name__ == "__main__":
    unittest.main()
