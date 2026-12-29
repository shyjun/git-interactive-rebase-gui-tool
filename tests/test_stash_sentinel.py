"""The no-op stash sentinel must be checked by identity, not equality."""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Import lib.app_window first, matching the app's import order.
import lib.app_window.helpers  # noqa: F401

from lib import git_helpers
from lib.app_window import stash_mixin
from lib.app_window.stash_mixin import StashMixin


class _EqualToEverything:
    """A valid-looking stash SHA that compares equal to every object."""

    def __eq__(self, other):
        return True

    def __getitem__(self, item):
        return "abcdef1234567890"[item]


class _FakeMessageBox:
    events = []

    @classmethod
    def information(cls, parent, title, text, *args, **kwargs):
        cls.events.append(("information", title, text))

    @classmethod
    def critical(cls, parent, title, text, *args, **kwargs):
        cls.events.append(("critical", title, text))


class _Harness(StashMixin):
    def __init__(self):
        self.repo_path = "/tmp/repo"
        self.calls = []

    def _check_not_viewer_mode(self):
        return True

    def save_undo_state(self):
        self.calls.append("save_undo_state")

    def load_history(self):
        self.calls.append("load_history")


class TestStashSentinelIdentity(unittest.TestCase):
    def setUp(self):
        _FakeMessageBox.events = []
        patcher = mock.patch.object(
            stash_mixin, "QMessageBox", _FakeMessageBox)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_equal_but_distinct_stash_sha_is_treated_as_real_stash(self):
        win = _Harness()
        with mock.patch.object(
            git_helpers, "stash_changes",
            return_value=(_EqualToEverything(), ""),
        ):
            win.handle_stash_staged()

        self.assertIn("load_history", win.calls)
        self.assertIn(
            ("information", "Changes Stashed", "Changes stashed as abcdef12."),
            _FakeMessageBox.events,
        )
        self.assertNotIn(
            ("information", "Nothing to Stash", "No changes to stash."),
            _FakeMessageBox.events,
        )

    def test_real_sentinel_still_reports_nothing_to_stash(self):
        win = _Harness()
        with mock.patch.object(
            git_helpers, "stash_changes",
            return_value=(git_helpers.STASH_NOTHING_STASHED, ""),
        ):
            win.handle_stash_staged()

        self.assertNotIn("load_history", win.calls)
        self.assertIn(
            ("information", "Nothing to Stash", "No changes to stash."),
            _FakeMessageBox.events,
        )


if __name__ == "__main__":
    unittest.main()
