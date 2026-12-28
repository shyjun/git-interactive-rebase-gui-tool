"""Preference values, persistence, and repository override resolution.

The Preferences dialog works on a :class:`Preferences` snapshot so Cancel can
discard edits without touching QSettings or the main window.  Global values
keep their existing keys; repository overrides live under a deterministic
per-repository prefix and resolve as ``repo -> tool-global -> default``.
"""

import hashlib
import os
from dataclasses import dataclass, field


DEFAULT_THEME = "light"
DEFAULT_FONT_SIZE = 10
DEFAULT_AUTO_CHECK_UPDATES = True
DEFAULT_SIGNOFF = False
DEFAULT_DIFFTOOL_MODE = "none"
DEFAULT_DIFFTOOL_COMMAND = ""
DEFAULT_DIFFTOOL_ARGS = "{file1} {file2}"

SIGNOFF_DEFAULT_KEY = "commit/signoff_by_default"
SIGNOFF_REPO_OVERRIDE_KEY = "commit/signoff"
REPO_OVERRIDE_ON = "on"
REPO_OVERRIDE_OFF = "off"
REPO_OVERRIDE_INHERIT = "inherit"

DEFAULT_VISIBILITY = {
    "show_origin_options": False,
    "show_rebase_options": False,
    "show_multiselect_options": True,
    "show_local_branches": True,
    "show_tags": False,
    "show_stats": True,
    "show_date": True,
    "show_author": True,
    "show_diffs": True,
}

DEFAULT_COLUMN_WIDTHS = {
    "col_width_author": 120,
    "col_width_stats": 80,
    "col_width_date": 100,
}


@dataclass
class Preferences:
    """Snapshot of the values edited by the Preferences window."""

    theme: str = DEFAULT_THEME
    font_family: str = ""
    font_size: int = DEFAULT_FONT_SIZE
    visibility: dict = field(
        default_factory=lambda: dict(DEFAULT_VISIBILITY))
    auto_check_updates: bool = DEFAULT_AUTO_CHECK_UPDATES
    signoff_default: bool = DEFAULT_SIGNOFF
    repo_signoff_override: str = REPO_OVERRIDE_INHERIT
    difftool_mode: str = DEFAULT_DIFFTOOL_MODE
    difftool_command: str = DEFAULT_DIFFTOOL_COMMAND
    difftool_args: str = DEFAULT_DIFFTOOL_ARGS
    reset_column_widths: bool = False

    def copy(self):
        return Preferences(
            theme=self.theme,
            font_family=self.font_family,
            font_size=self.font_size,
            visibility=dict(self.visibility),
            auto_check_updates=self.auto_check_updates,
            signoff_default=self.signoff_default,
            repo_signoff_override=self.repo_signoff_override,
            difftool_mode=self.difftool_mode,
            difftool_command=self.difftool_command,
            difftool_args=self.difftool_args,
            reset_column_widths=self.reset_column_widths,
        )


def _normalized_repo_path(repo_path):
    if not repo_path:
        return ""
    try:
        return os.path.realpath(os.path.abspath(repo_path))
    except Exception:
        return os.path.abspath(repo_path)


def repo_settings_prefix(repo_path):
    """Return the QSettings group prefix for a repository, or ''."""
    normalized = _normalized_repo_path(repo_path)
    if not normalized:
        return ""
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:20]
    return f"repositories/{digest}/"


def get_repo_override(settings, repo_path, key, default=REPO_OVERRIDE_INHERIT):
    """Read a tri-state repository override ('on', 'off', or 'inherit')."""
    prefix = repo_settings_prefix(repo_path)
    if not prefix:
        return default
    value = settings.value(prefix + key, None)
    if value in (REPO_OVERRIDE_ON, REPO_OVERRIDE_OFF):
        return str(value)
    return default


def set_repo_override(settings, repo_path, key, value):
    """Store or clear a tri-state repository override."""
    prefix = repo_settings_prefix(repo_path)
    if not prefix:
        return
    full_key = prefix + key
    if value in (REPO_OVERRIDE_ON, REPO_OVERRIDE_OFF):
        settings.setValue(full_key, value)
    else:
        settings.remove(full_key)


