"""Tool checkout/version detection must not walk into a parent project repo."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Import lib.app_window first, matching the app's import order.
import lib.app_window.helpers  # noqa: F401

from lib.git_helpers import detect_tool_checkout, get_tool_install_root


class TestToolCheckoutDetection(unittest.TestCase):
    def test_source_checkout_root_is_detected(self):
        with tempfile.TemporaryDirectory() as root:
            lib_dir = os.path.join(root, "lib")
            os.makedirs(lib_dir)
            os.makedirs(os.path.join(root, ".git"))
            lib_file = os.path.join(lib_dir, "__init__.py")
            open(lib_file, "w").close()

            self.assertEqual(get_tool_install_root(lib_file), root)
            self.assertEqual(detect_tool_checkout(lib_file), root)

    def test_worktree_dot_git_file_is_detected(self):
        with tempfile.TemporaryDirectory() as root:
            lib_dir = os.path.join(root, "lib")
            os.makedirs(lib_dir)
            with open(os.path.join(root, ".git"), "w") as f:
                f.write("gitdir: /tmp/example-worktree\n")
            lib_file = os.path.join(lib_dir, "__init__.py")
            open(lib_file, "w").close()

            self.assertEqual(detect_tool_checkout(lib_file), root)

    def test_venv_install_inside_project_is_not_a_source_checkout(self):
        with tempfile.TemporaryDirectory() as root:
            project = os.path.join(root, "project")
            os.makedirs(os.path.join(project, ".git"))
            site_packages = os.path.join(
                project, ".venv", "lib", "python3.11", "site-packages")
            lib_dir = os.path.join(site_packages, "lib")
            os.makedirs(lib_dir)
            lib_file = os.path.join(lib_dir, "__init__.py")
            open(lib_file, "w").close()

            self.assertEqual(
                get_tool_install_root(lib_file), site_packages)
            self.assertIsNone(detect_tool_checkout(lib_file))


if __name__ == "__main__":
    unittest.main()
