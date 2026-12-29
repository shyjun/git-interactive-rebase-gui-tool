"""Tests for the Qt-free startup helpers in :mod:`lib.startup`."""
import ast
import io
import os
import subprocess
import sys
import unittest
from unittest import mock

from lib.startup import default_location, repo_error_dialog

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)


class TestRepoErrorDialog(unittest.TestCase):
    def test_git_missing(self):
        title, body = repo_error_dialog("git-missing", "git is not installed")
        self.assertEqual(title, "Git not found")
        self.assertIn("git is not installed", body)
        self.assertIn("Install git", body)

    def test_not_a_repo(self):
        title, body = repo_error_dialog("not-repo", "'/x' is not a valid git repository.")
        self.assertEqual(title, "Not a Git Repository")
        self.assertIn("'/x'", body)
        self.assertIn("inside a git repository", body)

    def test_missing_directory(self):
        title, body = repo_error_dialog("missing-dir", "'/nope' does not exist.")
        self.assertEqual(title, "Directory not found")
        self.assertIn("'/nope'", body)
        self.assertIn("-C/--location", body)

    def test_bare_repository(self):
        title, body = repo_error_dialog("bare-repo", "'/repo.git' is bare.")
        self.assertEqual(title, "Bare Repository")
        self.assertIn("working tree", body)


class TestDefaultLocation(unittest.TestCase):
    def test_uses_current_directory(self):
        with mock.patch("lib.startup.os.getcwd", return_value="/work/repo"):
            self.assertEqual(default_location(), "/work/repo")

    def test_falls_back_to_pwd_when_cwd_is_gone(self):
        with mock.patch("lib.startup.os.getcwd", side_effect=OSError("deleted")):
            with mock.patch.dict(os.environ, {"PWD": "/work/repo"}):
                self.assertEqual(default_location(), "/work/repo")

    def test_falls_back_to_home_without_pwd(self):
        with mock.patch("lib.startup.os.getcwd", side_effect=OSError("deleted")):
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("PWD", None)
                self.assertEqual(default_location(), os.path.expanduser("~"))


class TestReportRepoError(unittest.TestCase):
    def _entry(self):
        import git_interactive_rebase as entry
        return entry

    def test_headless_writes_error_via_log(self):
        entry = self._entry()
        stdout = io.StringIO()
        with mock.patch.object(entry, "QMessageBox") as message_box:
            with mock.patch("sys.stdout", stdout):
                entry._report_repo_error("not-repo", "not a repo", allow_gui=False)
        message_box.critical.assert_not_called()
        self.assertIn("not a repo", stdout.getvalue())

    def test_gui_uses_dialog(self):
        entry = self._entry()
        with mock.patch.object(entry, "QMessageBox") as message_box:
            with mock.patch.object(entry, "_log"):
                entry._report_repo_error("not-repo", "not a repo", allow_gui=True)
        message_box.critical.assert_called_once()


class TestBackgroundChildArgv(unittest.TestCase):
    def _argv(self, argv, repo_path=None):
        import git_interactive_rebase as entry
        return entry._background_child_argv(argv, repo_path)

    def test_appends_no_fork(self):
        self.assertEqual(self._argv(["tool"]), ["tool", "--no-fork"])

    def test_keeps_positionals(self):
        self.assertEqual(
            self._argv(["tool", "branch"]),
            ["tool", "branch", "--no-fork"],
        )

    def test_inserts_before_double_dash(self):
        self.assertEqual(
            self._argv(["tool", "--", "pos"]),
            ["tool", "--no-fork", "--", "pos"],
        )

    def test_adds_picked_repo(self):
        self.assertEqual(
            self._argv(["tool"], "/repo"),
            ["tool", "-C", "/repo", "--no-fork"],
        )

    def test_adds_picked_repo_before_double_dash(self):
        self.assertEqual(
            self._argv(["tool", "--", "pos"], "/repo"),
            ["tool", "-C", "/repo", "--no-fork", "--", "pos"],
        )


class TestPreForkValidation(unittest.TestCase):
    """The repo check must run in the launcher process, not the detached child."""

    def test_repo_validation_happens_before_fork(self):
        path = os.path.join(ROOT, "git_interactive_rebase.py")
        with open(path, encoding="utf-8") as handle:
            tree = ast.parse(handle.read(), filename=path)
        validate_line = fork_line = None
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "validate_repo"
            ):
                validate_line = node.lineno
            if isinstance(node, ast.If) and "args.no_fork" in ast.unparse(node.test):
                fork_line = node.lineno
        self.assertIsNotNone(validate_line, "main() must call validate_repo")
        self.assertIsNotNone(fork_line, "main() must keep the background-fork guard")
        self.assertLess(
            validate_line, fork_line,
            "validate_repo() must run before the background fork so failures exit non-zero",
        )


class TestStartupStashResult(unittest.TestCase):
    def _classify(self, stash_sha, stash_err=""):
        import git_interactive_rebase as entry
        with mock.patch.object(entry, "_log"):
            return entry._classify_startup_stash_result(stash_sha, stash_err)

    def test_nothing_stashed_sentinel_is_normalized_to_none(self):
        from lib.git_helpers import STASH_NOTHING_STASHED

        managed, ack, err = self._classify(STASH_NOTHING_STASHED)
        self.assertIsNone(managed)
        self.assertIsNone(err)
        self.assertEqual(ack[0], "info")
        self.assertEqual(ack[1], "No Changes Stashed")

    def test_real_stash_sha_is_kept(self):
        sha = "abcdef1234567890"
        managed, ack, err = self._classify(sha)
        self.assertEqual(managed, sha)
        self.assertIsNone(err)
        self.assertEqual(ack[1], "Stash Successful")
        self.assertIn(sha[:8], ack[2])

    def test_stash_failure_returns_detail(self):
        managed, ack, err = self._classify(None, "boom")
        self.assertIsNone(managed)
        self.assertIsNone(ack)
        self.assertEqual(err, "\n\nboom")


class TestCliWithoutPySide6(unittest.TestCase):
    """--version and --update must work even when PySide6 is not installed."""

    def test_update_cli_catches_unexpected_update_exception(self):
        code = (
            "import sys; sys.modules['PySide6'] = None; "
            "sys.argv = ['git_interactive_rebase.py', '--update']; "
            "import lib.git_helpers; "
            "lib.git_helpers.perform_self_update = "
            "lambda d, report=None: (_ for _ in ()).throw("
            "RuntimeError('assets missing')); "
            "import git_interactive_rebase; git_interactive_rebase.main()"
        )
        res = subprocess.run(
            [sys.executable, "-c", code],
            cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(res.returncode, 1)
        self.assertIn("Update failed: assets missing", res.stdout)
        self.assertNotIn("Traceback", res.stderr)

    def test_version_and_update_do_not_require_pyside6(self):
        import subprocess
        # Block PySide6 import via sys.modules['PySide6'] = None in a fresh interpreter
        for flag, stub in (
            ("--version", ""),
            ("--update", "import lib.git_helpers; lib.git_helpers.perform_self_update = lambda d, report=None: (True, 'up-to-date'); "),
        ):
            code = (
                "import sys; sys.modules['PySide6'] = None; "
                f"sys.argv = ['git_interactive_rebase.py', '{flag}']; "
                f"{stub}"
                "import git_interactive_rebase; git_interactive_rebase.main()"
            )
            res = subprocess.run(
                [sys.executable, "-c", code],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, f"{flag} failed without PySide6: {res.stderr}")


if __name__ == "__main__":
    unittest.main()
