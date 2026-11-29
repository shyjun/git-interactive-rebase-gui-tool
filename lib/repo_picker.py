"""Interactive repository picker for launches outside a git working tree.

Used only when the GUI is available: the startup path calls
:func:`recover_repository` instead of showing a plain "Not a Git Repository"
error, so the user can point the tool at the right folder.
"""
import os

from PySide6.QtWidgets import QFileDialog, QMessageBox

from lib.git_helpers import validate_repo

PICKER_TITLE = "Select a Git Repository"

# Failures a folder picker can actually resolve. A missing git binary cannot.
_PICKABLE_KINDS = frozenset({"not-repo", "missing-dir", "bare-repo"})


def is_pickable(kind):
    """True when a repository picker may resolve this validation failure."""
    return kind in _PICKABLE_KINDS


def _start_dir(repo_path, kind):
    """Choose a sensible initial directory for the picker."""
    if kind == "bare-repo":
        return os.path.dirname(os.path.abspath(repo_path)) or os.path.expanduser("~")
    if os.path.isdir(repo_path):
        return repo_path
    return os.path.expanduser("~")


def _as_worktree(candidate):
    """Map a chosen ``.git`` directory back to its working tree."""
    candidate = os.path.abspath(candidate)
    if os.path.basename(candidate) == ".git":
        parent = os.path.dirname(candidate)
        if os.path.isdir(parent):
            return parent
    return candidate


def pick_repository(start_dir):
    """Show the native folder picker and return the chosen path ('' on cancel)."""
    return QFileDialog.getExistingDirectory(None, PICKER_TITLE, start_dir)


def recover_repository(repo_path, kind):
    """Prompt until the user picks a valid repository.

    Returns ``(ok, root)``. ``ok`` is False only when the user cancels;
    invalid picks are explained and the picker reopens.
    """
    start = _start_dir(repo_path, kind)
    while True:
        picked = pick_repository(start)
        if not picked:
            return False, repo_path
        candidate = _as_worktree(picked)
        ok, root, _picked_kind, message = validate_repo(candidate)
        if ok:
            return True, root
        QMessageBox.warning(
            None,
            "Not a Git Repository",
            f"{message}\n\nChoose the repository folder (or any folder inside it).",
        )
        start = candidate
