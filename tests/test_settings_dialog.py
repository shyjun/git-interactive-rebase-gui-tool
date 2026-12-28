"""Tests for the preview-only Preferences window and its menu entry."""

import os
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

try:
    from PySide6.QtWidgets import QApplication, QWidget
    HAS_PYSIDE = True
except ImportError:
    HAS_PYSIDE = False


class TestSettingsDialogPreview(unittest.TestCase):
    """Visual scaffold checks: categories, controls, and no persistence."""

    @classmethod
    def setUpClass(cls):
        if HAS_PYSIDE and not QApplication.instance():
            cls.app = QApplication([])

    def setUp(self):
        if not HAS_PYSIDE:
            self.skipTest("PySide6 not available")
        from lib.dialogs.settings_dialog import SettingsDialog
        self.SettingsDialog = SettingsDialog
        self.dlg = SettingsDialog()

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

    def test_visibility_controls_match_existing_options(self):
        expected_labels = [
            label for label, _, _ in self.SettingsDialog.VISIBILITY_OPTIONS
        ]
        self.assertEqual(list(self.dlg.visibility_checks), expected_labels)
        for label, default_checked, _ in self.SettingsDialog.VISIBILITY_OPTIONS:
            self.assertEqual(
                self.dlg.visibility_checks[label].isChecked(), default_checked)
        self.assertIn("Reset Column Widths", self.dlg.reset_columns_btn.text())

    def test_controls_do_not_read_or_write_settings(self):
        with patch("lib.settings_store.tool_settings") as mocked_settings:
            dlg = self.SettingsDialog()
            dlg.visibility_checks["Show Origin"].setChecked(True)
            dlg.signoff_default_checkbox.setChecked(True)
            dlg.auto_check_updates_checkbox.setChecked(False)
            dlg.theme_combo.setCurrentText("Dark")
            dlg.ok_btn.click()
            mocked_settings.assert_not_called()

        # A fresh dialog still shows the static defaults, not the toggles.
        fresh = self.SettingsDialog()
        self.assertFalse(fresh.visibility_checks["Show Origin"].isChecked())
        self.assertFalse(fresh.signoff_default_checkbox.isChecked())
        self.assertTrue(fresh.auto_check_updates_checkbox.isChecked())
        self.assertEqual(fresh.theme_combo.currentText(), "Light")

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
        harness, menu = self._build_menu()
        with patch(
            "lib.dialogs.settings_dialog.SettingsDialog.exec",
            return_value=0,
        ) as mock_exec:
            harness.preferences_action.trigger()
            mock_exec.assert_called_once()


if __name__ == "__main__":
    unittest.main()
