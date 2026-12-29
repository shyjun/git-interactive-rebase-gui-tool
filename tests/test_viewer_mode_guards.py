"""History-mutating handlers must refuse operations in viewer mode."""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Import lib.app_window first, matching the app's import order.
import lib.app_window.helpers  # noqa: F401

from lib.app_window import reset_mixin, stash_mixin
from lib.app_window.reset_mixin import ResetMixin
from lib.app_window.stash_mixin import StashMixin


class _DeniedReset(ResetMixin):
    def __init__(self):
        self.guard_calls = 0

    def _check_not_viewer_mode(self):
        self.guard_calls += 1
        return False


class _DeniedStash(StashMixin):
    def __init__(self):
        self.guard_calls = 0

    def _check_not_viewer_mode(self):
        self.guard_calls += 1
        return False


class TestViewerModeGuards(unittest.TestCase):
    def test_rebase_handlers_refuse_in_viewer_mode(self):
        win = _DeniedReset()
        with (
            mock.patch.object(reset_mixin, "QMessageBox") as msgbox,
            mock.patch.object(reset_mixin, "RefTargetDialog") as ref_dialog,
        ):
            self.assertIsNone(win.handle_git_rebase_master())
            self.assertIsNone(win.handle_git_rebase_main())
            self.assertIsNone(win.handle_git_rebase_custom())
            self.assertIsNone(win.perform_rebase("main"))
        self.assertEqual(win.guard_calls, 4)
        msgbox.question.assert_not_called()
        ref_dialog.assert_not_called()

    def test_staged_and_stash_handlers_refuse_in_viewer_mode(self):
        win = _DeniedStash()
        handlers = [
            "handle_staged_changes",
            "handle_commit_staged_selectively",
            "handle_commit_staged",
            "handle_unstage_all",
            "handle_discard_staged",
            "handle_amend_staged",
            "handle_stash_staged",
            "handle_stage_files",
        ]
        with mock.patch.object(stash_mixin, "QMessageBox") as msgbox:
            for name in handlers:
                with self.subTest(handler=name):
                    self.assertIsNone(getattr(win, name)())
        self.assertEqual(win.guard_calls, len(handlers))
        msgbox.assert_not_called()


if __name__ == "__main__":
    unittest.main()
