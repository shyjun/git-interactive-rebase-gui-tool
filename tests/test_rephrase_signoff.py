"""Tests for commit --signoff support in the Rephrase Commit flow."""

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


def _git(cwd, *args):
    return subprocess.run(
        ["git"] + list(args), cwd=cwd, check=True,
        capture_output=True, text=True,
    )


try:
    from PySide6.QtWidgets import QApplication, QDialog
    HAS_PYSIDE = True
except ImportError:
    HAS_PYSIDE = False


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestRephraseSignoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix="rephrase_signoff_")
        self.addCleanup(shutil.rmtree, self.repo, True)
        _git(self.repo, "init", "-qb", "main")
        _git(self.repo, "config", "user.name", "Test User")
        _git(self.repo, "config", "user.email", "test@example.com")
        for name, subject in (
            ("root.txt", "Root"),
            ("base.txt", "Base"),
            ("a.txt", "Commit A"),
            ("b.txt", "Commit B"),
        ):
            with open(os.path.join(self.repo, name), "w") as f:
                f.write(subject + "\n")
            _git(self.repo, "add", name)
            _git(self.repo, "commit", "-qm", subject)
        revs = _git(self.repo, "rev-list", "--reverse", "HEAD").stdout.split()
        self.base_sha, self.a_sha, self.b_sha = revs[1], revs[2], revs[3]

    def _run_rephrase(self, commit_sha, shas, new_shas, rephrase_map,
                      signoff_shas=None):
        from lib.app_window.rebase_mixin import RebaseMixin

        class _Harness(RebaseMixin):
            def __init__(self, repo, base_sha, listed_shas):
                self.repo_path = repo
                self.commit_sha = base_sha
                self._shas = listed_shas
                self.load_history_calls = 0

            def save_undo_state(self):
                pass

            def get_commit_shas(self):
                return list(self._shas)

            def load_history(self):
                self.load_history_calls += 1

            def _abort_rebase_safely(self):
                return True, ""

            def _warn_rebase_abort_failure(self, detail):
                pass

        harness = _Harness(self.repo, commit_sha, shas)
        ok = harness.run_interactive_rebase(
            new_shas,
            rephrase_map=rephrase_map,
            signoff_shas=signoff_shas,
            progress_dialog=object(),
        )
        return ok, harness

    def test_rephrase_with_signoff_appends_only_to_target_commit(self):
        ok, harness = self._run_rephrase(
            self.base_sha,
            [self.b_sha, self.a_sha],
            [self.b_sha, self.a_sha],
            {self.a_sha: "Updated A"},
            signoff_shas=[self.a_sha],
        )
        self.assertTrue(ok)
        log = _git(
            self.repo, "log", "--format=%H%x09%s").stdout.splitlines()
        by_subject = {}
        for line in log:
            sha, subject = line.split("\t", 1)
            by_subject[subject] = sha
        self.assertIn("Updated A", by_subject)
        target_msg = _git(
            self.repo, "log", "-1", "--format=%B",
            by_subject["Updated A"]).stdout
        self.assertIn(
            "Signed-off-by: Test User <test@example.com>", target_msg)
        other_msg = _git(
            self.repo, "log", "-1", "--format=%B",
            by_subject["Commit B"]).stdout
        self.assertNotIn("Signed-off-by:", other_msg)
        self.assertEqual(harness.load_history_calls, 0)

    def test_rephrase_empty_head_commit_preserves_empty_commit(self):
        _git(self.repo, "commit", "--allow-empty", "-qm", "Empty subject")
        empty_sha = _git(self.repo, "rev-parse", "HEAD").stdout.strip()

        ok, _harness = self._run_rephrase(
            self.base_sha,
            [empty_sha, self.b_sha, self.a_sha],
            [empty_sha, self.b_sha, self.a_sha],
            {empty_sha: "Updated empty subject"},
        )
        self.assertTrue(ok)
        new_head = _git(self.repo, "rev-parse", "HEAD").stdout.strip()
        self.assertNotEqual(new_head, empty_sha)
        self.assertEqual(
            _git(self.repo, "log", "-1", "--format=%s").stdout.strip(),
            "Updated empty subject",
        )
        self.assertEqual(
            _git(self.repo, "diff", "--name-only",
                 f"{new_head}^", new_head).stdout,
            "",
        )
        self.assertEqual(
            _git(self.repo, "rev-list", "--count", "HEAD").stdout.strip(),
            "5",
        )

    def test_handle_rephrase_enables_signoff_and_allows_only_ticking(self):
        import lib.app_window.commit_ops_mixin as commit_ops_mod
        from lib.app_window.commit_ops_mixin import CommitOpsMixin

        captured = {"dialog_args": None, "perform": []}
        fake_sha = "a" * 40

        class _FakeDialog:
            def __init__(self, *args, **kwargs):
                captured["dialog_args"] = (args, kwargs)

            def exec(self):
                return QDialog.Accepted

            def get_message(self):
                return "unchanged message"

            def get_signoff(self):
                return True

        class _Win(CommitOpsMixin):
            def __init__(self):
                self.repo_path = "/tmp/repo"
                self.current_font_size = 10
                self.current_font_family = None

            def _check_no_unstaged_changes(self):
                return True

            def _check_staged_changes(self):
                return True

            def perform_rephrase(self, sha, new_message, signoff=False):
                captured["perform"].append((sha, new_message, signoff))

        class _Item:
            def text(self):
                return f"{fake_sha} subject"

        with mock.patch.object(
            commit_ops_mod, "NewCommitMessageDialog", _FakeDialog,
        ), mock.patch.object(
            commit_ops_mod, "get_full_commit_message",
            return_value="unchanged message",
        ):
            _Win().handle_rephrase(_Item())

        args, kwargs = captured["dialog_args"]
        self.assertTrue(kwargs.get("show_signoff"))
        self.assertEqual(kwargs.get("repo_path"), "/tmp/repo")
        self.assertEqual(
            captured["perform"],
            [(fake_sha, "unchanged message", True)],
        )


if __name__ == "__main__":
    unittest.main()
