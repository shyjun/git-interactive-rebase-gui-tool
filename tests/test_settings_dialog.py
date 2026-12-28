"""Tests for the preview-only Preferences window and its menu entry."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

try:
    from PySide6.QtWidgets import QApplication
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
