"""Apply preference snapshots to a GitInteractiveRebaseApp window."""

from lib.preferences import DEFAULT_VISIBILITY


class PreferencesMixin:
    """Updates the main window when settings are applied from Preferences."""

    def apply_preferences(self, prefs):
        """Apply a Preferences snapshot to this window and its viewers."""
        self._apply_preference_theme(prefs.theme)
        self._apply_preference_font(prefs.font_family, prefs.font_size)
        self._apply_preference_visibility(prefs.visibility)
        self._apply_preference_updates(prefs.auto_check_updates)

        if getattr(prefs, "reset_column_widths", False):
            reset_columns = getattr(self, "_reset_column_widths", None)
            if reset_columns is not None:
                reset_columns()

    def _apply_preference_theme(self, theme):
        is_dark = theme == "dark"
        for attr, checked in (
            ("dark_radio", is_dark),
            ("light_radio", not is_dark),
        ):
            radio = getattr(self, attr, None)
            if radio is not None:
                radio.blockSignals(True)
                radio.setChecked(checked)
                radio.blockSignals(False)

        if hasattr(self, "on_theme_toggled"):
            self.on_theme_toggled()
        else:
            self.is_dark_theme = is_dark
            if hasattr(self, "apply_theme"):
                self.apply_theme(theme)

    def _apply_preference_font(self, font_family, font_size):
        self.current_font_family = font_family or None
        self.current_font_size = int(font_size)
        if hasattr(self, "update_font"):
            self.update_font()
        if hasattr(self, "_propagate_browse_font"):
            self._propagate_browse_font()

    def _apply_preference_visibility(self, visibility):
        mapping = (
            ("show_origin_options", "on_origin_visibility_toggled",
             "show_origin_action"),
            ("show_rebase_options", "on_rebase_visibility_toggled",
             "show_rebase_action"),
            ("show_multiselect_options", "on_squash_visibility_toggled",
             "show_squash_action"),
            ("show_local_branches", "on_local_branches_visibility_toggled",
             "show_local_branches_action"),
            ("show_tags", "on_tags_visibility_toggled", "show_tags_action"),
            ("show_stats", "_on_stats_toggled", "show_stats_action"),
            ("show_date", "_on_date_toggled", "show_date_action"),
            ("show_author", "_on_author_toggled", "show_author_action"),
            ("show_diffs", "on_diffs_visibility_toggled",
             "show_diffs_action"),
        )
        for key, handler_name, action_name in mapping:
            value = bool(visibility.get(key, DEFAULT_VISIBILITY[key]))
            handler = getattr(self, handler_name, None)
            if handler is not None:
                handler(value)
            else:
                setattr(self, key, value)

            action = getattr(self, action_name, None)
            if action is not None:
                action.blockSignals(True)
                action.setChecked(value)
                action.blockSignals(False)

    def _apply_preference_updates(self, auto_check_updates):
        action = getattr(self, "auto_check_updates_action", None)
        if action is not None:
            action.blockSignals(True)
            action.setChecked(bool(auto_check_updates))
            action.blockSignals(False)
