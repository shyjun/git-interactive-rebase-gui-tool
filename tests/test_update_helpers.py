import unittest
import sys
import os
import shlex
import tempfile
import shutil
import subprocess
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
# Import lib.app_window first, matching the app's import order: importing
# lib.git_helpers first hits a package-init cycle (git_helpers -> core ->
# app_window.helpers -> app_window.__init__ -> init_mixin -> git_helpers).
import lib.app_window.helpers  # noqa: F401
from lib.git_helpers import (
    _detect_default_branch,
    _shas_match,
    build_update_command,
    local_contains_remote_commit,
    perform_self_update,
)


class TestShasMatch(unittest.TestCase):
    def test_matches_exact_and_abbreviated_shas(self):
        full = "5205107a" + "b" * 32
        self.assertTrue(_shas_match(full, full))
        self.assertTrue(_shas_match(full, full[:8]))
        self.assertTrue(_shas_match(full[:8], full))
        self.assertFalse(_shas_match(full, "9f3c2d1e" + "c" * 32))
        self.assertFalse(_shas_match(full, ""))
        self.assertFalse(_shas_match(None, full))


class TestBuildUpdateCommand(unittest.TestCase):

    def test_pip_install_command(self):
        # bab67e3 switched build_update_command to sys.executable + -m.
        self.assertEqual(build_update_command("/some/dir", is_pip=True),
                         f"{shlex.quote(sys.executable)} -m git_interactive_rebase --update")

    def test_git_install_command(self):
        self.assertEqual(
            build_update_command("/path/to/tool", is_pip=False),
            f"{shlex.quote(sys.executable)} /path/to/tool/git_interactive_rebase.py --update")


class TestDetectDefaultBranch(unittest.TestCase):
    def test_git_commands_have_timeouts_and_default_branch_resolves(self):
        calls = []

        def fake_run(cwd, args, timeout=60):
            calls.append((list(args), timeout))
            if args[:3] == ["git", "remote", "-v"]:
                return False, "", "timed out"
            if "--abbrev-ref" in args:
                return True, "origin/main\n", ""
            return False, "", "missing"

        with mock.patch(
            "lib.git_helpers.update._run_capture", side_effect=fake_run):
            remote, branch = _detect_default_branch("/tmp/repo")

        self.assertEqual((remote, branch), ("origin", "main"))
        self.assertTrue(calls)
        self.assertTrue(all(timeout is not None for _, timeout in calls))

    def test_timeouts_fall_back_safely(self):
        def fake_run(cwd, args, timeout=60):
            return False, "", "Command timed out"

        with mock.patch(
            "lib.git_helpers.update._run_capture", side_effect=fake_run):
            self.assertEqual(
                _detect_default_branch("/tmp/repo"), ("origin", "master"))


