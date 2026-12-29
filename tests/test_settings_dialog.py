"""Tests for the Preferences window and its menu entry."""

import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

try:
    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtWidgets import (
        QApplication, QDialog, QFontComboBox, QRadioButton, QWidget,
    )
    HAS_PYSIDE = True
except ImportError:
    HAS_PYSIDE = False


class _DummyParent(QWidget):
    def __init__(self, repo_path=None, scope="main", browse_mode=False):
        super().__init__()
        self.repo_path = repo_path
        self.settings_scope = scope
        self.browse_mode = browse_mode
        self.applied = []

    def apply_preferences(self, prefs):
        self.applied.append(prefs)


class _UpdateParent(_DummyParent):
    def __init__(self):
        super().__init__()
        self.update_calls = []

    def handle_check_for_updates(self, parent=None, on_status=None):
        self.update_calls.append((parent, on_status))
        if on_status is not None:
            on_status("checking")
            on_status("available", "abcdef1234567890")


class _ResetParent(_DummyParent):
    def __init__(self, result=True):
        super().__init__()
        self.reset_result = result
        self.reset_calls = []

    def _reset_preferences(self, parent=None):
        self.reset_calls.append(parent)
        return self.reset_result


class TestSettingsDialog(unittest.TestCase):
    """Load/apply/cancel behavior of the Preferences window."""

    @classmethod
    def setUpClass(cls):
        if HAS_PYSIDE and not QApplication.instance():
            cls.app = QApplication([])

    def setUp(self):
        if not HAS_PYSIDE:
            self.skipTest("PySide6 not available")
        self.tmp = tempfile.mkdtemp(prefix="settings_dialog_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.settings = QSettings(
            os.path.join(self.tmp, "settings.ini"), QSettings.IniFormat)
        self.repo_path = os.path.join(self.tmp, "repo")
        from lib.dialogs.settings_dialog import SettingsDialog
        self.SettingsDialog = SettingsDialog
        self.dlg = self.SettingsDialog(
            repo_path=self.repo_path, settings=self.settings)

    def test_sidebar_categories_and_pages(self):
        sidebar_items = [
            self.dlg.sidebar.item(i).text()
            for i in range(self.dlg.sidebar.count())
        ]
        self.assertEqual(sidebar_items, list(self.SettingsDialog.CATEGORIES))
        self.assertEqual(self.dlg.stack.count(), len(sidebar_items))
        self.assertEqual(self.dlg.windowTitle(), "Preferences")
        self.assertTrue(self.dlg.isModal())
        for i in range(self.dlg.sidebar.count()):
            self.assertGreaterEqual(
                self.dlg.sidebar.item(i).sizeHint().height(), 36)

    def test_sidebar_switches_pages(self):
        for row in range(self.dlg.sidebar.count()):
            self.dlg.sidebar.setCurrentRow(row)
            self.assertEqual(self.dlg.stack.currentIndex(), row)

    def test_repository_page_hidden_in_browse_mode(self):
        standalone = self.SettingsDialog(settings=self.settings)
        standalone_items = [
            standalone.sidebar.item(i).text()
            for i in range(standalone.sidebar.count())
        ]
        self.assertEqual(
            standalone_items, list(self.SettingsDialog.CATEGORIES))

        parent = _DummyParent(scope="browse", browse_mode=True)
        self.addCleanup(parent.deleteLater)
        parent.repo_path = self.repo_path
        browse_dlg = self.SettingsDialog(parent=parent, settings=self.settings)
        browse_items = [
            browse_dlg.sidebar.item(i).text()
            for i in range(browse_dlg.sidebar.count())
        ]
        self.assertNotIn("Repository", browse_items)
        self.assertEqual(browse_dlg.stack.count(), len(browse_items))

    def test_theme_and_font_are_separate_groupboxes(self):
        self.assertEqual(self.dlg.theme_box.title(), "Theme")
        self.assertEqual(self.dlg.font_box.title(), "Font")
        self.assertIsInstance(self.dlg.light_radio, QRadioButton)
        self.assertIsInstance(self.dlg.dark_radio, QRadioButton)
        self.assertEqual(self.dlg.light_radio.text(), "Light Theme")
        self.assertEqual(self.dlg.dark_radio.text(), "Dark Theme")
        self.assertIn(
            self.dlg.light_radio,
            self.dlg.theme_box.findChildren(QRadioButton))
        self.assertIn(
            self.dlg.dark_radio,
            self.dlg.theme_box.findChildren(QRadioButton))
        self.assertIsNotNone(self.dlg.font_box.findChild(QFontComboBox))
        self.assertNotIn(
            self.dlg.font_combo,
            self.dlg.theme_box.findChildren(QFontComboBox))

    def test_visibility_controls_match_existing_options(self):
        expected_labels = [
            label for label, _, _ in self.SettingsDialog.VISIBILITY_OPTIONS
        ]
        self.assertEqual(list(self.dlg.visibility_checks), expected_labels)
        for label, default_checked, _ in self.SettingsDialog.VISIBILITY_OPTIONS:
            self.assertEqual(
                self.dlg.visibility_checks[label].isChecked(), default_checked)
        self.assertIn("Reset Column Widths", self.dlg.reset_columns_btn.text())

    def test_populates_controls_from_settings(self):
        self.settings.setValue("theme", "dark")
        self.settings.setValue("font_size", 14)
        self.settings.setValue("main/show_origin_options", True)
        self.settings.setValue("startup/auto_check_updates", False)
        self.settings.setValue("commit/signoff_by_default", True)
        self.settings.setValue("difftool/mode", "custom")
        self.settings.setValue("difftool/command", "meld")
        self.settings.setValue("difftool/args", "{file2} {file1}")

        dlg = self.SettingsDialog(settings=self.settings)
        self.assertTrue(dlg.dark_radio.isChecked())
        self.assertFalse(dlg.light_radio.isChecked())
        self.assertEqual(dlg.font_size_spin.value(), 14)
        self.assertTrue(dlg.visibility_checks["Show Remote Controls"].isChecked())
        self.assertFalse(dlg.auto_check_updates_checkbox.isChecked())
        self.assertTrue(dlg.signoff_default_checkbox.isChecked())
        self.assertTrue(dlg.custom_radio.isChecked())
        self.assertEqual(dlg.command_edit.text(), "meld")
        self.assertTrue(dlg.command_edit.isEnabled())
        self.assertTrue(dlg.args_edit.isEnabled())

    def test_cancel_discards_changes(self):
        self.dlg.visibility_checks["Show Remote Controls"].setChecked(True)
        self.dlg.signoff_default_checkbox.setChecked(True)
        self.dlg.auto_check_updates_checkbox.setChecked(False)
        self.dlg.dark_radio.setChecked(True)
        self.dlg.cancel_btn.click()

        fresh = self.SettingsDialog(settings=self.settings)
        self.assertFalse(fresh.visibility_checks["Show Remote Controls"].isChecked())
        self.assertFalse(fresh.signoff_default_checkbox.isChecked())
        self.assertTrue(fresh.auto_check_updates_checkbox.isChecked())
        self.assertTrue(fresh.light_radio.isChecked())
        self.assertFalse(fresh.dark_radio.isChecked())

    def test_apply_saves_and_updates_parent(self):
        parent = _DummyParent(repo_path=os.path.join(self.tmp, "repo"))
        self.addCleanup(parent.deleteLater)
        dlg = self.SettingsDialog(parent=parent, settings=self.settings)
        dlg.dark_radio.setChecked(True)
        dlg.font_size_spin.setValue(14)
        dlg.visibility_checks["Show Remote Controls"].setChecked(True)
        dlg.signoff_default_checkbox.setChecked(True)
        dlg.auto_check_updates_checkbox.setChecked(False)
        dlg.repo_signoff_off_radio.setChecked(True)
        dlg.apply_btn.click()

        self.assertTrue(dlg.isVisible() is False)  # Apply stays open.
        self.assertEqual(self.settings.value("theme"), "dark")
        self.assertEqual(self.settings.value("font_size", 0, type=int), 14)
        self.assertTrue(self.settings.value(
            "main/show_origin_options", False, type=bool))
        self.assertTrue(self.settings.value(
            "commit/signoff_by_default", False, type=bool))
        self.assertFalse(self.settings.value(
            "startup/auto_check_updates", True, type=bool))
        self.assertEqual(len(parent.applied), 1)
        state = parent.applied[0]
        self.assertEqual(state.theme, "dark")
        self.assertEqual(state.repo_signoff_override, "off")

        # Loaded values reflect the saved settings on the next open.
        reopened = self.SettingsDialog(parent=parent, settings=self.settings)
        self.assertTrue(reopened.dark_radio.isChecked())
        self.assertFalse(reopened.light_radio.isChecked())
        self.assertTrue(reopened.visibility_checks["Show Remote Controls"].isChecked())
        self.assertTrue(reopened.repo_signoff_off_radio.isChecked())
        self.assertFalse(reopened.repo_signoff_on_radio.isChecked())

    def test_reset_column_widths_applies_with_apply(self):
        parent = _DummyParent()
        self.addCleanup(parent.deleteLater)
        dlg = self.SettingsDialog(parent=parent, settings=self.settings)
        self.settings.setValue("main/col_width_author", 240)
        dlg.reset_columns_btn.click()
        self.assertEqual(
            self.settings.value("main/col_width_author", 0, type=int), 240)
        dlg.apply_btn.click()
        self.assertEqual(
            self.settings.value("main/col_width_author", 0, type=int), 120)
        self.assertTrue(parent.applied[0].reset_column_widths)

    def test_browse_mode_locks_mutating_visibility_options(self):
        parent = _DummyParent(scope="browse", browse_mode=True)
        self.addCleanup(parent.deleteLater)
        dlg = self.SettingsDialog(parent=parent, settings=self.settings)
        for label in ("Show Remote Controls", "Show Rebase", "Show Multi-Select"):
            checkbox = dlg.visibility_checks[label]
            self.assertFalse(checkbox.isChecked())
            self.assertFalse(checkbox.isEnabled())
        self.assertTrue(dlg.visibility_checks["Show Stats"].isEnabled())

    def test_difftool_custom_fields_toggle_locally(self):
        self.assertTrue(self.dlg.none_radio.isChecked())
        self.assertFalse(self.dlg.command_edit.isEnabled())
        self.assertFalse(self.dlg.args_edit.isEnabled())

        self.dlg.custom_radio.setChecked(True)
        self.assertTrue(self.dlg.command_edit.isEnabled())
        self.assertTrue(self.dlg.args_edit.isEnabled())

        self.dlg.none_radio.setChecked(True)
        self.assertFalse(self.dlg.command_edit.isEnabled())
        self.assertFalse(self.dlg.args_edit.isEnabled())

    def test_external_tools_validation_and_custom_apply(self):
        self.dlg.sidebar.setCurrentRow(
            self.dlg.sidebar.row(self.dlg.sidebar.findItems(
                "Appearance", Qt.MatchExactly)[0]))
        self.dlg.custom_radio.setChecked(True)
        self.dlg.command_edit.setText("")
        with patch(
            "lib.dialogs.settings_dialog.QMessageBox.warning",
        ) as warning:
            self.dlg.apply_btn.click()
        warning.assert_called_once()
        self.assertNotEqual(self.settings.value("difftool/mode"), "custom")
        self.assertIn("External Tools", self.dlg.sidebar.currentItem().text())

        self.dlg.command_edit.setText("meld")
        self.dlg.args_edit.setText("{file2} {file1}")
        self.dlg.apply_btn.click()
        self.assertEqual(self.settings.value("difftool/mode"), "custom")
        self.assertEqual(self.settings.value("difftool/command"), "meld")
        self.assertEqual(
            self.settings.value("difftool/args"), "{file2} {file1}")

    def test_external_tools_git_mode_requires_configured_difftool(self):
        self.dlg.git_radio.setChecked(True)
        with patch(
            "lib.git_helpers.get_difftool_name", return_value=None,
        ), patch(
            "lib.dialogs.settings_dialog.QMessageBox.warning",
        ) as warning:
            self.dlg.apply_btn.click()
        warning.assert_called_once()
        self.assertNotEqual(self.settings.value("difftool/mode"), "git")

        with patch(
            "lib.git_helpers.get_difftool_name", return_value="meld",
        ):
            self.dlg.apply_btn.click()
        self.assertEqual(self.settings.value("difftool/mode"), "git")
        self.assertEqual(self.settings.value("difftool/command"), "")
        self.assertEqual(self.settings.value("difftool/args"), "")

    def test_difftool_panel_reflects_git_difftool_status(self):
        with patch(
            "lib.git_helpers.get_difftool_name", return_value="meld",
        ):
            self.dlg.difftool_panel.refresh_git_status()
        self.assertIn("meld", self.dlg.git_tool_label.text())
        self.assertIn("Configured", self.dlg.git_status_label.text())

        with patch("lib.git_helpers.get_difftool_name", return_value=None):
            self.dlg.difftool_panel.refresh_git_status()
        self.assertIn("Not configured", self.dlg.git_tool_label.text())
        self.assertIn("Not configured", self.dlg.git_status_label.text())

    def test_check_now_delegates_to_parent_and_updates_status(self):
        parent = _UpdateParent()
        self.addCleanup(parent.deleteLater)
        dlg = self.SettingsDialog(parent=parent, settings=self.settings)
        dlg.check_now_btn.click()

        self.assertEqual(len(parent.update_calls), 1)
        callback_parent, callback = parent.update_calls[0]
        self.assertIs(callback_parent, dlg)
        self.assertIsNotNone(callback)
        self.assertEqual(
            dlg.update_status_label.text(), "Update available: abcdef12")
        self.assertTrue(dlg.check_now_btn.isEnabled())

        dlg._on_update_status("checking")
        self.assertIn("Checking", dlg.update_status_label.text())
        self.assertFalse(dlg.check_now_btn.isEnabled())
        dlg._on_update_status("up_to_date")
        self.assertEqual(dlg.update_status_label.text(), "Up to date.")
        self.assertTrue(dlg.check_now_btn.isEnabled())

    def test_reset_preferences_delegates_to_parent(self):
        parent = _ResetParent(result=True)
        self.addCleanup(parent.deleteLater)
        dlg = self.SettingsDialog(parent=parent, settings=self.settings)
        dlg.reset_preferences_btn.click()
        self.assertEqual(parent.reset_calls, [dlg])
        self.assertEqual(dlg.result(), QDialog.Accepted)

    def test_reset_preferences_not_confirmed_keeps_dialog_open(self):
        parent = _ResetParent(result=False)
        self.addCleanup(parent.deleteLater)
        dlg = self.SettingsDialog(parent=parent, settings=self.settings)
        dlg.show()
        self.addCleanup(dlg.close)
        dlg.reset_preferences_btn.click()
        self.assertEqual(parent.reset_calls, [dlg])
        self.assertTrue(dlg.isVisible())


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestConfigureMenuPreferencesEntry(unittest.TestCase):
    """The preview entry is inserted without reordering existing items."""

    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    class _MenuHarness(QWidget):
        show_origin_options = False
        show_rebase_options = False
        show_multiselect_options = True
        show_local_branches = True
        show_tags = False
        show_stats = True
        show_date = True
        show_author = True
        show_diffs = True
        is_running_from_repo = False

        def on_origin_visibility_toggled(self, checked):
            pass

        def on_rebase_visibility_toggled(self, checked):
            pass

        def on_squash_visibility_toggled(self, checked):
            pass

        def on_local_branches_visibility_toggled(self, checked):
            pass

        def on_tags_visibility_toggled(self, checked):
            pass

        def _on_stats_toggled(self, checked):
            pass

        def _on_date_toggled(self, checked):
            pass

        def _on_author_toggled(self, checked):
            pass

        def on_diffs_visibility_toggled(self, checked):
            pass

        def _reset_column_widths(self):
            pass

        def _configure_fonts(self):
            pass

        def _configure_external_tools(self):
            pass

        def _show_help_dialog(self):
            pass

        def handle_check_for_updates(self):
            pass

        def _on_auto_check_updates_toggled(self, checked):
            pass

        def _show_preferences(self):
            pass

        def _reset_preferences(self):
            pass

    def _build_menu(self):
        from lib.app_window.menus_mixin import MenusMixin

        class Harness(MenusMixin, self._MenuHarness):
            pass

        harness = Harness()
        mock_settings = MagicMock()
        mock_settings.value.return_value = True
        with patch("lib.settings_store.tool_settings",
                   return_value=mock_settings):
            menu = harness._build_configure_menu()
        return harness, menu

    def test_menu_keeps_existing_order_and_adds_preferences(self):
        harness, menu = self._build_menu()
        texts = [action.text() for action in menu.actions()]
        self.assertEqual(texts, [
            "Show/Hide",
            "",
            "Fonts",
            "External tools integration",
            "Help",
            "Check for updates",
            "",
            "Check for updates at startup",
            "",
            "Preferences…",
            "Reset Preferences",
        ])
        self.assertEqual(harness.preferences_action.text(), "Preferences…")

    def test_preferences_action_opens_dialog(self):
        harness, _menu = self._build_menu()
        with patch(
            "lib.dialogs.settings_dialog.SettingsDialog.exec",
            return_value=0,
        ) as mock_exec:
            harness.preferences_action.trigger()
            mock_exec.assert_called_once()


if __name__ == "__main__":
    unittest.main()