def resolve_signoff_default(settings, repo_path=None):
    """Resolve repo override -> global default -> built-in default (False)."""
    override = get_repo_override(
        settings, repo_path, SIGNOFF_REPO_OVERRIDE_KEY)
    if override == REPO_OVERRIDE_ON:
        return True
    if override == REPO_OVERRIDE_OFF:
        return False
    return bool(settings.value(SIGNOFF_DEFAULT_KEY, DEFAULT_SIGNOFF, type=bool))


def load_preferences(settings, scope="main", repo_path=None):
    """Load a Preferences snapshot from QSettings."""
    theme = str(settings.value("theme", DEFAULT_THEME, type=str) or "")
    if theme not in ("light", "dark"):
        theme = DEFAULT_THEME

    try:
        font_size = int(settings.value(
            "font_size", DEFAULT_FONT_SIZE, type=int))
    except (TypeError, ValueError):
        font_size = DEFAULT_FONT_SIZE

    font_family = str(settings.value("font_family", "") or "")

    visibility = {}
    for key, default in DEFAULT_VISIBILITY.items():
        visibility[key] = bool(settings.value(
            f"{scope}/{key}", default, type=bool))

    mode = str(settings.value("difftool/mode", DEFAULT_DIFFTOOL_MODE) or "")
    if mode not in ("none", "git", "custom"):
        mode = DEFAULT_DIFFTOOL_MODE
    command = str(settings.value(
        "difftool/command", DEFAULT_DIFFTOOL_COMMAND) or "")
    args = str(settings.value("difftool/args", DEFAULT_DIFFTOOL_ARGS) or "")
    if mode == "custom" and not args:
        args = DEFAULT_DIFFTOOL_ARGS

    return Preferences(
        theme=theme,
        font_family=font_family,
        font_size=font_size,
        visibility=visibility,
        auto_check_updates=bool(settings.value(
            "startup/auto_check_updates", DEFAULT_AUTO_CHECK_UPDATES,
            type=bool)),
        signoff_default=bool(settings.value(
            SIGNOFF_DEFAULT_KEY, DEFAULT_SIGNOFF, type=bool)),
        repo_signoff_override=get_repo_override(
            settings, repo_path, SIGNOFF_REPO_OVERRIDE_KEY),
        difftool_mode=mode,
        difftool_command=command,
        difftool_args=args,
    )


def save_preferences(settings, prefs, scope="main", repo_path=None):
    """Persist only the keys managed by the Preferences window."""
    theme = "dark" if prefs.theme == "dark" else "light"
    settings.setValue("theme", theme)

    try:
        font_size = int(prefs.font_size)
    except (TypeError, ValueError):
        font_size = DEFAULT_FONT_SIZE
    settings.setValue("font_size", font_size)

    family = str(prefs.font_family or "").strip()
    if family:
        settings.setValue("font_family", family)
    else:
        settings.remove("font_family")

    for key, default in DEFAULT_VISIBILITY.items():
        value = bool(prefs.visibility.get(key, default))
        settings.setValue(f"{scope}/{key}", value)

    settings.setValue(
        "startup/auto_check_updates", bool(prefs.auto_check_updates))
    settings.setValue(SIGNOFF_DEFAULT_KEY, bool(prefs.signoff_default))

    mode = prefs.difftool_mode
    if mode not in ("none", "git", "custom"):
        mode = DEFAULT_DIFFTOOL_MODE
    settings.setValue("difftool/mode", mode)
    if mode == "custom":
        command = str(prefs.difftool_command or "").strip()
        args = str(prefs.difftool_args or "").strip() or DEFAULT_DIFFTOOL_ARGS
        settings.setValue("difftool/command", command)
        settings.setValue("difftool/args", args)
    else:
        settings.setValue("difftool/command", "")
        settings.setValue("difftool/args", "")

    if repo_path:
        set_repo_override(
            settings, repo_path, SIGNOFF_REPO_OVERRIDE_KEY,
            prefs.repo_signoff_override)

    if prefs.reset_column_widths:
        for key, value in DEFAULT_COLUMN_WIDTHS.items():
            settings.setValue(f"{scope}/{key}", value)
