"""Validation that a directory is a usable git working tree.

The entry point runs this before the GUI starts, so the check is cheap,
Qt-free, and testable on its own.
"""
import os
import subprocess


def _run_git(args, repo_path):
    """Run ``git <args>`` in *repo_path*, raising on failure."""
    return subprocess.run(
        ["git"] + args,
        cwd=repo_path,
        check=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )


def validate_repo(repo_path):
    """Validate *repo_path* and return ``(ok, root, error_kind, message)``.

    On success ``ok`` is True, ``root`` is the work-tree top-level, and
    ``error_kind``/``message`` are empty. On failure ``ok`` is False,
    ``root`` is the original path, ``error_kind`` is a short machine-readable
    tag, and ``message`` is ready to show to the user.
    """
    if not os.path.isdir(repo_path):
        return False, repo_path, "missing-dir", (
            f"The directory '{repo_path}' does not exist."
        )

    try:
        _run_git(["rev-parse", "--is-inside-work-tree"], repo_path)
        bare_res = _run_git(["rev-parse", "--is-bare-repository"], repo_path)
    except FileNotFoundError:
        return False, repo_path, "git-missing", (
            "git is not installed or not in your PATH."
        )
    except Exception:
        return False, repo_path, "not-repo", (
            f"The directory '{repo_path}' is not a valid git repository."
        )

    if bare_res.stdout.strip().lower() == "true":
        return False, repo_path, "bare-repo", (
            f"The directory '{repo_path}' is a bare git repository (it has no working tree)."
        )

    try:
        root_res = _run_git(["rev-parse", "--show-toplevel"], repo_path)
    except Exception:
        return False, repo_path, "not-repo", (
            f"The directory '{repo_path}' is not a valid git repository."
        )

    root = root_res.stdout.strip() or repo_path
    return True, root, "", ""
