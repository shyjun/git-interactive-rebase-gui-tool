"""Tests for commit --signoff support (dialog checkbox and Git helpers)."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Import lib.app_window first, matching the app's import order (see other tests
# that import lib.git_helpers).
import lib.app_window.helpers  # noqa: F401
from lib.git_helpers import (
    amend_staged,
    amend_with_head,
    bulk_commit_all,
    commit_staged,
    get_signoff_identity,
)


def _git(cwd, *args):
    return subprocess.run(
        ["git"] + list(args), cwd=cwd, check=True,
        capture_output=True, text=True,
    )


class SignoffRepoFixture(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix="signoff_")
        self.addCleanup(shutil.rmtree, self.repo, True)
        _git(self.repo, "init", "-qb", "main")
        _git(self.repo, "config", "user.name", "Test User")
        _git(self.repo, "config", "user.email", "test@example.com")
        self._write("f.txt", "base\n")
        _git(self.repo, "add", "f.txt")
        _git(self.repo, "commit", "-qm", "initial")

    def _write(self, rel, text):
        with open(os.path.join(self.repo, rel), "w") as f:
            f.write(text)

    def _message(self, ref="HEAD"):
        return _git(self.repo, "log", "-1", "--format=%B", ref).stdout


class TestSignoffIdentity(SignoffRepoFixture):
    def test_identity_comes_from_git_config(self):
        self.assertEqual(
            get_signoff_identity(self.repo),
            "Test User <test@example.com>",
        )

    def test_missing_identity_returns_none(self):
        empty = tempfile.mkdtemp(prefix="signoff_empty_")
        self.addCleanup(shutil.rmtree, empty, True)
        _git(empty, "init", "-qb", "main")
        isolated = {
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "XDG_CONFIG_HOME": empty,
            "HOME": empty,
        }
        with mock.patch.dict(os.environ, isolated):
            self.assertIsNone(get_signoff_identity(empty))


class TestSignoffGitHelpers(SignoffRepoFixture):
    def test_bulk_commit_with_signoff_adds_trailer(self):
        self._write("f.txt", "changed\n")
        ok, detail = bulk_commit_all(
            self.repo, "signed bulk change", ["f.txt"], signoff=True)
        self.assertTrue(ok, detail)
        msg = self._message()
        self.assertIn("signed bulk change", msg)
        self.assertIn("Signed-off-by: Test User <test@example.com>", msg)

    def test_bulk_commit_without_signoff_has_no_trailer(self):
        self._write("f.txt", "changed\n")
        ok, detail = bulk_commit_all(
            self.repo, "unsigned bulk change", ["f.txt"])
        self.assertTrue(ok, detail)
        self.assertNotIn("Signed-off-by:", self._message())

    def test_commit_staged_and_amend_staged_with_signoff(self):
        self._write("f.txt", "staged change\n")
        _git(self.repo, "add", "f.txt")
        self.assertTrue(commit_staged(
            self.repo, "signed staged change", signoff=True))
        self.assertIn(
            "Signed-off-by: Test User <test@example.com>", self._message())

        self._write("f.txt", "amended change\n")
        _git(self.repo, "add", "f.txt")
        self.assertTrue(amend_staged(
            self.repo, "amended signed change", signoff=True))
        self.assertIn(
            "Signed-off-by: Test User <test@example.com>", self._message())

    def test_amend_preserves_other_signoffs_and_does_not_duplicate_same(self):
        self._write("f.txt", "amended\n")
        msg = ("Keep attribution\n\n"
               "Signed-off-by: Other Person <other@example.com>")
        ok, detail = amend_with_head(
            self.repo, ["f.txt"], message=msg, signoff=True)
        self.assertTrue(ok, detail)
        body = self._message()
        self.assertIn("Signed-off-by: Other Person <other@example.com>", body)
        self.assertEqual(
            body.count("Signed-off-by: Test User <test@example.com>"), 1)
        self.assertEqual(body.count("Signed-off-by:"), 2)

        # Amending again with the full message (which now already includes
        # our sign-off) must not add a second copy.
        self._write("f.txt", "amended again\n")
        ok, detail = amend_with_head(
            self.repo, ["f.txt"], message=body, signoff=True)
        self.assertTrue(ok, detail)
        body = self._message()
        self.assertEqual(
            body.count("Signed-off-by: Test User <test@example.com>"), 1)


try:
    from PySide6.QtWidgets import QApplication
    HAS_PYSIDE = True
except ImportError:
    HAS_PYSIDE = False


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestSignoffDialogCheckbox(SignoffRepoFixture):
    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    def test_checkbox_defaults_unchecked_and_reports_state(self):
        from lib.dialogs.commit_message_dialogs import NewCommitMessageDialog

        dlg = NewCommitMessageDialog(
            "Commit", "Message", "msg", repo_path=self.repo,
            show_signoff=True, signoff_default=False,
        )
        self.addCleanup(dlg.deleteLater)
        self.assertIsNotNone(dlg.signoff_checkbox)
        self.assertTrue(dlg.signoff_checkbox.isEnabled())
        self.assertIn("Signed-off-by: Test User <test@example.com>",
                      dlg.signoff_checkbox.text())
        self.assertFalse(dlg.get_signoff())
        dlg.signoff_checkbox.setChecked(True)
        self.assertTrue(dlg.get_signoff())
        self.assertTrue(dlg.is_signoff_checked())

    def test_checkbox_hidden_when_not_requested(self):
        from lib.dialogs.commit_message_dialogs import NewCommitMessageDialog

        dlg = NewCommitMessageDialog("Commit", "Message", "msg")
        self.addCleanup(dlg.deleteLater)
        self.assertIsNone(dlg.signoff_checkbox)
        self.assertFalse(dlg.get_signoff())

    def test_checkbox_disabled_when_identity_missing(self):
        from lib.dialogs.commit_message_dialogs import NewCommitMessageDialog

        with mock.patch(
            "lib.dialogs.commit_message_dialogs.get_signoff_identity",
            return_value=None,
        ):
            dlg = NewCommitMessageDialog(
                "Commit", "Message", "msg", repo_path=self.repo,
                show_signoff=True,
            )
        self.addCleanup(dlg.deleteLater)
        self.assertIsNotNone(dlg.signoff_checkbox)
        self.assertFalse(dlg.signoff_checkbox.isEnabled())
        dlg.signoff_checkbox.setChecked(True)
        self.assertFalse(dlg.get_signoff())

    def test_checkbox_uses_global_default_and_repo_override(self):
        try:
            from PySide6.QtCore import QSettings
        except ImportError:
            self.skipTest("PySide6 not available")
        from lib.dialogs.commit_message_dialogs import NewCommitMessageDialog
        from lib.preferences import Preferences, save_preferences

        settings_dir = tempfile.mkdtemp(prefix="signoff_settings_")
        self.addCleanup(shutil.rmtree, settings_dir, True)
        settings = QSettings(
            os.path.join(settings_dir, "settings.ini"), QSettings.IniFormat)

        with mock.patch(
            "lib.settings_store.tool_settings", return_value=settings,
        ):
            save_preferences(
                settings, Preferences(signoff_default=True), repo_path=self.repo)
            dlg = NewCommitMessageDialog(
                "Commit", "Message", "msg", repo_path=self.repo,
                show_signoff=True,
            )
            self.assertIsNotNone(dlg.signoff_checkbox)
            self.assertTrue(dlg.signoff_checkbox.isChecked())
            self.assertTrue(dlg.get_signoff())
            dlg.deleteLater()

            # Repository override off wins over the global on default.
            save_preferences(
                settings,
                Preferences(signoff_default=True, repo_signoff_override="off"),
                repo_path=self.repo,
            )
            dlg = NewCommitMessageDialog(
                "Commit", "Message", "msg", repo_path=self.repo,
                show_signoff=True,
            )
            self.assertFalse(dlg.signoff_checkbox.isChecked())
            self.assertFalse(dlg.get_signoff())
            dlg.deleteLater()

            # Repository override on wins over the global off default.
            save_preferences(
                settings,
                Preferences(signoff_default=False, repo_signoff_override="on"),
                repo_path=self.repo,
            )
            dlg = NewCommitMessageDialog(
                "Commit", "Message", "msg", repo_path=self.repo,
                show_signoff=True,
            )
            self.assertTrue(dlg.signoff_checkbox.isChecked())
            self.assertTrue(dlg.get_signoff())
            dlg.deleteLater()

    def test_missing_identity_stays_unchecked_even_with_default_on(self):
        from lib.dialogs.commit_message_dialogs import NewCommitMessageDialog

        with mock.patch(
            "lib.dialogs.commit_message_dialogs.get_signoff_identity",
            return_value=None,
        ):
            dlg = NewCommitMessageDialog(
                "Commit", "Message", "msg", repo_path=self.repo,
                show_signoff=True, signoff_default=True,
            )
        self.addCleanup(dlg.deleteLater)
        self.assertFalse(dlg.signoff_checkbox.isChecked())
        self.assertFalse(dlg.signoff_checkbox.isEnabled())
        self.assertFalse(dlg.get_signoff())


if __name__ == "__main__":
    unittest.main()