class TestPerformSelfUpdate(unittest.TestCase):
    """Exercises the git-clone update path using a bare remote."""

    def setUp(self):
        # Bare repo acts as the remote origin.
        self.remote = tempfile.mkdtemp()
        self._git(self.remote, "init", "--bare", "-q")

        # The tool lives in a clone of that remote.
        self.tool = tempfile.mkdtemp()
        subprocess.run(["git", "clone", "-q", self.remote, self.tool],
                       check=True, capture_output=True, text=True)
        for repo in (self.remote, self.tool):
            subprocess.run(["git", "config", "user.email", "t@t.com"], cwd=repo,
                           check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "t"], cwd=repo,
                           check=True, capture_output=True)

    def tearDown(self):
        shutil.rmtree(self.remote, ignore_errors=True)
        shutil.rmtree(self.tool, ignore_errors=True)

    def _git(self, repo, *args):
        subprocess.run(["git"] + list(args), cwd=repo, check=True,
                       capture_output=True, text=True)

    def _publish_first_commit(self):
        """Commits an initial version in the tool clone and pushes it."""
        with open(os.path.join(self.tool, "file.txt"), "w") as f:
            f.write("one\n")
        self._git(self.tool, "add", ".")
        self._git(self.tool, "commit", "-qm", "first")
        self._git(self.tool, "push", "-q", "origin", "master")

    def _publish_new_commit(self):
        """Publishes a newer commit on the remote via a scratch clone."""
        scratch = tempfile.mkdtemp()
        try:
            subprocess.run(["git", "clone", "-q", self.remote, scratch],
                           check=True, capture_output=True, text=True)
            subprocess.run(["git", "config", "user.email", "t@t.com"], cwd=scratch,
                           check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "t"], cwd=scratch,
                           check=True, capture_output=True)
            with open(os.path.join(scratch, "file.txt"), "w") as f:
                f.write("one\ntwo\n")
            self._git(scratch, "add", ".")
            self._git(scratch, "commit", "-qm", "second")
            self._git(scratch, "push", "-q", "origin", "master")
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_clean_tree_behind_remote_updates(self):
        self._publish_first_commit()
        self._publish_new_commit()

        ok, message = perform_self_update(self.tool)
        self.assertTrue(ok, message)
        self.assertIn("Update complete", message)
        with open(os.path.join(self.tool, "file.txt")) as f:
            self.assertIn("two", f.read())

    def test_dirty_tree_aborts_without_changes(self):
        self._publish_first_commit()
        self._publish_new_commit()

        with open(os.path.join(self.tool, "file.txt"), "w") as f:
            f.write("LOCAL EDIT\n")

        ok, message = perform_self_update(self.tool)
        self.assertFalse(ok)
        self.assertIn("uncommitted changes", message)
        with open(os.path.join(self.tool, "file.txt")) as f:
            self.assertIn("LOCAL EDIT", f.read())

    def test_up_to_date_reports_latest(self):
        self._publish_first_commit()

        ok, message = perform_self_update(self.tool)
        self.assertTrue(ok)
        self.assertIn("latest version", message)

    def test_local_contains_remote_commit_detects_ancestry(self):
        self._publish_first_commit()
        remote_tip = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=self.tool, check=True,
            capture_output=True, text=True,
        ).stdout.strip()

        with open(os.path.join(self.tool, "local.txt"), "w") as f:
            f.write("unpushed local work\n")
        self._git(self.tool, "add", ".")
        self._git(self.tool, "commit", "-qm", "local work")
        local_tip = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=self.tool, check=True,
            capture_output=True, text=True,
        ).stdout.strip()

        self.assertTrue(
            local_contains_remote_commit(self.tool, remote_tip, local_tip))
        self.assertFalse(
            local_contains_remote_commit(self.tool, local_tip, remote_tip))
        self.assertIsNone(
            local_contains_remote_commit(self.tool, "0" * 40, local_tip))
        self.assertIsNone(
            local_contains_remote_commit(self.tool, remote_tip, ""))

    def test_unknown_local_containment_stops_self_update(self):
        self._publish_first_commit()
        with open(os.path.join(self.tool, "local.txt"), "w") as f:
            f.write("unpushed local work\n")
        self._git(self.tool, "add", ".")
        self._git(self.tool, "commit", "-qm", "local work")
        local_tip = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=self.tool, check=True,
            capture_output=True, text=True,
        ).stdout.strip()

        with mock.patch(
            "lib.git_helpers.update.local_contains_remote_commit",
            return_value=None,
        ):
            ok, message = perform_self_update(self.tool)

        self.assertFalse(ok)
        self.assertIn("Could not determine", message)
        self.assertEqual(
            subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=self.tool, check=True,
                capture_output=True, text=True,
            ).stdout.strip(),
            local_tip,
        )
        self.assertTrue(os.path.exists(os.path.join(self.tool, "local.txt")))

    def test_unknown_fast_forward_ancestry_stops_self_update(self):
        self._publish_first_commit()
        self._publish_new_commit()
        before = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=self.tool, check=True,
            capture_output=True, text=True,
        ).stdout.strip()

        with (
            mock.patch(
                "lib.git_helpers.update.local_contains_remote_commit",
                return_value=False,
            ),
            mock.patch(
                "lib.git_helpers.update._ancestry_state",
                return_value="unknown",
            ),
        ):
            ok, message = perform_self_update(self.tool)

        self.assertFalse(ok)
        self.assertIn("Could not determine", message)
        self.assertEqual(
            subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=self.tool, check=True,
                capture_output=True, text=True,
            ).stdout.strip(),
            before,
        )
        with open(os.path.join(self.tool, "file.txt")) as f:
            self.assertEqual(f.read(), "one\n")

    def test_local_ahead_of_remote_is_not_reset(self):
        self._publish_first_commit()
        with open(os.path.join(self.tool, "local.txt"), "w") as f:
            f.write("unpushed local work\n")
        self._git(self.tool, "add", ".")
        self._git(self.tool, "commit", "-qm", "local work")
        local_tip = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=self.tool, check=True,
            capture_output=True, text=True,
        ).stdout.strip()

        ok, message = perform_self_update(self.tool)
        self.assertTrue(ok, message)
        self.assertIn("latest version", message)
        self.assertEqual(
            subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=self.tool, check=True,
                capture_output=True, text=True,
            ).stdout.strip(),
            local_tip,
        )
        self.assertTrue(
            os.path.exists(os.path.join(self.tool, "local.txt")))

    def test_diverged_checkout_is_not_reset(self):
        self._publish_first_commit()
        with open(os.path.join(self.tool, "local.txt"), "w") as f:
            f.write("unpushed local work\n")
        self._git(self.tool, "add", ".")
        self._git(self.tool, "commit", "-qm", "local work")
        local_tip = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=self.tool, check=True,
            capture_output=True, text=True,
        ).stdout.strip()

        # Advance the remote independently so local and remote diverge.
        self._publish_new_commit()

        ok, message = perform_self_update(self.tool)
        self.assertFalse(ok)
        self.assertIn("diverged", message)
        self.assertEqual(
            subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=self.tool, check=True,
                capture_output=True, text=True,
            ).stdout.strip(),
            local_tip,
        )
        self.assertTrue(os.path.exists(os.path.join(self.tool, "local.txt")))
        with open(os.path.join(self.tool, "file.txt")) as f:
            self.assertEqual(f.read(), "one\n")

    def test_report_callback_receives_progress_lines_in_order(self):
        self._publish_first_commit()
        self._publish_new_commit()

        lines = []
        ok, message = perform_self_update(self.tool, report=lines.append)
        self.assertTrue(ok, message)
        self.assertTrue(lines[0].startswith("Current version: "), lines)
        self.assertTrue(lines[1].startswith("Fetching latest version from "), lines)
        self.assertTrue(lines[2].startswith("Latest version: "), lines)
        self.assertEqual(lines[3], "Updating...")

    def test_report_up_to_date_skips_updating_line(self):
        self._publish_first_commit()

        lines = []
        ok, message = perform_self_update(self.tool, report=lines.append)
        self.assertTrue(ok, message)
        self.assertEqual(len(lines), 3, lines)
        self.assertNotIn("Updating...", lines)

    def test_pip_update_reports_version_metadata_write_failure(self):
        import lib.git_helpers.update as update_mod

        with tempfile.TemporaryDirectory() as tool_dir:
            responses = [
                (True, "", ""),  # pip install
                (True, "abc12345\tHEAD\n", ""),  # ls-remote
            ]
            with (
                mock.patch.object(
                    update_mod, "_read_version_sha", return_value=""),
                mock.patch.object(
                    update_mod, "_run_capture",
                    side_effect=responses),
                mock.patch.object(
                    update_mod, "_write_app_version",
                    side_effect=RuntimeError("assets missing")),
            ):
                ok, message = perform_self_update(tool_dir)

        self.assertFalse(ok)
        self.assertIn("version metadata", message)
        self.assertIn("assets missing", message)

    def test_report_silent_on_dirty_tree(self):
        self._publish_first_commit()

        with open(os.path.join(self.tool, "file.txt"), "w") as f:
            f.write("LOCAL EDIT\n")

        lines = []
        ok, message = perform_self_update(self.tool, report=lines.append)
        self.assertFalse(ok)
        self.assertEqual(lines, [])


if __name__ == "__main__":
    unittest.main()
