"""Consolidated-diff file status: `get_files_between` returns status tuples.

The consolidated-diff viewer (BranchDiffDialog) already understands
``(status, path1, path2)`` entries, but the range helper only returned bare
paths, so added files were rendered like modifications. ``get_files_between``
now parses ``git diff --name-status -z -M`` so the file-wise and tree-wise
tabs mark added/deleted files and pair renames.

Also covers ``get_rename_diff_between``: a range diff filtered on the new
path alone reports the whole file as newly added, so renames must be fetched
with both paths to keep ``rename from``/``rename to`` headers.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
# Import lib.app_window first (package-init cycle; see test_remove_file.py).
import lib.app_window.helpers  # noqa: F401
from lib.git_helpers import (
    get_diff_between,
    get_file_diff_between,
    get_file_stats_between,
    get_files_between,
    get_rename_diff_between,
)

try:
    from PySide6.QtWidgets import QApplication
    HAS_PYSIDE = True
except ImportError:
    HAS_PYSIDE = False


def _git(cwd, *args):
    return subprocess.run(["git"] + list(args), cwd=cwd, check=True,
                          capture_output=True, text=True)


def _write(repo, rel, text):
    path = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


class FilesBetweenStatusFixture(unittest.TestCase):
    """Two commits: one rename-with-edit, one delete, one modify, one add."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.repo = os.path.join(self.tmp, "main")
        os.makedirs(self.repo)
        _git(self.repo, "init", "-q")
        _git(self.repo, "config", "user.email", "t@t.com")
        _git(self.repo, "config", "user.name", "t")
        # Opt OUT of git's default rename detection so only the explicit -M
        # flag keeps renames paired.
        _git(self.repo, "config", "diff.renames", "false")

        _write(self.repo, "docs/old.txt", "a\nb\nc\nd\ne\n")
        _write(self.repo, "gone.txt", "bye\n")
        _write(self.repo, "mod.txt", "one\n")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-qm", "base")
        self.base_sha = _git(self.repo, "rev-parse", "HEAD").stdout.strip()

        _git(self.repo, "mv", "docs/old.txt", "docs/new.txt")
        _write(self.repo, "docs/new.txt", "a\nb\nc\nd\ne\nf\n")
        os.remove(os.path.join(self.repo, "gone.txt"))
        _write(self.repo, "mod.txt", "one\ntwo\n")
        _write(self.repo, "brand-new.txt", "n1\nn2\nn3\n")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-qm", "second")
        self.end_sha = _git(self.repo, "rev-parse", "HEAD").stdout.strip()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestGetFilesBetweenStatus(FilesBetweenStatusFixture):
    def test_returns_status_tuples(self):
        entries = get_files_between(self.repo, self.base_sha, self.end_sha)
        by_path = {entry[1]: entry for entry in entries}
        self.assertEqual(by_path["brand-new.txt"], ('A', 'brand-new.txt', ''))
        self.assertEqual(by_path["gone.txt"], ('D', 'gone.txt', ''))
        self.assertEqual(by_path["mod.txt"], ('M', 'mod.txt', ''))
        self.assertEqual(
            by_path["docs/old.txt"], ('R', 'docs/old.txt', 'docs/new.txt'))
        # The renamed file is listed once, under its old path key.
        self.assertNotIn("docs/new.txt", by_path)

    def test_rename_diff_keeps_rename_headers(self):
        diff = get_rename_diff_between(
            self.repo, self.base_sha, self.end_sha, "docs/old.txt", "docs/new.txt")
        self.assertIn("rename from docs/old.txt", diff)
        self.assertIn("rename to docs/new.txt", diff)
        self.assertIn("similarity index", diff)
        self.assertNotIn("new file mode", diff)

    def test_new_path_only_diff_reports_added(self):
        # Documents why _get_file_diff needs the rename-aware helper.
        diff = get_file_diff_between(
            self.repo, self.base_sha, self.end_sha, "docs/new.txt")
        self.assertIn("new file mode", diff)
        self.assertNotIn("rename from", diff)

    def test_added_file_diff_reports_new_file(self):
        diff = get_file_diff_between(
            self.repo, self.base_sha, self.end_sha, "brand-new.txt")
        self.assertIn("new file mode 100644", diff)
        self.assertIn("--- /dev/null", diff)
        self.assertIn("+++ b/brand-new.txt", diff)


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestBranchDiffDialogStatus(FilesBetweenStatusFixture):
    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    def _make_dialog(self):
        from lib.dialogs.diff_dialogs import BranchDiffDialog

        files = get_files_between(self.repo, self.base_sha, self.end_sha)
        return BranchDiffDialog(
            repo_path=self.repo,
            start_sha=self.base_sha,
            end_sha=self.end_sha,
            num_commits=1,
            diff_text=get_diff_between(self.repo, self.base_sha, self.end_sha),
            files=files,
            file_stats=get_file_stats_between(self.repo, self.base_sha, self.end_sha),
            parent=None,
        )

    def _filewise_item(self, dlg, path):
        from lib.widgets import FILE_ENTRY_ROLE
        for i in range(dlg.filewise_file_list.count()):
            item = dlg.filewise_file_list.item(i)
            entry = item.data(FILE_ENTRY_ROLE)
            if entry and entry[1] == path:
                return item
        self.fail(f"no filewise row for {path}")

    def _tree_leaf(self, parent_item, filepath):
        from PySide6.QtCore import Qt
        for i in range(parent_item.childCount()):
            child = parent_item.child(i)
            data = child.data(0, Qt.UserRole + 10)
            if not data:
                continue
            if data.get("type") == "folder":
                found = self._tree_leaf(child, filepath)
                if found:
                    return found
            elif data.get("filepath") == filepath:
                return child
        return None

    def test_filewise_labels(self):
        from PySide6.QtCore import Qt

        dlg = self._make_dialog()
        self.assertIn("(Added new file)",
                      self._filewise_item(dlg, "brand-new.txt").text())
        self.assertIn("(Deleted)", self._filewise_item(dlg, "gone.txt").text())
        rename_item = self._filewise_item(dlg, "docs/old.txt")
        self.assertEqual(rename_item.text(), "docs/old.txt => docs/new.txt")
        # Stats are keyed by the "old => new" contract key.
        self.assertEqual(rename_item.data(Qt.UserRole), (1, 0, 0, 0))
        self.assertEqual(self._filewise_item(dlg, "mod.txt").text(), "mod.txt")

    def test_treewise_labels(self):
        dlg = self._make_dialog()
        self.assertIn("(Added new file)",
                      self._tree_leaf(dlg.treewise_tree.invisibleRootItem(),
                                      "brand-new.txt").text(0))
        self.assertIn("(Deleted)",
                      self._tree_leaf(dlg.treewise_tree.invisibleRootItem(),
                                      "gone.txt").text(0))

    def test_checked_rename_resolves_new_path_and_rename_diff(self):
        from PySide6.QtCore import Qt

        dlg = self._make_dialog()
        item = self._filewise_item(dlg, "docs/old.txt")
        item.setCheckState(Qt.Checked)
        self.assertEqual(dlg._checked_filewise_files(), ["docs/new.txt"])

        diff = dlg._get_file_diff("docs/new.txt")
        self.assertIn("rename from docs/old.txt", diff)
        self.assertIn("rename to docs/new.txt", diff)

    def test_checked_added_file(self):
        from PySide6.QtCore import Qt

        dlg = self._make_dialog()
        item = self._filewise_item(dlg, "brand-new.txt")
        item.setCheckState(Qt.Checked)
        self.assertEqual(dlg._checked_filewise_files(), ["brand-new.txt"])
        self.assertIn("new file mode", dlg._get_file_diff("brand-new.txt"))


if __name__ == "__main__":
    unittest.main()
