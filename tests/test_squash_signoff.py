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
    from PySide6.QtWidgets import QApplication, QDialog, QListWidget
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
        self._write("root.txt", "root\n")
        _git(self.repo, "add", "root.txt")
        _git(self.repo, "commit", "-qm", "Root")
        self.root_sha = _git(self.repo, "rev-parse", "HEAD").stdout.strip()
        self._write("base.txt", "base\n")
        _git(self.repo, "add", "base.txt")
        _git(self.repo, "commit", "-qm", "Base")
        self.base_sha = _git(self.repo, "rev-parse", "HEAD").stdout.strip()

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


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestSquashSignoffWiring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    def _host(self, shas, record_perform=True):
        from lib.app_window.squash_mixin import SquashMixin

        class _Host(SquashMixin):
            def __init__(self, initial_shas):
                self.repo_path = "/tmp/repo"
                self.current_font_size = 10
                self.current_font_family = None
                self.multi_select_mode = True
                self.list_widget = QListWidget()
                for sha in initial_shas:
                    self.list_widget.addItem(f"{sha} commit {sha}")
                self.rebase_calls = []
                self.perform_calls = []
                self.load_history_calls = 0
                self.exit_calls = 0
                self.record_perform = record_perform

            def _check_not_viewer_mode(self):
                return True

            def _check_head_unchanged(self):
                return True

            def _check_no_unstaged_changes(self):
                return True

            def _check_staged_changes(self):
                return True

            def get_commit_count(self):
                return self.list_widget.count()

            def get_commit_shas(self):
                return [
                    self.list_widget.item(i).text().split()[0]
                    for i in range(self.list_widget.count())
                ]

            def get_head_sha(self):
                return self.list_widget.item(0).text().split()[0]

            def perform_squash(self, sha, message, signoff=False):
                if self.record_perform:
                    self.perform_calls.append((sha, message, signoff))
                else:
                    return super().perform_squash(sha, message, signoff=signoff)

            def run_interactive_rebase(self, new_shas, **kwargs):
                self.rebase_calls.append((list(new_shas), kwargs))
                return True

            def load_history(self):
                self.load_history_calls += 1

            def log_action(self, *args):
                pass

            def exit_multi_select_mode(self):
                self.exit_calls += 1

        return _Host(shas)

    @staticmethod
    def _fake_squash_dialog(signoff):
        captured = []

        class _FakeDialog:
            def __init__(self, *args, **kwargs):
                captured.append((args, kwargs))

            def exec(self):
                return QDialog.Accepted

            def get_message(self):
                return "Squashed message"

            def get_signoff(self):
                return signoff

        return _FakeDialog, captured

    @mock.patch(
        "lib.app_window.squash_mixin.get_full_commit_message",
        return_value="message",
    )
    def test_handle_squash_above_passes_signoff_and_repo_path(self, _msg):
        host = self._host(["C0", "C1", "C2"])
        fake_dialog, captured = self._fake_squash_dialog(signoff=True)
        with mock.patch(
            "lib.app_window.squash_mixin.SquashDialog", fake_dialog,
        ):
            host.handle_squash_above(host.list_widget.item(2))
        self.assertEqual(captured[0][1].get("repo_path"), "/tmp/repo")
        self.assertEqual(
            host.perform_calls, [("C1", "Squashed message", True)])

    @mock.patch(
        "lib.app_window.squash_mixin.get_full_commit_message",
        return_value="message",
    )
    def test_handle_squash_below_passes_signoff_and_repo_path(self, _msg):
        host = self._host(["C0", "C1", "C2"])
        fake_dialog, captured = self._fake_squash_dialog(signoff=True)
        with mock.patch(
            "lib.app_window.squash_mixin.SquashDialog", fake_dialog,
        ):
            host.handle_squash_below(host.list_widget.item(0))
        self.assertEqual(captured[0][1].get("repo_path"), "/tmp/repo")
        self.assertEqual(captured[0][1].get("default_radio"), 2)
        self.assertEqual(
            host.perform_calls, [("C0", "Squashed message", True)])

    @mock.patch("lib.app_window.squash_mixin.QMessageBox.information")
    def test_perform_squash_controls_signoff_shas(self, _info):
        host = self._host(["C1", "C0"], record_perform=False)
        host.perform_squash("C1", "squashed message", signoff=True)
        self.assertEqual(
            host.rebase_calls[0][1].get("signoff_shas"), ["C1"])
        self.assertEqual(
            host.rebase_calls[0][1].get("rephrase_map"),
            {"C1": "squashed message"},
        )

        host.rebase_calls.clear()
        host.perform_squash("C1", "squashed message", signoff=False)
        self.assertIsNone(host.rebase_calls[0][1].get("signoff_shas"))

    @mock.patch("lib.app_window.squash_mixin.QMessageBox.information")
    @mock.patch(
        "lib.app_window.squash_mixin.get_full_commit_message",
        return_value="message",
    )
    def test_multi_squash_reads_signoff_and_passes_rephrase_sha(
        self, _msg, _info,
    ):
        host = self._host(["C2", "C1", "C0"], record_perform=False)
        captured = []

        class _FakeMultiDialog:
            def __init__(self, *args, **kwargs):
                captured.append((args, kwargs))

            def exec(self):
                return QDialog.Accepted

            def get_message(self):
                return "Combined message"

            def get_signoff(self):
                return True

        with mock.patch(
            "lib.app_window.squash_mixin.MultiSquashDialog",
            _FakeMultiDialog,
        ):
            host.perform_multi_squash(["C2", "C1", "C0"])

        self.assertEqual(captured[0][1].get("repo_path"), "/tmp/repo")
        rebase_kwargs = host.rebase_calls[0][1]
        self.assertEqual(rebase_kwargs.get("squash_shas"), ["C2", "C1"])
        self.assertEqual(
            rebase_kwargs.get("rephrase_map"),
            {"C2": "Combined message"},
        )
        self.assertEqual(rebase_kwargs.get("signoff_shas"), ["C2"])


