"""git rebase must run through GitWorker/ProgressDialog, not block the UI."""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Import lib.app_window first, matching the app's import order.
import lib.app_window.helpers  # noqa: F401

from lib.app_window import reset_mixin
from lib.app_window.reset_mixin import ResetMixin


class _Signal:
    def __init__(self):
        self.slots = []

    def connect(self, slot):
        self.slots.append(slot)

    def emit(self, *args):
        for slot in list(self.slots):
            slot(*args)


class _FakeWorker:
    instances = []
    succeed = True
    stderr = ""

    def __init__(self, cmd, cwd, timeout=30, progress=False):
        self.cmd = list(cmd)
        self.cwd = cwd
        self.timeout = timeout
        self.progress = progress
        self.started = False
        self.git_finished = _Signal()
        self.git_progress = _Signal()
        _FakeWorker.instances.append(self)

    def start(self):
        self.started = True
        self.git_finished.emit(
            type(self).succeed, "", type(self).stderr if not type(self).succeed else "")

    def abort(self):
        pass


class _FakeProgressDialog:
    instances = []

    def __init__(self, title, message, parent=None, abortable=False):
        self.title = title
        self.message = message
        self.parent = parent
        self.closed = False
        _FakeProgressDialog.instances.append(self)

    def exec(self):
        return 0

    def close(self):
        self.closed = True


class _FakeMessageBox:
    Yes = 1
    No = 2
    events = []

    @classmethod
    def question(cls, *args, **kwargs):
        return cls.Yes

    @classmethod
    def information(cls, parent, title, text, *args, **kwargs):
        cls.events.append(("information", title, text))

    @classmethod
    def critical(cls, parent, title, text, *args, **kwargs):
        cls.events.append(("critical", title, text))


class _Harness(ResetMixin):
    def __init__(self):
        self.repo_path = "/tmp/repo"
        self.calls = []
        self.worker = None
        self.head = "oldhead"

    def _check_not_viewer_mode(self):
        return True

    def _check_head_unchanged(self):
        return True

    def _check_no_unstaged_changes(self):
        return True

    def _check_staged_changes(self):
        return True

    def save_undo_state(self):
        self.calls.append("save_undo_state")

    def get_head_sha(self):
        return self.head

    def load_history(self):
        self.calls.append("load_history")

    def log_action(self, target, action, old_head, new_head):
        self.calls.append(("log_action", target, action, old_head, new_head))

    def _abort_rebase_safely(self):
        self.calls.append("abort")
        return True, ""

    def _warn_rebase_abort_failure(self, detail):
        self.calls.append(("warn", detail))

    def _sync_cached_head(self):
        self.calls.append("sync")


class TestRebaseBackground(unittest.TestCase):
    def setUp(self):
        _FakeWorker.instances = []
        _FakeWorker.succeed = True
        _FakeWorker.stderr = ""
        _FakeProgressDialog.instances = []
        _FakeMessageBox.events = []
        for target, fake in (
            ("GitWorker", _FakeWorker),
            ("ProgressDialog", _FakeProgressDialog),
            ("QMessageBox", _FakeMessageBox),
        ):
            patcher = mock.patch.object(reset_mixin, target, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_rebase_success_runs_via_worker(self):
        win = _Harness()
        with mock.patch.object(
            reset_mixin.subprocess, "run",
            side_effect=AssertionError("must not block GUI with subprocess.run"),
        ):
            win.perform_rebase("main")

        self.assertEqual(len(_FakeWorker.instances), 1)
        worker = _FakeWorker.instances[0]
        self.assertTrue(worker.started)
        self.assertEqual(worker.cmd, ["git", "rebase", "main"])
        self.assertEqual(worker.cwd, "/tmp/repo")
        self.assertEqual(len(_FakeProgressDialog.instances), 1)
        self.assertTrue(_FakeProgressDialog.instances[0].closed)
        self.assertIn("save_undo_state", win.calls)
        self.assertIn(("log_action", "main", "rebased onto main",
                       "oldhead", "oldhead"), win.calls)
        self.assertIn("load_history", win.calls)
        self.assertTrue(any(e[0] == "information" and e[1] == "Success"
                            for e in _FakeMessageBox.events))

    def test_rebase_failure_aborts_and_reports_via_worker(self):
        _FakeWorker.succeed = False
        _FakeWorker.stderr = "CONFLICT"
        win = _Harness()
        win.perform_rebase("main")

        self.assertIn("abort", win.calls)
        self.assertIn("sync", win.calls)
        self.assertIn("load_history", win.calls)
        self.assertFalse(
            any(isinstance(c, tuple) and c[0] == "log_action" for c in win.calls))
        critical = [e for e in _FakeMessageBox.events if e[0] == "critical"]
        self.assertEqual(len(critical), 1)
        self.assertIn("CONFLICT", critical[0][2])


if __name__ == "__main__":
    unittest.main()
