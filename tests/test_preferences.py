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


class _FakeRadio:
    def __init__(self):
        self.checked = False
        self.blocked = False

    def blockSignals(self, flag):
        self.blocked = flag

    def setChecked(self, checked):
        self.checked = checked

    def isChecked(self):
        return self.checked


class _FakeAction:
    def __init__(self):
        self.checked = False
        self.blocked = False

    def blockSignals(self, flag):
        self.blocked = flag

    def setChecked(self, checked):
        self.checked = checked


class TestPreferencesMixin(unittest.TestCase):
    def _harness(self):
        from lib.app_window.preferences_mixin import PreferencesMixin

        class Harness(PreferencesMixin):
            def __init__(self):
                self.dark_radio = _FakeRadio()
                self.light_radio = _FakeRadio()
                self.current_font_family = None
                self.current_font_size = 10
                self.auto_check_updates_action = _FakeAction()
                self.theme_applied = None
                self.font_updated = []
                self.browse_font_propagated = 0
                self.visibility_calls = []
                self.reset_columns_calls = 0
                for name in (
                    "show_origin_action", "show_rebase_action",
                    "show_squash_action", "show_local_branches_action",
                    "show_tags_action", "show_stats_action",
                    "show_date_action", "show_author_action",
                    "show_diffs_action",
                ):
                    setattr(self, name, _FakeAction())

            def on_theme_toggled(self):
                self.theme_applied = (
                    "dark" if self.dark_radio.isChecked() else "light")

            def update_font(self):
                self.font_updated.append(
                    (self.current_font_family, self.current_font_size))

            def _propagate_browse_font(self):
                self.browse_font_propagated += 1

            def _record_visibility(self, key, checked):
                self.visibility_calls.append((key, checked))

            def on_origin_visibility_toggled(self, checked):
                self._record_visibility("origin", checked)

            def on_rebase_visibility_toggled(self, checked):
                self._record_visibility("rebase", checked)

            def on_squash_visibility_toggled(self, checked):
                self._record_visibility("squash", checked)

            def on_local_branches_visibility_toggled(self, checked):
                self._record_visibility("local_branches", checked)

            def on_tags_visibility_toggled(self, checked):
                self._record_visibility("tags", checked)

            def _on_stats_toggled(self, checked):
                self._record_visibility("stats", checked)

            def _on_date_toggled(self, checked):
                self._record_visibility("date", checked)

            def _on_author_toggled(self, checked):
                self._record_visibility("author", checked)

            def on_diffs_visibility_toggled(self, checked):
                self._record_visibility("diffs", checked)

            def _reset_column_widths(self):
                self.reset_columns_calls += 1

        return Harness()

    def test_apply_preferences_updates_window(self):
        from lib.preferences import Preferences

        harness = self._harness()
        prefs = Preferences(theme="dark", font_family="Fira Code",
                            font_size=15, auto_check_updates=False)
        prefs.visibility["show_origin_options"] = True
        prefs.visibility["show_diffs"] = False
        prefs.reset_column_widths = True

        harness.apply_preferences(prefs)

        self.assertTrue(harness.dark_radio.isChecked())
        self.assertFalse(harness.light_radio.isChecked())
        self.assertEqual(harness.theme_applied, "dark")
        self.assertEqual(harness.current_font_family, "Fira Code")
        self.assertEqual(harness.current_font_size, 15)
        self.assertEqual(harness.font_updated, [("Fira Code", 15)])
        self.assertEqual(harness.browse_font_propagated, 1)
        self.assertIn(("origin", True), harness.visibility_calls)
        self.assertIn(("diffs", False), harness.visibility_calls)
        self.assertTrue(harness.show_origin_action.checked)
        self.assertFalse(harness.show_diffs_action.checked)
        self.assertFalse(harness.auto_check_updates_action.checked)
        self.assertEqual(harness.reset_columns_calls, 1)


if __name__ == "__main__":
    unittest.main()
