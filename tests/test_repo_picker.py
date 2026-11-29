"""Tests for the interactive repository picker."""
import os
import tempfile
import unittest
from unittest import mock

from lib import repo_picker


class TestIsPickable(unittest.TestCase):
    def test_pickable_kinds(self):
        for kind in ("not-repo", "missing-dir", "bare-repo"):
            self.assertTrue(repo_picker.is_pickable(kind), kind)

    def test_git_missing_is_not_pickable(self):
        self.assertFalse(repo_picker.is_pickable("git-missing"))


class TestStartDir(unittest.TestCase):
    def test_existing_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(repo_picker._start_dir(directory, "not-repo"), directory)

    def test_missing_directory_falls_back_to_home(self):
        self.assertEqual(
            repo_picker._start_dir("/definitely/not/here", "missing-dir"),
            os.path.expanduser("~"),
        )

    def test_bare_repo_uses_parent(self):
        with tempfile.TemporaryDirectory() as directory:
            bare = os.path.join(directory, "repo.git")
            os.makedirs(bare)
            self.assertEqual(repo_picker._start_dir(bare, "bare-repo"), directory)


class TestAsWorktree(unittest.TestCase):
    def test_dot_git_maps_to_parent(self):
        with tempfile.TemporaryDirectory() as directory:
            git_dir = os.path.join(directory, ".git")
            os.makedirs(git_dir)
            self.assertEqual(repo_picker._as_worktree(git_dir), directory)

    def test_regular_path_is_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(repo_picker._as_worktree(directory), directory)


class TestRecoverRepository(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.start = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def _recover(self, picks, results):
        with mock.patch.object(repo_picker, "pick_repository", side_effect=picks) as picker:
            with mock.patch.object(repo_picker, "validate_repo", side_effect=results) as validate:
                with mock.patch.object(repo_picker, "QMessageBox") as message_box:
                    ok, root = repo_picker.recover_repository(self.start, "not-repo")
        return ok, root, picker, validate, message_box

    def test_first_pick_is_valid(self):
        ok, root, picker, validate, message_box = self._recover(
            ["/repo"], [(True, "/repo", "", "")],
        )
        self.assertTrue(ok)
        self.assertEqual(root, "/repo")
        picker.assert_called_once_with(self.start)
        message_box.warning.assert_not_called()

    def test_invalid_pick_warns_and_reopens(self):
        ok, root, picker, validate, message_box = self._recover(
            ["/bad", "/good"],
            [(False, "/bad", "not-repo", "nope"), (True, "/good", "", "")],
        )
        self.assertTrue(ok)
        self.assertEqual(root, "/good")
        self.assertEqual(picker.call_count, 2)
        self.assertEqual(picker.call_args_list[1].args[0], "/bad")
        message_box.warning.assert_called_once()

    def test_cancel_returns_false(self):
        ok, root, picker, validate, message_box = self._recover([""], [])
        self.assertFalse(ok)
        self.assertEqual(root, self.start)
        validate.assert_not_called()
        message_box.warning.assert_not_called()


if __name__ == "__main__":
    unittest.main()
