"""Tests for the Qt-free startup helpers in :mod:`lib.startup`."""
import unittest

from lib.startup import repo_error_dialog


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


if __name__ == "__main__":
    unittest.main()
