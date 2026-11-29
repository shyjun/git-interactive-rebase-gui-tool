"""Small, Qt-free helpers for the startup path.

Kept separate from ``git_interactive_rebase`` so they can be unit-tested
without importing the GUI stack.
"""
import os


def default_location():
    """Return the directory the tool was launched from.

    ``os.getcwd()`` raises when the directory has been deleted, which would
    otherwise abort startup before any of the friendly error handling runs.
    Fall back to the shell's ``$PWD`` and then the home directory.
    """
    try:
        return os.getcwd()
    except OSError:
        return os.environ.get("PWD") or os.path.expanduser("~")


def repo_error_dialog(kind, message):
    """Return ``(title, body)`` for a repository validation failure."""
    if kind == "git-missing":
        return "Git not found", f"{message}\n\nInstall git and try again."
    if kind == "missing-dir":
        return "Directory not found", (
            f"{message}\n\nCheck the -C/--location path and try again."
        )
    if kind == "bare-repo":
        return "Bare Repository", (
            f"{message}\n\nThis tool needs a working tree to view and rebase commits."
        )
    return "Not a Git Repository", (
        f"{message}\n\nPlease run this tool inside a git repository."
    )
