"""Tests for the Qt-free startup helpers in :mod:`lib.startup`."""
import os
import unittest
from unittest import mock

from lib.startup import default_location, repo_error_dialog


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


if __name__ == "__main__":
    unittest.main()
