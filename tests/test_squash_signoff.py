"""Tests for commit sign-off in squash dialogs and squash operations."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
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
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication
    HAS_PYSIDE = True
except ImportError:
    HAS_PYSIDE = False


class SquashSignoffRepoFixture(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix="squash_signoff_")
        self.addCleanup(shutil.rmtree, self.repo, True)
        _git(self.repo, "init", "-qb", "main")
        _git(self.repo, "config", "user.name", "Test User")
        _git(self.repo, "config", "user.email", "test@example.com")
        self._write("base.txt", "base\n")
        _git(self.repo, "add", "base.txt")
        _git(self.repo, "commit", "-qm", "Base")

    def _write(self, rel, text):
        with open(os.path.join(self.repo, rel), "w") as f:
            f.write(text)

    def _commit(self, filename, subject):
        self._write(filename, subject + "\n")
        _git(self.repo, "add", filename)
        _git(self.repo, "commit", "-qm", subject)
        return _git(self.repo, "rev-parse", "HEAD").stdout.strip()


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestSquashDialogSignoff(SquashSignoffRepoFixture):
    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    def _squash_dialog(self, **kwargs):
        from lib.dialogs.confirmation_dialogs import SquashDialog

        return SquashDialog(
            "aaaaaaa", "Message A", "bbbbbbb", "Message B",
            repo_path=self.repo, **kwargs)

    def _multi_dialog(self, **kwargs):
        from lib.dialogs.confirmation_dialogs import MultiSquashDialog

        return MultiSquashDialog(
            [("aaaaaaa", "Message A"), ("bbbbbbb", "Message B")],
            repo_path=self.repo, **kwargs)

    def test_squash_dialog_signoff_checkbox_reports_state(self):
        dlg = self._squash_dialog(signoff_default=False)
        self.addCleanup(dlg.deleteLater)
        self.assertIsNotNone(dlg.signoff_checkbox)
        self.assertTrue(dlg.signoff_checkbox.isEnabled())
        self.assertIn(
            "Signed-off-by: Test User <test@example.com>",
            dlg.signoff_checkbox.text(),
        )
        self.assertFalse(dlg.is_signoff_checked())
        self.assertFalse(dlg.get_signoff())
        dlg.signoff_checkbox.setChecked(True)
        self.assertTrue(dlg.is_signoff_checked())
        self.assertTrue(dlg.get_signoff())

    def test_multi_squash_dialog_signoff_checkbox_reports_state(self):
        dlg = self._multi_dialog(signoff_default=True)
        self.addCleanup(dlg.deleteLater)
        self.assertIsNotNone(dlg.signoff_checkbox)
        self.assertTrue(dlg.signoff_checkbox.isEnabled())
        self.assertTrue(dlg.is_signoff_checked())
        self.assertTrue(dlg.get_signoff())
        dlg.signoff_checkbox.setChecked(False)
        self.assertFalse(dlg.is_signoff_checked())
        self.assertFalse(dlg.get_signoff())

    def test_dialogs_use_global_default_and_repo_override(self):
        from lib.preferences import Preferences, save_preferences

        settings_dir = tempfile.mkdtemp(prefix="squash_signoff_settings_")
        self.addCleanup(shutil.rmtree, settings_dir, True)
        settings = QSettings(
            os.path.join(settings_dir, "settings.ini"), QSettings.IniFormat)

        with mock.patch(
            "lib.settings_store.tool_settings", return_value=settings,
        ):
            save_preferences(
                settings, Preferences(signoff_default=True),
                repo_path=self.repo)
            squash_dlg = self._squash_dialog()
            multi_dlg = self._multi_dialog()
            self.addCleanup(squash_dlg.deleteLater)
            self.addCleanup(multi_dlg.deleteLater)
            self.assertTrue(squash_dlg.get_signoff())
            self.assertTrue(multi_dlg.get_signoff())

            save_preferences(
                settings,
                Preferences(signoff_default=True, repo_signoff_override="off"),
                repo_path=self.repo,
            )
            squash_dlg = self._squash_dialog()
            multi_dlg = self._multi_dialog()
            self.addCleanup(squash_dlg.deleteLater)
            self.addCleanup(multi_dlg.deleteLater)
            self.assertFalse(squash_dlg.get_signoff())
            self.assertFalse(multi_dlg.get_signoff())

    def test_dialogs_disable_signoff_when_identity_missing(self):
        with mock.patch(
            "lib.dialogs.commit_message_dialogs.get_signoff_identity",
            return_value=None,
        ):
            squash_dlg = self._squash_dialog(signoff_default=True)
            multi_dlg = self._multi_dialog(signoff_default=True)
        self.addCleanup(squash_dlg.deleteLater)
        self.addCleanup(multi_dlg.deleteLater)
        for dlg in (squash_dlg, multi_dlg):
            self.assertFalse(dlg.signoff_checkbox.isEnabled())
            self.assertFalse(dlg.signoff_checkbox.isChecked())
            dlg.signoff_checkbox.setChecked(True)
            self.assertFalse(dlg.get_signoff())


if __name__ == "__main__":
    unittest.main()
