"""Tests for the External Tools dialog using the shared diff-tool panel."""

import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

try:
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QDialog
    HAS_PYSIDE = True
except ImportError:
    HAS_PYSIDE = False


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestConfigureDiffToolDialog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="configure_difftool_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.repo = os.path.join(self.tmp, "repo")
        os.makedirs(self.repo)
        self.settings = QSettings(
            os.path.join(self.tmp, "settings.ini"), QSettings.IniFormat)
        from lib.dialogs.configure_dialogs import ConfigureDiffToolDialog
        self.Dialog = ConfigureDiffToolDialog

    def test_loads_existing_custom_settings_and_saves_changes(self):
        self.settings.setValue("difftool/mode", "custom")
        self.settings.setValue("difftool/command", "meld")
        self.settings.setValue("difftool/args", "{file2} {file1}")
        with patch(
            "lib.settings_store.tool_settings", return_value=self.settings,
        ), patch(
            "lib.git_helpers.get_difftool_name", return_value=None,
        ):
            dlg = self.Dialog(self.repo)
            self.addCleanup(dlg.deleteLater)
            self.assertTrue(dlg.custom_radio.isChecked())
            self.assertEqual(dlg.command_edit.text(), "meld")
            self.assertEqual(dlg.args_edit.text(), "{file2} {file1}")
            self.assertTrue(dlg.command_edit.isEnabled())
            self.assertTrue(dlg.save_btn.isEnabled())

            dlg.command_edit.setText("kdiff3")
            dlg.args_edit.setText("")
            dlg.save_btn.click()

        self.assertEqual(dlg.result(), QDialog.Accepted)
        self.assertEqual(self.settings.value("difftool/mode"), "custom")
        self.assertEqual(self.settings.value("difftool/command"), "kdiff3")
        self.assertEqual(
            self.settings.value("difftool/args"), "{file1} {file2}")

    def test_custom_mode_requires_command_before_save(self):
        with patch(
            "lib.settings_store.tool_settings", return_value=self.settings,
        ), patch(
            "lib.git_helpers.get_difftool_name", return_value=None,
        ):
            dlg = self.Dialog(self.repo)
            self.addCleanup(dlg.deleteLater)
            dlg.custom_radio.setChecked(True)
            self.assertFalse(dlg.save_btn.isEnabled())
            dlg.command_edit.setText("meld")
            self.assertTrue(dlg.save_btn.isEnabled())

    def test_git_mode_uses_git_difftool_detection(self):
        with patch(
            "lib.settings_store.tool_settings", return_value=self.settings,
        ), patch(
            "lib.git_helpers.get_difftool_name", return_value=None,
        ):
            dlg = self.Dialog(self.repo)
            self.addCleanup(dlg.deleteLater)
            dlg.git_radio.setChecked(True)
            self.assertFalse(dlg.save_btn.isEnabled())
            self.assertIn("Not configured", dlg.git_tool_label.text())

        with patch(
            "lib.settings_store.tool_settings", return_value=self.settings,
        ), patch(
            "lib.git_helpers.get_difftool_name", return_value="meld",
        ):
            dlg.refresh_btn.click()
            self.assertTrue(dlg.save_btn.isEnabled())
            self.assertIn("meld", dlg.git_tool_label.text())
            self.assertIn("Configured", dlg.git_status_label.text())
            dlg.save_btn.click()

        self.assertEqual(self.settings.value("difftool/mode"), "git")
        self.assertEqual(self.settings.value("difftool/command"), "")
        self.assertEqual(self.settings.value("difftool/args"), "")


if __name__ == "__main__":
    unittest.main()