class _DummyProgressDialog:
    def __init__(self, *args, **kwargs):
        pass

    def show(self):
        pass

    def close(self):
        pass


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestSquashSignoffIntegration(SquashSignoffRepoFixture):
    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    def _make_harness(self, shas):
        from lib.app_window.rebase_mixin import RebaseMixin
        from lib.app_window.squash_mixin import SquashMixin

        repo = self.repo
        base_sha = self.base_sha

        class _Harness(RebaseMixin, SquashMixin):
            def __init__(self, initial_shas):
                self.repo_path = repo
                self.commit_sha = base_sha
                self._shas = list(initial_shas)
                self.current_font_size = 10
                self.current_font_family = None
                self.multi_select_mode = False
                self.list_widget = QListWidget()
                for sha in initial_shas:
                    self.list_widget.addItem(f"{sha} commit")
                self.load_history_calls = 0
                self.exit_calls = 0

            def save_undo_state(self):
                pass

            def get_commit_shas(self):
                return list(self._shas)

            def get_commit_count(self):
                return len(self._shas)

            def load_history(self):
                self.load_history_calls += 1

            def _abort_rebase_safely(self):
                return True, ""

            def _warn_rebase_abort_failure(self, detail):
                pass

            def _check_not_viewer_mode(self):
                return True

            def _check_head_unchanged(self):
                return True

            def _check_no_unstaged_changes(self):
                return True

            def _check_staged_changes(self):
                return True

            def get_head_sha(self):
                return _git(self.repo_path, "rev-parse", "HEAD").stdout.strip()

            def log_action(self, *args):
                pass

            def exit_multi_select_mode(self):
                self.exit_calls += 1

            def update_side_diff(self):
                pass

        return _Harness(shas)

    def _run_single_squash(self, signoff):
        a_sha = self._commit("a.txt", "Commit A")
        b_sha = self._commit("b.txt", "Commit B")
        harness = self._make_harness([b_sha, a_sha])
        with mock.patch(
            "lib.app_window.squash_mixin.QMessageBox.information"
        ), mock.patch(
            "lib.app_window.rebase_mixin.ProgressDialog",
            _DummyProgressDialog,
        ):
            harness.perform_squash(
                b_sha, "Combined A and B", signoff=signoff)
        message = _git(
            self.repo, "log", "-1", "--format=%B").stdout
        return message

    def test_single_squash_with_signoff_adds_trailer(self):
        message = self._run_single_squash(signoff=True)
        self.assertIn("Combined A and B", message)
        self.assertIn(
            "Signed-off-by: Test User <test@example.com>", message)
        self.assertEqual(
            _git(self.repo, "rev-list", "--count", "HEAD").stdout.strip(),
            "3",
        )
        files = _git(
            self.repo, "show", "--pretty=", "--name-only", "HEAD",
        ).stdout.split()
        self.assertIn("a.txt", files)
        self.assertIn("b.txt", files)

    def test_single_squash_without_signoff_has_no_trailer(self):
        message = self._run_single_squash(signoff=False)
        self.assertIn("Combined A and B", message)
        self.assertNotIn("Signed-off-by:", message)

    def test_multi_squash_with_signoff_adds_trailer(self):
        a_sha = self._commit("a.txt", "Commit A")
        b_sha = self._commit("b.txt", "Commit B")
        c_sha = self._commit("c.txt", "Commit C")
        harness = self._make_harness([c_sha, b_sha, a_sha])
        captured = []

        class _FakeMultiDialog:
            def __init__(self, *args, **kwargs):
                captured.append((args, kwargs))

            def exec(self):
                return QDialog.Accepted

            def get_message(self):
                return "Combined A B C"

            def get_signoff(self):
                return True

        with mock.patch(
            "lib.app_window.squash_mixin.MultiSquashDialog",
            _FakeMultiDialog,
        ), mock.patch(
            "lib.app_window.squash_mixin.QMessageBox.information"
        ), mock.patch(
            "lib.app_window.rebase_mixin.ProgressDialog",
            _DummyProgressDialog,
        ):
            harness.perform_multi_squash([c_sha, b_sha, a_sha])

        self.assertEqual(
            captured[0][1].get("repo_path"), self.repo)
        message = _git(
            self.repo, "log", "-1", "--format=%B").stdout
        self.assertIn("Combined A B C", message)
        self.assertIn(
            "Signed-off-by: Test User <test@example.com>", message)
        self.assertEqual(
            _git(self.repo, "rev-list", "--count", "HEAD").stdout.strip(),
            "3",
        )
        files = _git(
            self.repo, "show", "--pretty=", "--name-only", "HEAD",
        ).stdout.split()
        for name in ("a.txt", "b.txt", "c.txt"):
            self.assertIn(name, files)


if __name__ == "__main__":
    unittest.main()
