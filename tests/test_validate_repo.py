"""Tests for :func:`lib.git_helpers.repo.validate_repo`."""
import os
import subprocess
import tempfile
import unittest
from unittest import mock

from lib.git_helpers.repo import validate_repo


def _git(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


class TestValidateRepo(unittest.TestCase):
    def test_worktree_repo_returns_toplevel(self):
        with tempfile.TemporaryDirectory() as repo:
            _git("init", cwd=repo)
            ok, root, kind, message = validate_repo(repo)
        self.assertTrue(ok, message)
        self.assertEqual(os.path.realpath(root), os.path.realpath(repo))
        self.assertEqual(kind, "")
        self.assertEqual(message, "")

    def test_subdirectory_resolves_to_toplevel(self):
        with tempfile.TemporaryDirectory() as repo:
            _git("init", cwd=repo)
            subdir = os.path.join(repo, "src", "nested")
            os.makedirs(subdir)
            ok, root, kind, message = validate_repo(subdir)
        self.assertTrue(ok, message)
        self.assertEqual(os.path.realpath(root), os.path.realpath(repo))

    def test_plain_directory_is_not_a_repo(self):
        with tempfile.TemporaryDirectory() as directory:
            ok, root, kind, message = validate_repo(directory)
        self.assertFalse(ok)
        self.assertEqual(root, directory)
        self.assertEqual(kind, "not-repo")
        self.assertIn(directory, message)

    def test_missing_directory(self):
        missing = os.path.join(tempfile.gettempdir(), "git-rebase-gui-does-not-exist")
        ok, root, kind, message = validate_repo(missing)
        self.assertFalse(ok)
        self.assertEqual(root, missing)
        self.assertEqual(kind, "missing-dir")
        self.assertIn("does not exist", message)

    def test_bare_repository(self):
        with tempfile.TemporaryDirectory() as repo:
            _git("init", "--bare", cwd=repo)
            ok, root, kind, message = validate_repo(repo)
        self.assertFalse(ok)
        self.assertEqual(kind, "bare-repo")
        self.assertIn("bare", message)
        self.assertIn("working tree", message)

    def test_git_dir_inside_worktree_is_not_misreported_as_bare(self):
        with tempfile.TemporaryDirectory() as repo:
            _git("init", cwd=repo)
            ok, root, kind, message = validate_repo(os.path.join(repo, ".git"))
        self.assertFalse(ok)
        self.assertEqual(kind, "not-repo")

    def test_missing_git_binary(self):
        with tempfile.TemporaryDirectory() as directory:
            with mock.patch(
                "lib.git_helpers.repo.subprocess.run",
                side_effect=FileNotFoundError,
            ):
                ok, root, kind, message = validate_repo(directory)
        self.assertFalse(ok)
        self.assertEqual(kind, "git-missing")
        self.assertIn("not installed", message)


if __name__ == "__main__":
    unittest.main()
