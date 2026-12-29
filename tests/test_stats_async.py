"""Stats loading must reuse one timer and not pile up background workers."""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Import lib.app_window first, matching the app's import order.
import lib.app_window.helpers  # noqa: F401

from PySide6.QtCore import Qt
from lib.app_window import rescan_mixin
from lib.app_window.rescan_mixin import RescanMixin


class _FakeSignal:
    def __init__(self):
        self.slots = []

    def connect(self, slot):
        self.slots.append(slot)


class _FakeTimer:
    instances = []

    def __init__(self, parent=None):
        self.parent = parent
        self.interval = None
        self.timeout = _FakeSignal()
        self.active = False
        _FakeTimer.instances.append(self)

    def setInterval(self, interval):
        self.interval = interval

    def start(self):
        self.active = True

    def stop(self):
        self.active = False


class _FakeThread:
    instances = []

    def __init__(self, target=None, daemon=None):
        self.target = target
        self.daemon = daemon
        self.started = False
        _FakeThread.instances.append(self)

    def start(self):
        self.started = True

    def run(self):
        self.target()


class _FakeItem:
    def __init__(self, sha):
        self.sha = sha
        self.data = {}

    def text(self):
        return f"{self.sha} subject"

    def setData(self, role, value):
        self.data[role] = value


class _FakeList:
    def __init__(self, shas):
        self.items = [_FakeItem(sha) for sha in shas]

    def count(self):
        return len(self.items)

    def item(self, index):
        return self.items[index]


class _Harness(RescanMixin):
    def __init__(self):
        self.repo_path = "/tmp/fake-repo"
        self.list_widget = _FakeList(["aaa", "bbb", "ccc", "ddd"])


class TestStatsAsyncLifecycle(unittest.TestCase):
    def setUp(self):
        _FakeTimer.instances = []
        _FakeThread.instances = []
        self.stats_calls = []

        def fake_get_commit_stats(repo_path, start_sha, end_sha):
            self.stats_calls.append((start_sha, end_sha))
            return {start_sha: (1, 2)}

        patchers = [
            mock.patch.object(rescan_mixin, "QTimer", _FakeTimer),
            mock.patch.object(rescan_mixin, "get_commit_stats",
                              fake_get_commit_stats),
            mock.patch("threading.Thread", _FakeThread),
        ]
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_reload_coalesces_to_one_worker_and_reuses_timer(self):
        win = _Harness()
        win._stats_range = ("aaa", "bbb")
        win._load_stats_async()

        self.assertEqual(len(_FakeTimer.instances), 1)
        timer = _FakeTimer.instances[0]
        self.assertTrue(timer.active)
        self.assertEqual(len(_FakeThread.instances), 1)
        first = _FakeThread.instances[0]
        self.assertTrue(first.started)

        # Reload while the first worker is still running: no second thread,
        # same timer instance, and the latest range is remembered.
        win._stats_range = ("ccc", "ddd")
        win._load_stats_async()
        self.assertEqual(len(_FakeTimer.instances), 1)
        self.assertIs(win._stats_timer, timer)
        self.assertEqual(len(_FakeThread.instances), 1)
        self.assertEqual(win._stats_pending_range, ("ccc", "ddd"))

        # The stale worker finishes: its result is discarded and the pending
        # range is started on a single new worker.
        first.run()
        win._poll_stats()
        self.assertEqual(self.stats_calls, [("aaa", "bbb")])
        self.assertEqual(len(_FakeThread.instances), 2)
        self.assertTrue(_FakeThread.instances[1].started)
        self.assertTrue(timer.active)
        # Stale "aaa" stats were not applied.
        self.assertNotIn(Qt.UserRole + 3, win.list_widget.items[0].data)

        # Latest worker finishes: its stats are applied to the matching item.
        _FakeThread.instances[1].run()
        win._poll_stats()
        self.assertEqual(
            self.stats_calls, [("aaa", "bbb"), ("ccc", "ddd")])
        self.assertEqual(
            win.list_widget.items[2].data[Qt.UserRole + 3], (1, 2))
        self.assertFalse(timer.active)
        self.assertEqual(len(_FakeTimer.instances), 1)


if __name__ == "__main__":
    unittest.main()
