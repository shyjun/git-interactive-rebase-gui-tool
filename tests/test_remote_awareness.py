"""Multi-remote awareness: upstream resolution, push target, reset, branches."""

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

try:
    from PySide6.QtWidgets import QApplication, QDialog
    HAS_PYSIDE = True
except ImportError:
    HAS_PYSIDE = False


def _git(cwd, *args):
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True,
    )


class MultiRemoteFixture(unittest.TestCase):
    """Repo with origin (fork), upstream (canonical), and main tracking upstream."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="remote_awareness_")
        self.addCleanup(shutil.rmtree, self.root, True)
        self.origin = os.path.join(self.root, "origin.git")
        self.upstream = os.path.join(self.root, "upstream.git")
        self.repo = os.path.join(self.root, "work")
        os.makedirs(self.repo)
        subprocess.run(["git", "init", "-q", "--bare", self.origin], check=True)
        subprocess.run(["git", "init", "-q", "--bare", self.upstream], check=True)
        _git(self.repo, "init", "-qb", "main")
        _git(self.repo, "config", "user.name", "Test User")
        _git(self.repo, "config", "user.email", "test@example.com")
        with open(os.path.join(self.repo, "base.txt"), "w") as fh:
            fh.write("base\n")
        _git(self.repo, "add", "base.txt")
        _git(self.repo, "commit", "-qm", "base")
        self.base_sha = self._sha("HEAD")
        _git(self.repo, "remote", "add", "origin", self.origin)
        _git(self.repo, "remote", "add", "upstream", self.upstream)
        _git(self.repo, "push", "-q", "origin", "main")
        _git(self.repo, "push", "-q", "upstream", "main")
        _git(self.repo, "branch", "--set-upstream-to=upstream/main", "main")

    def _sha(self, ref):
        return _git(
            self.repo, "rev-parse", "--verify", ref).stdout.strip()

    def _short(self, ref):
        return _git(
            self.repo, "rev-parse", "--short", "--verify", ref).stdout.strip()

    def _commit(self, filename, content, subject):
        with open(os.path.join(self.repo, filename), "w") as fh:
            fh.write(content)
        _git(self.repo, "add", filename)
        _git(self.repo, "commit", "-qm", subject)
        return self._sha("HEAD")

    def _publish_branch(self, remote, local_branch, remote_branch=None):
        target = remote_branch or local_branch
        _git(self.repo, "push", "-q", remote,
             f"refs/heads/{local_branch}:refs/heads/{target}")
        _git(self.repo, "fetch", "-q", remote)

    def _clear_upstream(self, branch):
        subprocess.run(
            ["git", "branch", "--unset-upstream", branch],
            cwd=self.repo, capture_output=True, text=True,
        )


class TestRemoteHelpers(MultiRemoteFixture):

    def test_remotes_upstream_resolution_and_split(self):
        from lib.git_helpers import (
            get_remotes,
            get_branch_upstream,
            resolve_branch_upstream,
            split_remote_branch_ref,
        )

        self.assertEqual(get_remotes(self.repo), ["origin", "upstream"])
        self.assertEqual(
            get_branch_upstream(self.repo, "main"), "upstream/main")
        self.assertEqual(
            resolve_branch_upstream(self.repo, "main"), "upstream/main")
        self.assertEqual(
            split_remote_branch_ref(self.repo, "upstream/feature/x"),
            ("upstream", "feature/x"),
        )
        self.assertEqual(
            split_remote_branch_ref(self.repo, "refs/remotes/origin/main"),
            ("origin", "main"),
        )

    def test_fallback_when_unset_and_unique_remote_branch(self):
        from lib.git_helpers import (
            get_branch_upstream,
            resolve_branch_upstream,
        )

        _git(self.repo, "checkout", "-qb", "feature")
        _git(self.repo, "push", "-q", "origin", "feature")
        self._clear_upstream("feature")
        _git(self.repo, "fetch", "-q", "origin")
        self.assertEqual(get_branch_upstream(self.repo, "feature"), "")
        self.assertEqual(
            resolve_branch_upstream(self.repo, "feature"), "origin/feature")

        _git(self.repo, "checkout", "-q", "main")
        _git(self.repo, "checkout", "-qb", "only-up")
        _git(self.repo, "push", "-q", "upstream", "only-up")
        self._clear_upstream("only-up")
        _git(self.repo, "fetch", "-q", "upstream")
        self.assertEqual(
            resolve_branch_upstream(self.repo, "only-up"),
            "upstream/only-up",
        )

    def test_configured_upstream_missing_ref_does_not_fall_back(self):
        from lib.git_helpers import resolve_branch_upstream

        _git(self.repo, "checkout", "-qb", "feature")
        _git(self.repo, "branch", "--set-upstream-to=upstream/main",
             "feature")
        # Make a matching origin branch, but the configured upstream is gone.
        _git(self.repo, "push", "-q", "origin", "feature")
        _git(self.repo, "fetch", "-q", "origin")
        _git(self.repo, "update-ref", "-d", "refs/remotes/upstream/main")
        self.assertEqual(
            resolve_branch_upstream(self.repo, "feature", ), "")

    def test_push_remote_precedence(self):
        from lib.git_helpers import get_push_remote

        self.assertEqual(get_push_remote(self.repo, "main"), "upstream")
        _git(self.repo, "config", "branch.main.pushRemote", "origin")
        self.assertEqual(get_push_remote(self.repo, "main"), "origin")
        _git(self.repo, "config", "--unset", "branch.main.pushRemote")
        _git(self.repo, "config", "remote.pushDefault", "origin")
        self.assertEqual(get_push_remote(self.repo, "main"), "origin")
        _git(self.repo, "config", "--unset", "remote.pushDefault")
        _git(self.repo, "config", "--unset", "branch.main.remote")
        _git(self.repo, "config", "--unset", "branch.main.merge")
        self.assertEqual(get_push_remote(self.repo, "main"), "origin")

    def test_branch_discovery_and_normalization_all_remotes(self):
        from lib.git_helpers import (
            branch_exists,
            get_branch_names,
            get_local_branches_map,
            normalize_branch_ref,
        )

        _git(self.repo, "checkout", "-qb", "feat")
        feat_sha = self._commit("feat.txt", "feat\n", "feat")
        self._publish_branch("upstream", "feat")
        _git(self.repo, "checkout", "-q", "main")
        _git(self.repo, "branch", "-D", "feat")

        self.assertTrue(branch_exists(self.repo, "feat"))
        self.assertTrue(branch_exists(self.repo, "upstream/feat"))
        self.assertFalse(branch_exists(self.repo, "missing"))
        self.assertEqual(
            normalize_branch_ref(self.repo, "feat"), "upstream/feat")
        self.assertEqual(
            normalize_branch_ref(self.repo, "upstream/feat"),
            "upstream/feat",
        )

        names = get_branch_names(self.repo)
        self.assertIn("main", names)
        self.assertIn("origin/main", names)
        self.assertIn("upstream/main", names)
        self.assertIn("upstream/feat", names)
        self.assertFalse(any(name.endswith("/HEAD") for name in names))

        branch_map = get_local_branches_map(
            self.repo, current_branch="main",
            extra_remotes=["upstream/feat"])
        self.assertIn("main", branch_map[self._short("main")])
        self.assertIn("origin/main", branch_map[self._short("main")])
        self.assertIn("upstream/main", branch_map[self._short("main")])
        self.assertIn(
            "upstream/feat", branch_map[self._short(feat_sha)])

    def test_list_branches_marks_remote_entries(self):
        from lib.git_helpers import list_branches

        _git(self.repo, "checkout", "-qb", "feat")
        self._commit("f.txt", "f\n", "feat")
        self._publish_branch("upstream", "feat")
        _git(self.repo, "checkout", "-q", "main")
        _git(self.repo, "branch", "-D", "feat")

        branches = list_branches(self.repo)
        by_name = {b["name"]: b for b in branches}
        self.assertFalse(by_name["main"]["is_remote"])
        self.assertTrue(by_name["origin/main"]["is_remote"])
        self.assertTrue(by_name["upstream/main"]["is_remote"])
        self.assertTrue(by_name["upstream/feat"]["is_remote"])


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestRemoteCheckout(MultiRemoteFixture):

    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    def test_checkout_any_remote_branch_creates_tracking_branch(self):
        from lib.git_helpers import checkout_branch

        _git(self.repo, "checkout", "-qb", "tmp")
        self._commit("topic.txt", "topic\n", "topic")
        self._publish_branch("upstream", "tmp", remote_branch="topic")
        _git(self.repo, "checkout", "-q", "main")
        _git(self.repo, "branch", "-D", "tmp")

        ok, err = checkout_branch(self.repo, "upstream/topic")
        self.assertTrue(ok, err)
        self.assertEqual(
            _git(self.repo, "branch", "--show-current").stdout.strip(),
            "topic",
        )
        upstream = _git(
            self.repo, "rev-parse", "--abbrev-ref", "topic@{upstream}")
        self.assertEqual(upstream.stdout.strip(), "upstream/topic")

        # Short name resolves to the unique remote branch too.
        _git(self.repo, "checkout", "-q", "main")
        _git(self.repo, "branch", "-D", "topic")
        ok2, err2 = checkout_branch(self.repo, "topic")
        self.assertTrue(ok2, err2)
        self.assertEqual(
            _git(self.repo, "rev-parse", "--abbrev-ref",
                "topic@{upstream}").stdout.strip(),
            "upstream/topic",
        )


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestRemoteDialogsAndBranchesWindow(MultiRemoteFixture):

    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    def test_pull_dialog_shows_resolved_upstream(self):
        from lib.dialogs import PullDialog

        dlg = PullDialog(branch="main", upstream="upstream/main")
        self.addCleanup(dlg.deleteLater)
        self.assertEqual(dlg.header_title.text(), "Pull from upstream")
        self.assertIn("upstream/main", dlg.header_subtitle.text())

        none_dlg = PullDialog(branch="main", upstream="")
        self.addCleanup(none_dlg.deleteLater)
        self.assertEqual(none_dlg.header_title.text(), "Pull")
        self.assertIn("the remote", none_dlg.header_subtitle.text())

    def test_push_dialog_remote_chooser(self):
        from lib.dialogs import PushDialog

        dlg = PushDialog(
            is_dark=False, remote="upstream",
            remotes=["origin", "upstream"], branch="main")
        self.addCleanup(dlg.deleteLater)
        self.assertEqual(dlg.selected_remote, "upstream")
        self.assertEqual(
            [dlg.remote_combo.itemText(i)
             for i in range(dlg.remote_combo.count())],
            ["origin", "upstream"],
        )
        cmd, label = dlg.get_git_command()
        self.assertEqual(cmd, ["git", "push", "upstream", "main"])
        self.assertEqual(label, "git push upstream main")

        dlg.remote_combo.setCurrentText("origin")
        dlg.force_radio.setChecked(True)
        cmd, label = dlg.get_git_command()
        self.assertEqual(
            cmd, ["git", "push", "--force", "origin", "main"])
        self.assertEqual(label, "git push --force origin main")
        self.assertIn("origin", dlg.header_subtitle.text())

    def test_branches_dialog_lists_remote_branches_without_edit_actions(self):
        from lib.dialogs import BranchesDialog

        _git(self.repo, "checkout", "-qb", "tmp")
        self._commit("r.txt", "r\n", "remote branch")
        self._publish_branch("upstream", "tmp", remote_branch="remote-feature")
        _git(self.repo, "checkout", "-q", "main")
        _git(self.repo, "branch", "-D", "tmp")

        dlg = BranchesDialog(self.repo)
        self.addCleanup(dlg.deleteLater)
        names = [b["name"] for b in dlg.branches]
        self.assertIn("main", names)
        self.assertIn("origin/main", names)
        self.assertIn("upstream/main", names)
        self.assertIn("upstream/remote-feature", names)
        self.assertIn("remote branch", dlg.header.text().lower())

        row = names.index("upstream/remote-feature")
        local_row = names.index("main")

        from PySide6.QtCore import Qt
        from PySide6.QtGui import QPalette
        from PySide6.QtWidgets import QStyle, QStyleOptionViewItem

        self.assertFalse(dlg.table.item(local_row, 1).data(Qt.UserRole))
        self.assertTrue(dlg.table.item(row, 1).data(Qt.UserRole))

        delegate = dlg.table.itemDelegateForColumn(1)
        remote_opt = QStyleOptionViewItem()
        delegate.initStyleOption(
            remote_opt, dlg.table.model().index(row, 1))
        self.assertEqual(
            remote_opt.palette.color(QPalette.Text).name(), "#ffb74d")
        selected_opt = QStyleOptionViewItem()
        selected_opt.state |= QStyle.State_Selected
        delegate.initStyleOption(
            selected_opt, dlg.table.model().index(row, 1))
        self.assertNotEqual(
            selected_opt.palette.color(QPalette.Text).name(), "#ffb74d")
        local_opt = QStyleOptionViewItem()
        delegate.initStyleOption(
            local_opt, dlg.table.model().index(local_row, 1))
        self.assertNotEqual(
            local_opt.palette.color(QPalette.Text).name(), "#ffb74d")

        dlg.table.selectRow(row)
        selected = dlg.selected_branch
        self.assertTrue(selected["is_remote"])
        self.assertTrue(dlg.switch_btn.isEnabled())
        self.assertTrue(dlg.browse_btn.isEnabled())
        self.assertFalse(dlg.rename_btn.isEnabled())
        self.assertFalse(dlg.delete_btn.isEnabled())


class _FakeSignal:
    def __init__(self):
        self.slots = []

    def connect(self, fn):
        self.slots.append(fn)

    def emit(self, *args):
        for fn in list(self.slots):
            fn(*args)


class _SyncWorker:
    made = []

    def __init__(self, cmd, repo_path, timeout=30, progress=False):
        self.cmd = list(cmd)
        self.repo_path = repo_path
        self.git_finished = _FakeSignal()
        self.git_progress = _FakeSignal()
        _SyncWorker.made.append(self)

    def start(self):
        result = subprocess.run(
            self.cmd, cwd=self.repo_path, capture_output=True, text=True)
        self.git_finished.emit(
            result.returncode == 0, result.stdout, result.stderr)

    def abort(self):
        pass


class _FakeProgressDialog:
    def __init__(self, *args, **kwargs):
        self.abort_requested = _FakeSignal()

    def set_progress(self, *args, **kwargs):
        pass

    def exec(self):
        return 0

    def close(self):
        pass


class _FakeMessageBox:
    Yes = 16384
    No = 65536
    events = []
    question_answer = None

    @classmethod
    def _answer(cls):
        return cls.question_answer if cls.question_answer is not None else cls.Yes

    @classmethod
    def warning(cls, parent, title, text, *a, **k):
        cls.events.append(("warning", title, text))

    @classmethod
    def information(cls, parent, title, text, *a, **k):
        cls.events.append(("information", title, text))

    @classmethod
    def critical(cls, parent, title, text, *a, **k):
        cls.events.append(("critical", title, text))

    @classmethod
    def question(cls, parent, title, text, *a, **k):
        cls.events.append(("question", title, text))
        return cls._answer()


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestResetAndPushRemoteFlows(MultiRemoteFixture):

    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    def setUp(self):
        super().setUp()
        from lib.app_window import reset_mixin
        _SyncWorker.made = []
        _FakeMessageBox.events = []
        _FakeMessageBox.question_answer = None
        for target, fake in (
            ("GitWorker", _SyncWorker),
            ("ProgressDialog", _FakeProgressDialog),
            ("QMessageBox", _FakeMessageBox),
        ):
            patcher = mock.patch.object(reset_mixin, target, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def _reset_harness(self):
        from lib.app_window.reset_mixin import ResetMixin

        class _Harness(ResetMixin):
            def __init__(self, repo):
                self.repo_path = repo
                self.worker = None
                self.calls = []

            def _check_not_viewer_mode(self):
                return True

            def save_undo_state(self):
                self.calls.append("save_undo_state")

            def load_history(self):
                self.calls.append("load_history")

        return _Harness(self.repo)

    def test_reset_hard_uses_configured_upstream_not_origin(self):
        advanced_sha = self._commit(
            "base.txt", "upstream change\n", "advance upstream")
        _git(self.repo, "push", "-q", "upstream", "main")
        _git(self.repo, "reset", "--hard", self.base_sha)
        self.assertEqual(
            self._sha("origin/main"), self.base_sha)
        self.assertEqual(
            self._sha("upstream/main"), advanced_sha)

        win = self._reset_harness()
        win.handle_git_reset_hard_origin()

        self.assertEqual(self._sha("HEAD"), advanced_sha)
        self.assertEqual(
            _SyncWorker.made[-1].cmd,
            ["git", "reset", "--hard", "upstream/main"],
        )
        self.assertIn("save_undo_state", win.calls)
        self.assertIn("load_history", win.calls)
        infos = [e for e in _FakeMessageBox.events if e[0] == "information"]
        self.assertTrue(any("upstream/main" in e[2] for e in infos))

    def test_reset_hard_without_upstream_warns_and_runs_nothing(self):
        _git(self.repo, "checkout", "-qb", "local-only")
        win = self._reset_harness()
        win.handle_git_reset_hard_origin()

        self.assertEqual(_SyncWorker.made, [])
        warnings = [e for e in _FakeMessageBox.events if e[0] == "warning"]
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0][1], "No Upstream")
        self.assertIn("local-only", warnings[0][2])

    def _push_harness(self):
        from lib.app_window.reset_mixin import ResetMixin

        class _Harness(ResetMixin):
            def __init__(self, repo):
                self.repo_path = repo
                self.worker = None
                self.calls = []

            def _check_not_viewer_mode(self):
                return True

            def load_history(self):
                self.calls.append("load_history")

        return _Harness(self.repo)

    def _run_push_capture(self):
        from lib.app_window import reset_mixin

        captured = []

        class _FakePushDialog:
            def __init__(self, parent=None, is_dark=None, remote="origin",
                         remotes=None, branch=None):
                self.remote = remote
                self.remotes = list(remotes or [])
                self.branch = branch
                captured.append(self)

            def exec(self):
                return QDialog.Accepted

            def get_git_command(self):
                return (
                    ["git", "push", self.remote, self.branch],
                    f"git push {self.remote} {self.branch}",
                )

        with mock.patch.object(reset_mixin, "PushDialog", _FakePushDialog):
            self._push_harness().handle_git_push_force()
        return captured[-1]

    def test_push_uses_git_push_remote_precedence_and_passes_remotes(self):
        dlg = self._run_push_capture()
        self.assertEqual(dlg.remote, "upstream")
        self.assertEqual(dlg.remotes, ["origin", "upstream"])
        self.assertEqual(dlg.branch, "main")
        self.assertEqual(
            _SyncWorker.made[-1].cmd[:4],
            ["git", "push", "upstream", "main"],
        )
        self.assertIn("--progress", _SyncWorker.made[-1].cmd)

        _git(self.repo, "config", "branch.main.pushRemote", "origin")
        _SyncWorker.made = []
        dlg2 = self._run_push_capture()
        self.assertEqual(dlg2.remote, "origin")
        self.assertEqual(
            _SyncWorker.made[-1].cmd[:4],
            ["git", "push", "origin", "main"],
        )


if __name__ == "__main__":
    unittest.main()
