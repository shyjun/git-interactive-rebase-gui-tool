"""Unit tests for NewCommitMessageDialog cancel/Esc/close confirmation."""

import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

try:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QCloseEvent, QKeyEvent
    from PySide6.QtWidgets import QApplication, QDialog, QMessageBox
    HAS_PYSIDE = True
except ImportError:
    HAS_PYSIDE = False


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestNewCommitMessageDialogConfirm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication([])

    def test_esc_cancel_and_close_confirm_no_keeps_dialog_open(self):
        from lib.dialogs.commit_message_dialogs import NewCommitMessageDialog

        dlg = NewCommitMessageDialog("Title", "Label", "initial msg")
        dlg.show()
        self.addCleanup(dlg.deleteLater)

        with patch("lib.dialogs.commit_message_dialogs.QMessageBox") as mock_box_cls:
            mock_box_cls.Question = QMessageBox.Question
            mock_box_cls.Yes = QMessageBox.Yes
            mock_box_cls.No = QMessageBox.No
            mock_box = mock_box_cls.return_value
            mock_box.exec.return_value = QMessageBox.No

            # 1. Press Escape
            esc_ev = QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier)
            dlg.keyPressEvent(esc_ev)
            self.assertTrue(dlg.isVisible())

            # 2. Click Cancel
            dlg.cancel_btn.click()
            self.assertTrue(dlg.isVisible())

            # 3. Window X (closeEvent)
            close_ev = QCloseEvent()
            dlg.closeEvent(close_ev)
            self.assertFalse(close_ev.isAccepted())
            self.assertTrue(dlg.isVisible())

            self.assertEqual(mock_box.exec.call_count, 3)
            mock_box.setDefaultButton.assert_called_with(QMessageBox.No)
            mock_box.setEscapeButton.assert_called_with(QMessageBox.No)

    def test_confirm_yes_rejects_dialog(self):
        from lib.dialogs.commit_message_dialogs import NewCommitMessageDialog

        dlg = NewCommitMessageDialog("Title", "Label", "initial msg")
        dlg.show()
        self.addCleanup(dlg.deleteLater)

        with patch("lib.dialogs.commit_message_dialogs.QMessageBox") as mock_box_cls:
            mock_box_cls.Question = QMessageBox.Question
            mock_box_cls.Yes = QMessageBox.Yes
            mock_box_cls.No = QMessageBox.No
            mock_box_cls.return_value.exec.return_value = QMessageBox.Yes
            dlg.reject()
            self.assertEqual(dlg.result(), QDialog.Rejected)


if __name__ == "__main__":
    unittest.main()
