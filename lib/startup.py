"""Small, Qt-free helpers for the startup path.

Kept separate from ``git_interactive_rebase`` so they can be unit-tested
without importing the GUI stack.
"""


def repo_error_dialog(kind, message):
    """Return ``(title, body)`` for a repository validation failure."""
    if kind == "git-missing":
        return "Git not found", f"{message}\n\nInstall git and try again."
    return "Not a Git Repository", (
        f"{message}\n\nPlease run this tool inside a git repository."
    )
