"""Unit tests for bottom vs left/right (side-pane) layout options in diff dialogs."""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

try:
    from PySide6.QtWidgets import QApplication
    HAS_PYSIDE = True
except ImportError:
    HAS_PYSIDE = False


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestDiffDialogLayoutOptions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    def test_single_commit_view_dialog_has_radio_buttons(self):
        from lib.dialogs.diff_dialogs import SingleCommitViewDialog

        dlg = SingleCommitViewDialog(
            repo_path=os.getcwd(),
            sha="18dd7c0f6",
            font_size=10,
            font_family=None,
            parent=None,
        )
        self.assertTrue(hasattr(dlg, "radio_diff_horiz"))
        self.assertTrue(hasattr(dlg, "radio_diff_left"))
        self.assertTrue(hasattr(dlg, "radio_diff_vert"))
        self.assertEqual(dlg.radio_diff_horiz.text(), "Diff: Bottom")
        self.assertEqual(dlg.radio_diff_left.text(), "Diff: Left")
        self.assertEqual(dlg.radio_diff_vert.text(), "Diff: Right")
        self.assertTrue(bool(dlg.radio_diff_horiz.toolTip()))
        self.assertTrue(bool(dlg.radio_diff_left.toolTip()))
        self.assertTrue(bool(dlg.radio_diff_vert.toolTip()))

    def test_toggle_to_vertical_shows_right_pane_and_hides_tab_diffs(self):
        from lib.dialogs.diff_dialogs import SingleCommitViewDialog

        dlg = SingleCommitViewDialog(
            repo_path=os.getcwd(),
            sha="18dd7c0f6",
            font_size=10,
            font_family=None,
            parent=None,
        )
        # Default is horiz
        self.assertEqual(dlg._diff_layout_mode, "horiz")
        self.assertTrue(dlg.v_diff_container.isHidden())
        self.assertFalse(dlg.filewise_diff_container.isHidden())
        self.assertFalse(dlg.treewise_diff_container.isHidden())

        # Toggle to vertical
        dlg.radio_diff_vert.setChecked(True)
        self.assertEqual(dlg._diff_layout_mode, "vertical")
        self.assertFalse(dlg.v_diff_container.isHidden())
        self.assertTrue(dlg.filewise_diff_container.isHidden())
        self.assertTrue(dlg.treewise_diff_container.isHidden())

        # Toggle back to horiz
        dlg.radio_diff_horiz.setChecked(True)
        self.assertEqual(dlg._diff_layout_mode, "horiz")
        self.assertTrue(dlg.v_diff_container.isHidden())
        self.assertFalse(dlg.filewise_diff_container.isHidden())
        self.assertFalse(dlg.treewise_diff_container.isHidden())

    def test_branch_diff_dialog_has_layout_toggle(self):
        from lib.dialogs.diff_dialogs import BranchDiffDialog

        dlg = BranchDiffDialog(
            repo_path=os.getcwd(),
            start_sha="11111111",
            end_sha="22222222",
            num_commits=1,
            diff_text="diff --git a/foo.c b/foo.c\n+test\n",
            files=["foo.c"],
            file_stats={"foo.c": (1, 0, 10, 11)},
            parent=None,
        )
        self.assertTrue(hasattr(dlg, "radio_diff_horiz"))
        self.assertTrue(hasattr(dlg, "radio_diff_left"))
        self.assertTrue(hasattr(dlg, "radio_diff_vert"))

        # Default is horiz
        self.assertEqual(dlg._diff_layout_mode, "horiz")
        self.assertTrue(dlg.v_diff_container.isHidden())

        # Switch to vertical mode
        dlg.radio_diff_vert.setChecked(True)
        self.assertEqual(dlg._diff_layout_mode, "vertical")
        self.assertFalse(dlg.v_diff_container.isHidden())
        self.assertTrue(dlg.filewise_diff_container.isHidden())

    def test_toggle_to_left_shows_left_pane_and_hides_tab_diffs(self):
        from lib.dialogs.diff_dialogs import SingleCommitViewDialog

        dlg = SingleCommitViewDialog(
            repo_path=os.getcwd(),
            sha="18dd7c0f6",
            font_size=10,
            font_family=None,
            parent=None,
        )
        # Default bottom layout: left pane first, hidden side pane second.
        self.assertEqual(dlg.outer_splitter.indexOf(dlg.left_pane), 0)
        self.assertEqual(dlg.outer_splitter.indexOf(dlg.v_diff_container), 1)

        dlg.radio_diff_left.setChecked(True)
        self.assertEqual(dlg._diff_layout_mode, "left")
        self.assertTrue(dlg.radio_diff_left.isChecked())
        self.assertFalse(dlg.radio_diff_horiz.isChecked())
        self.assertFalse(dlg.radio_diff_vert.isChecked())
        self.assertFalse(dlg.v_diff_container.isHidden())
        self.assertTrue(dlg.filewise_diff_container.isHidden())
        self.assertTrue(dlg.treewise_diff_container.isHidden())
        self.assertEqual(dlg.outer_splitter.indexOf(dlg.v_diff_container), 0)
        self.assertEqual(dlg.outer_splitter.indexOf(dlg.left_pane), 1)

        dlg.radio_diff_horiz.setChecked(True)
        self.assertEqual(dlg._diff_layout_mode, "horiz")
        self.assertTrue(dlg.v_diff_container.isHidden())
        self.assertFalse(dlg.filewise_diff_container.isHidden())
        self.assertFalse(dlg.treewise_diff_container.isHidden())
        self.assertEqual(dlg.outer_splitter.indexOf(dlg.left_pane), 0)
        self.assertEqual(dlg.outer_splitter.indexOf(dlg.v_diff_container), 1)

    def test_left_and_right_switch_without_passing_through_bottom(self):
        from lib.dialogs.diff_dialogs import SingleCommitViewDialog

        dlg = SingleCommitViewDialog(
            repo_path=os.getcwd(),
            sha="18dd7c0f6",
            font_size=10,
            font_family=None,
            parent=None,
        )
        dlg.radio_diff_vert.setChecked(True)
        self.assertEqual(dlg._diff_layout_mode, "vertical")
        self.assertEqual(dlg.outer_splitter.indexOf(dlg.left_pane), 0)
        self.assertEqual(dlg.outer_splitter.indexOf(dlg.v_diff_container), 1)
        self.assertFalse(dlg.v_diff_container.isHidden())

        dlg.radio_diff_left.setChecked(True)
        self.assertEqual(dlg._diff_layout_mode, "left")
        self.assertEqual(dlg.outer_splitter.indexOf(dlg.v_diff_container), 0)
        self.assertEqual(dlg.outer_splitter.indexOf(dlg.left_pane), 1)
        self.assertFalse(dlg.v_diff_container.isHidden())
        self.assertTrue(dlg.filewise_diff_container.isHidden())
        self.assertTrue(dlg.treewise_diff_container.isHidden())

        dlg.radio_diff_vert.setChecked(True)
        self.assertEqual(dlg._diff_layout_mode, "vertical")
        self.assertEqual(dlg.outer_splitter.indexOf(dlg.left_pane), 0)
        self.assertEqual(dlg.outer_splitter.indexOf(dlg.v_diff_container), 1)

    def test_left_to_bottom_restores_collapse_state(self):
        from lib.dialogs.diff_dialogs import SingleCommitViewDialog

        dlg = SingleCommitViewDialog(
            repo_path=os.getcwd(),
            sha="18dd7c0f6",
            font_size=10,
            font_family=None,
            parent=None,
        )
        dlg.radio_diff_left.setChecked(True)
        self.assertFalse(dlg.filewise_file_list.isHidden(),
                         "filewise list must expand in left layout")
        self.assertIn("\u25BC", dlg.tab_widget.tabText(dlg._filewise_tab_idx))

        dlg.radio_diff_horiz.setChecked(True)
        self.assertTrue(dlg.filewise_file_list.isHidden(),
                        "filewise list should stay collapsed after left→bottom")
        self.assertTrue(dlg.treewise_tree.isHidden())
        self.assertIn("\u25B6", dlg.tab_widget.tabText(dlg._filewise_tab_idx))
        self.assertIn("\u25B6", dlg.tab_widget.tabText(dlg._treewise_tab_idx))
        dlg._toggle_filewise_file_list()
        self.assertFalse(dlg.filewise_file_list.isHidden(),
                         "filewise list must expand after toggle post-cycle")

    def test_left_layout_syncs_side_pane_on_plain_and_file_tabs(self):
        from PySide6.QtCore import Qt
        from lib.dialogs.diff_dialogs import BranchDiffDialog

        dlg = BranchDiffDialog(
            repo_path=os.getcwd(),
            start_sha="11111111",
            end_sha="22222222",
            num_commits=2,
            diff_text="diff --git a/foo.c b/foo.c\n+test\n",
            files=["foo.c"],
            file_stats={"foo.c": (1, 0, 0, 0)},
            parent=None,
        )
        dlg._get_file_diff = lambda f: f"diff for {f}\n"
        dlg.radio_diff_left.setChecked(True)

        # Plain tab mirrors its diff into the left pane.
        self.assertIn("+test", dlg.v_diff_view.toPlainText())

        # Filewise tab: ticking a file updates the left pane.
        dlg.tab_widget.setCurrentIndex(dlg._filewise_tab_idx)
        dlg.filewise_file_list.item(0).setCheckState(Qt.Checked)
        self.assertIn("diff for foo.c", dlg.v_diff_view.toPlainText())

        # Treewise tab keeps the same combined diff in the left pane.
        dlg.tab_widget.setCurrentIndex(dlg._treewise_tab_idx)
        self.assertIn("diff for foo.c", dlg.v_diff_view.toPlainText())

    def _restore_branch_dialog_for_saved_mode(self, saved_mode):
        from lib.dialogs.diff_dialogs import BranchDiffDialog

        fake_settings = mock.MagicMock()
        fake_settings.value.return_value = saved_mode
        with mock.patch.dict(os.environ):
            os.environ.pop("PYTEST_CURRENT_TEST", None)
            with mock.patch(
                "lib.dialogs.diff_dialogs.tool_settings",
                return_value=fake_settings,
            ):
                return BranchDiffDialog(
                    repo_path=os.getcwd(),
                    start_sha="11111111",
                    end_sha="22222222",
                    num_commits=1,
                    diff_text="diff --git a/foo.c b/foo.c\n+test\n",
                    files=["foo.c"],
                    file_stats={"foo.c": (1, 0, 0, 0)},
                    parent=None,
                )

    def test_restore_saved_left_and_legacy_vertical_layouts(self):
        dlg_left = self._restore_branch_dialog_for_saved_mode("left")
        self.assertEqual(dlg_left._diff_layout_mode, "left")
        self.assertTrue(dlg_left.radio_diff_left.isChecked())
        self.assertEqual(dlg_left.outer_splitter.indexOf(dlg_left.v_diff_container), 0)
        self.assertFalse(dlg_left.v_diff_container.isHidden())

        dlg_right = self._restore_branch_dialog_for_saved_mode("vertical")
        self.assertEqual(dlg_right._diff_layout_mode, "vertical")
        self.assertTrue(dlg_right.radio_diff_vert.isChecked())
        self.assertEqual(dlg_right.outer_splitter.indexOf(dlg_right.v_diff_container), 1)
        self.assertFalse(dlg_right.v_diff_container.isHidden())

        dlg_unknown = self._restore_branch_dialog_for_saved_mode("bogus")
        self.assertEqual(dlg_unknown._diff_layout_mode, "horiz")
        self.assertTrue(dlg_unknown.radio_diff_horiz.isChecked())
        self.assertTrue(dlg_unknown.v_diff_container.isHidden())


    def test_filewise_tree_tabs_expandable_on_open(self):
        """Regression: set_diff_layout_mode must NOT clobber the user-collapsed state.

        SingleCommitViewDialog opens with filewise_expanded=False, so both
        the Filewise Diff and Tree-wise Diff tabs start collapsed.  Calling
        set_diff_layout_mode("horiz") during init must leave that collapsed
        state untouched so the user can expand the panes by clicking the tab.
        """
        from lib.dialogs.diff_dialogs import SingleCommitViewDialog

        dlg = SingleCommitViewDialog(
            repo_path=os.getcwd(),
            sha="18dd7c0f6",
            font_size=10,
            font_family=None,
            parent=None,
        )
        # Both file-list panes start hidden (▶ collapsed)
        self.assertTrue(dlg.filewise_file_list.isHidden(),
                        "filewise file list must start collapsed")
        self.assertTrue(dlg.treewise_tree.isHidden(),
                        "treewise tree must start collapsed")
        # The splitter handle must NOT be enabled while the pane is hidden
        self.assertFalse(dlg.filewise_splitter.handle(1).isEnabled(),
                         "filewise splitter handle must stay disabled when collapsed")
        self.assertFalse(dlg.treewise_splitter.handle(1).isEnabled(),
                         "treewise splitter handle must stay disabled when collapsed")

        # Simulate user clicking the ▶ Filewise Diff tab label to expand it
        dlg._toggle_filewise_file_list()
        self.assertFalse(dlg.filewise_file_list.isHidden(),
                         "filewise file list must be visible after toggle")
        self.assertTrue(dlg.filewise_splitter.handle(1).isEnabled(),
                        "filewise splitter handle must be enabled after expanding")

        # Clicking again collapses it
        dlg._toggle_filewise_file_list()
        self.assertTrue(dlg.filewise_file_list.isHidden(),
                        "filewise file list must be hidden after second toggle")
        self.assertFalse(dlg.filewise_splitter.handle(1).isEnabled(),
                         "filewise splitter handle must be disabled after collapsing")

    def test_vertical_mode_expands_file_and_tree_lists(self):
        """In vertical mode there is no bottom diff pane, so file/tree lists must be expanded."""
        from lib.dialogs.diff_dialogs import SingleCommitViewDialog

        dlg = SingleCommitViewDialog(
            repo_path=os.getcwd(),
            sha="18dd7c0f6",
            font_size=10,
            font_family=None,
            parent=None,
        )
        self.assertTrue(dlg.filewise_file_list.isHidden())
        self.assertTrue(dlg.treewise_tree.isHidden())

        # Switch to vertical mode: both filewise and treewise lists must become visible
        dlg.radio_diff_vert.setChecked(True)
        self.assertFalse(dlg.filewise_file_list.isHidden(),
                         "filewise file list must be visible in vertical mode")
        self.assertFalse(dlg.treewise_tree.isHidden(),
                         "treewise tree must be visible in vertical mode")
        self.assertIn("\u25BC", dlg.tab_widget.tabText(dlg._filewise_tab_idx))
        self.assertIn("\u25BC", dlg.tab_widget.tabText(dlg._treewise_tab_idx))

    def test_vertical_to_horiz_restores_collapse_state(self):
        """Switching back from vertical to horiz must respect the tab-expand state."""
        from lib.dialogs.diff_dialogs import SingleCommitViewDialog

        dlg = SingleCommitViewDialog(
            repo_path=os.getcwd(),
            sha="18dd7c0f6",
            font_size=10,
            font_family=None,
            parent=None,
        )
        # Start collapsed, switch to vert then back to horiz
        dlg.radio_diff_vert.setChecked(True)
        dlg.radio_diff_horiz.setChecked(True)

        # File list should still be collapsed (user never manually expanded it)
        self.assertTrue(dlg.filewise_file_list.isHidden(),
                        "filewise file list should remain collapsed after vert→horiz cycle")
        self.assertTrue(dlg.treewise_tree.isHidden(),
                        "treewise tree should remain collapsed after vert→horiz cycle")
        # But toggling should still work
        dlg._toggle_filewise_file_list()
        self.assertFalse(dlg.filewise_file_list.isHidden(),
                         "filewise file list must expand after toggle post-cycle")

    def test_tick_sync_across_filewise_and_treewise_and_only_ticked_shown(self):
        """Ticks sync between filewise & treewise (including root files), and clicked-only files are not shown."""
        from PySide6.QtCore import Qt
        from lib.dialogs.diff_dialogs import BranchDiffDialog

        dlg = BranchDiffDialog(
            repo_path=os.getcwd(),
            start_sha="11111111",
            end_sha="22222222",
            num_commits=2,
            diff_text="diff --git a/README.md b/README.md\n+root\n",
            files=["README.md", "src/app.py"],
            file_stats={"README.md": (1, 0, 0, 0), "src/app.py": (2, 1, 0, 0)},
            parent=None,
        )
        dlg._get_file_diff = lambda f: f"diff for {f}\n"

        # Initially nothing is ticked -> diff panes are empty
        self.assertEqual(dlg.filewise_diff_view.toPlainText(), "")
        self.assertEqual(dlg.treewise_diff_view.toPlainText(), "")

        # Clicking a row without ticking must NOT populate the diff pane
        dlg.filewise_file_list.setCurrentRow(0)
        dlg.filewise_file_list.itemClicked.emit(dlg.filewise_file_list.item(0))
        self.assertEqual(dlg.filewise_diff_view.toPlainText(), "")

        # Switching to vertical mode with nothing ticked must still show empty v_diff_view on Filewise tab
        dlg.radio_diff_vert.setChecked(True)
        dlg.tab_widget.setCurrentIndex(dlg._filewise_tab_idx)
        self.assertEqual(dlg.v_diff_view.toPlainText(), "")

        # Tick root-level README.md in Filewise Diff -> must sync to Tree-wise Diff and show in v_diff_view
        readme_item = dlg.filewise_file_list.item(0)
        readme_item.setCheckState(Qt.Checked)
        self.assertEqual(dlg._checked_filewise_files(), ["README.md"])
        self.assertEqual(dlg._checked_treewise_files(), ["README.md"])
        self.assertIn("diff for README.md", dlg.v_diff_view.toPlainText())
        self.assertNotIn("diff for src/app.py", dlg.v_diff_view.toPlainText())

        # Switch to Tree-wise tab: tick must be retained and v_diff_view must show README.md
        dlg.tab_widget.setCurrentIndex(dlg._treewise_tab_idx)
        self.assertIn("diff for README.md", dlg.v_diff_view.toPlainText())

        # Untick README.md via treewise -> must untick in filewise and clear v_diff_view
        for i in range(dlg.treewise_tree.topLevelItemCount()):
            ti = dlg.treewise_tree.topLevelItem(i)
            data = ti.data(0, Qt.UserRole + 10)
            if data and data.get("filepath") == "README.md":
                ti.setCheckState(0, Qt.Unchecked)
                break
        self.assertEqual(dlg._checked_filewise_files(), [])
        self.assertEqual(dlg._checked_treewise_files(), [])
        self.assertEqual(dlg.v_diff_view.toPlainText(), "")

    def test_diff_dialogs_use_window_flags_with_min_max_hints(self):
        """Diff dialogs must use Qt.Window (not Qt.Dialog) with min/max hints for GNOME X11."""
        from PySide6.QtCore import Qt
        from lib.dialogs.diff_dialogs import BranchDiffDialog, SingleCommitViewDialog

        for dlg in (
            SingleCommitViewDialog(repo_path=os.getcwd(), sha="18dd7c0f6", parent=None),
            BranchDiffDialog(
                repo_path=os.getcwd(),
                start_sha="11111111",
                end_sha="22222222",
                num_commits=1,
                diff_text="",
                files=[],
                file_stats={},
                parent=None,
            ),
        ):
            flags = dlg.windowFlags()
            self.assertEqual(flags & Qt.WindowType_Mask, Qt.Window)
            self.assertTrue(bool(flags & Qt.WindowMinimizeButtonHint))
            self.assertTrue(bool(flags & Qt.WindowMaximizeButtonHint))


if __name__ == "__main__":
    unittest.main()
