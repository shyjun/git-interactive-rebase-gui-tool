"""Tests for preference loading, saving, and repository overrides."""

import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

try:
    from PySide6.QtCore import QSettings
    HAS_PYSIDE = True
except ImportError:
    HAS_PYSIDE = False


@unittest.skipUnless(HAS_PYSIDE, "PySide6 not available")
class TestPreferencesModel(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="prefs_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.settings = QSettings(
            os.path.join(self.tmp, "settings.ini"), QSettings.IniFormat)

    def test_loads_existing_defaults(self):
        from lib.preferences import load_preferences

        prefs = load_preferences(self.settings, scope="main")
        self.assertEqual(prefs.theme, "light")
        self.assertEqual(prefs.font_size, 10)
        self.assertEqual(prefs.font_family, "")
        self.assertTrue(prefs.visibility["show_multiselect_options"])
        self.assertFalse(prefs.visibility["show_origin_options"])
        self.assertTrue(prefs.auto_check_updates)
        self.assertFalse(prefs.signoff_default)
        self.assertEqual(prefs.repo_signoff_override, "inherit")
        self.assertEqual(prefs.difftool_mode, "none")

    def test_loads_scoped_visibility_and_global_values(self):
        from lib.preferences import load_preferences

        self.settings.setValue("theme", "dark")
        self.settings.setValue("font_size", 14)
        self.settings.setValue("font_family", "Fira Code")
        self.settings.setValue("main/show_origin_options", True)
        self.settings.setValue("browse/show_origin_options", False)
        self.settings.setValue("startup/auto_check_updates", False)
        self.settings.setValue("commit/signoff_by_default", True)
        self.settings.setValue("difftool/mode", "custom")
        self.settings.setValue("difftool/command", "meld")
        self.settings.setValue("difftool/args", "{file2} {file1}")

        main_prefs = load_preferences(self.settings, scope="main")
        browse_prefs = load_preferences(self.settings, scope="browse")
        self.assertEqual(main_prefs.theme, "dark")
        self.assertEqual(main_prefs.font_size, 14)
        self.assertEqual(main_prefs.font_family, "Fira Code")
        self.assertTrue(main_prefs.visibility["show_origin_options"])
        self.assertFalse(browse_prefs.visibility["show_origin_options"])
        self.assertFalse(main_prefs.auto_check_updates)
        self.assertTrue(main_prefs.signoff_default)
        self.assertEqual(main_prefs.difftool_mode, "custom")
        self.assertEqual(main_prefs.difftool_command, "meld")
        self.assertEqual(main_prefs.difftool_args, "{file2} {file1}")

    def test_save_preserves_unrelated_keys(self):
        from lib.preferences import Preferences, load_preferences, save_preferences

        self.settings.setValue("main/geometry", "geometry-data")
        self.settings.setValue("main/diff_tab_index", 2)
        self.settings.setValue("unrelated/key", "keep-me")

        prefs = Preferences(
            theme="dark",
            font_family="Fira Code",
            font_size=13,
            auto_check_updates=False,
            signoff_default=True,
            difftool_mode="custom",
            difftool_command="meld",
            difftool_args="",
            reset_column_widths=True,
        )
        prefs.visibility["show_origin_options"] = True
        save_preferences(self.settings, prefs, scope="main")
        self.settings.sync()

        loaded = load_preferences(self.settings, scope="main")
        self.assertEqual(loaded.theme, "dark")
        self.assertEqual(loaded.font_family, "Fira Code")
        self.assertEqual(loaded.font_size, 13)
        self.assertFalse(loaded.auto_check_updates)
        self.assertTrue(loaded.signoff_default)
        self.assertTrue(loaded.visibility["show_origin_options"])
        self.assertEqual(loaded.difftool_mode, "custom")
        self.assertEqual(loaded.difftool_command, "meld")
        self.assertEqual(loaded.difftool_args, "{file1} {file2}")
        self.assertEqual(self.settings.value("main/col_width_author", 0, type=int), 120)
        self.assertEqual(self.settings.value("main/geometry"), "geometry-data")
        self.assertEqual(
            self.settings.value("main/diff_tab_index", 0, type=int), 2)
        self.assertEqual(self.settings.value("unrelated/key"), "keep-me")

    def test_signoff_repo_override_precedence(self):
        from lib.preferences import (
            Preferences,
            load_preferences,
            resolve_signoff_default,
            save_preferences,
        )

        repo = os.path.join(self.tmp, "repo")
        self.assertFalse(resolve_signoff_default(self.settings, repo))

        prefs = Preferences(signoff_default=True)
        save_preferences(self.settings, prefs, repo_path=repo)
        self.assertTrue(resolve_signoff_default(self.settings, repo))

        prefs.repo_signoff_override = "off"
        save_preferences(self.settings, prefs, repo_path=repo)
        self.assertFalse(resolve_signoff_default(self.settings, repo))
        self.assertEqual(
            load_preferences(self.settings, repo_path=repo).repo_signoff_override,
            "off",
        )

        prefs.repo_signoff_override = "on"
        save_preferences(self.settings, prefs, repo_path=repo)
        self.assertTrue(resolve_signoff_default(self.settings, repo))

        prefs.repo_signoff_override = "inherit"
        save_preferences(self.settings, prefs, repo_path=repo)
        self.assertTrue(resolve_signoff_default(self.settings, repo))
        self.assertEqual(
            load_preferences(self.settings, repo_path=repo).repo_signoff_override,
            "inherit",
        )


if __name__ == "__main__":
    unittest.main()
