import os
import glob
import shlex
import logging
import subprocess

import sys

_log = logging.getLogger(__name__)

GIT_REPO_URL = "git+https://github.com/shyjun/git-interactive-rebase-gui-tool.git"

# Default timeout (seconds) for all network-facing subprocess calls.
_NET_TIMEOUT = 60


def _run_capture(cwd, args, timeout=_NET_TIMEOUT):
    """Run a command, returning (ok, stdout, stderr).

    Never raises; a timeout or OS error is returned as an error tuple.
    """
    try:
        result = subprocess.run(
            args, cwd=cwd,
            capture_output=True, text=True,
            encoding='utf-8', errors='replace',
            timeout=timeout,
        )
        return result.returncode == 0, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return False, "", f"Command timed out after {timeout}s: {' '.join(str(a) for a in args)}"
    except Exception as exc:
        return False, "", str(exc)


def _is_git_install(tool_dir):
    """True if the tool lives in a git clone or worktree (has a .git directory or file)."""
    dot_git = os.path.join(tool_dir, ".git")
    if os.path.isdir(dot_git):
        return True
    if os.path.isfile(dot_git):
        try:
            with open(dot_git, encoding='utf-8') as f:
                return f.read().strip().startswith("gitdir:")
        except OSError:
            pass
    return False


def get_tool_install_root(lib_file):
    """Return the root directory containing the ``lib`` package."""
    if not lib_file:
        return ""
    return os.path.abspath(
        os.path.join(os.path.dirname(os.path.abspath(lib_file)), ".."))


def detect_tool_checkout(lib_file):
    """Return the checkout root when the package root itself is a git install.

    Only the package root (parent of ``lib/``) is checked. Never walk up to a
    parent directory: a pip/venv install inside another project must not be
    mistaken for that project's source checkout.
    """
    root = get_tool_install_root(lib_file)
    if root and _is_git_install(root):
        return root
    return None


def _shas_match(first, second):
    """True when two SHAs identify the same commit (allowing short/full)."""
    if not first or not second:
        return False
    first = str(first).strip()
    second = str(second).strip()
    return bool(
        first and second
        and (first == second
             or first.startswith(second)
             or second.startswith(first))
    )


def _ancestry_state(tool_dir, ancestor_sha, descendant_sha):
    """Return ``"ancestor"``, ``"not_ancestor"``, or ``"unknown"``.

    Only git's exit code 0 (yes) and 1 (no) are trusted. Missing objects,
    shallow-clone history, timeouts and other errors are ``"unknown"`` so
    callers can fail closed instead of treating uncertainty as "not ahead".
    """
    ancestor_sha = str(ancestor_sha or "").strip()
    descendant_sha = str(descendant_sha or "").strip()
    if not tool_dir or not ancestor_sha or not descendant_sha:
        return "unknown"
    try:
        result = subprocess.run(
            ["git", "merge-base", "--is-ancestor",
             ancestor_sha, descendant_sha],
            cwd=tool_dir, capture_output=True, text=True,
            encoding='utf-8', errors='replace', timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    if result.returncode == 0:
        return "ancestor"
    if result.returncode == 1:
        return "not_ancestor"
    return "unknown"


def local_contains_remote_commit(tool_dir, remote_sha, local_sha):
    """Whether *remote_sha* is included in *local_sha*'s history.

    Returns True when included, False when it is definitely not included,
    and None when ancestry cannot be determined (invalid/missing SHAs,
    shallow clone, git error). Used for git-checkout installs so a developer
    running unpushed local commits ahead of the remote is not told an older
    remote commit is an update, and so self-update can fail closed on None.
    """
    state = _ancestry_state(tool_dir, remote_sha, local_sha)
    if state == "ancestor":
        return True
    if state == "not_ancestor":
        return False
    return None


def _read_version_sha():
    """Reads the SHA from app_version.json in the installed assets directory.
    Returns the SHA string or None if not found."""
    try:
        from lib.utils import get_assets_path
        import json
        path = os.path.join(get_assets_path(), "app_version.json")
        _log.debug("_read_version_sha: reading %s", path)
        if os.path.isfile(path):
            with open(path, encoding='utf-8') as f:
                data = json.load(f)
                sha = data.get("sha")
                _log.debug("_read_version_sha: found sha=%s", sha)
                return sha
        _log.debug("_read_version_sha: file not found")
    except Exception as e:
        _log.debug("_read_version_sha: error: %s", e)
    return None


def _write_app_version(sha):
    """Write a minimal app_version.json into the installed assets directory.
    Uses get_assets_path() to find the correct location."""
    import json
    from datetime import datetime, timezone
    from lib.utils import get_assets_path
    assets_dir = get_assets_path()
    os.makedirs(assets_dir, exist_ok=True)
    data = {
        "sha": sha,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "repo": "https://github.com/shyjun/git-interactive-rebase-gui-tool",
    }
    # BUG-4 fix: always write UTF-8, regardless of system locale.
    with open(os.path.join(assets_dir, "app_version.json"), "w", encoding='utf-8') as f:
        json.dump(data, f, indent=2)


def _try_write_app_version(sha):
    """Write version metadata, returning an error string instead of raising."""
    try:
        _write_app_version(sha)
    except Exception as exc:
        _log.info("perform_self_update: could not write app_version.json: %s", exc)
        return str(exc)
    return None


def _detect_default_branch(repo_path):
    """Returns (remote_name, branch_name) for the default branch.
    Prefers the remote pointing to the canonical repo URL."""
    remotes = []
    canonical_remote = None

    ok, stdout, stderr = _run_capture(
        repo_path, ["git", "remote", "-v"], timeout=10)
    if ok:
        seen = set()
        for line in stdout.strip().split('\n'):
            parts = line.split()
            if parts and parts[0] not in seen:
                seen.add(parts[0])
                if "shyjun/git-interactive-rebase-gui-tool" in line:
                    canonical_remote = parts[0]
                remotes.append(parts[0])
    else:
        _log.debug("_detect_default_branch: git remote -v failed: %s", stderr.strip())
        remotes = ["origin"]

    # BUG-10 fix: deduplicate while preserving priority order so that the
    # canonical remote is tried once (first), not twice.
    seen_order: dict[str, None] = {}
    for remote in ([canonical_remote] if canonical_remote else []) + remotes + ["origin"]:
        if remote:
            seen_order[remote] = None
    ordered = list(seen_order.keys())

    for remote in ordered:
        ok, stdout, _ = _run_capture(
            repo_path,
            ["git", "rev-parse", "--abbrev-ref", f"{remote}/HEAD"],
            timeout=10,
        )
        if ok:
            branch = stdout.strip()
            if branch.startswith(f"{remote}/"):
                return remote, branch.split("/", 1)[1]
            return remote, "master"
        for candidate in ("master", "main"):
            ok, _, _ = _run_capture(
                repo_path,
                ["git", "rev-parse", f"{remote}/{candidate}"],
                timeout=10,
            )
            if ok:
                return remote, candidate
    return "origin", "master"


def build_update_command(tool_dir, is_pip=False):
    """Returns the command line to run for the tool's self-update."""
    if is_pip:
        if sys.platform == "win32":
            return f'"{sys.executable}" -m git_interactive_rebase --update'
        return f"{shlex.quote(sys.executable)} -m git_interactive_rebase --update"
    script = os.path.join(tool_dir, "git_interactive_rebase.py")
    if sys.platform == "win32":
        return f'"{sys.executable}" "{script}" --update'
    return f"{shlex.quote(sys.executable)} {shlex.quote(script)} --update"


def perform_self_update(tool_dir, report=None):
    """Updates the tool's own installation in place.

    Returns (ok, message). For git-clone installs the working tree must be
    clean, otherwise the update is aborted without making any changes.

    If *report* is given, it is called with a string for each progress stage
    (current version, latest version, updating, ...).  The final result is
    always returned as (ok, message) and is never passed to *report*.
    """
    def _say(msg):
        if report is not None:
            report(msg)

    pip_cmd = [sys.executable, "-m", "pip", "install", "--force-reinstall", "--no-deps", GIT_REPO_URL]
    if not _is_git_install(tool_dir):
        old_sha = _read_version_sha()
        _log.info("perform_self_update: pip path, tool_dir=%s, old_sha=%s", tool_dir, old_sha)
        if not old_sha or old_sha.strip().lower() == "unknown":
            _log.info("perform_self_update: no version info, installing fresh")
            _log.info("[update] No version info found, installing fresh...")
            _say("Current version: unknown")
            _say("Installing via pip...")
            ok, stdout, stderr = _run_capture(tool_dir, pip_cmd)
            if ok:
                ls_url = GIT_REPO_URL.removeprefix("git+")
                ok2, stdout2, _ = _run_capture(tool_dir, ["git", "ls-remote", ls_url, "HEAD"])
                sha = stdout2.split()[0] if ok2 and stdout2.strip() else "unknown"
                write_error = _try_write_app_version(sha)
                if write_error:
                    return False, (
                        "The tool was updated via pip, but the version metadata "
                        f"could not be saved:\n{write_error}"
                    )
                return True, "Update complete. The tool has been upgraded via pip."
            return False, f"pip install failed:\n{stderr.strip() or stdout.strip() or 'unknown error'}"

        # Fetch remote SHA for up-to-date check
        ls_url = GIT_REPO_URL.removeprefix("git+")
        _say(f"Current version: {old_sha[:8]}")
        _say("Fetching latest version from GitHub...")
        _log.info("[update] Local: %s, checking remote...", old_sha[:8])
        _log.debug("perform_self_update: ls_url=%s", ls_url)
        ok, stdout, stderr = _run_capture(tool_dir, ["git", "ls-remote", ls_url, "HEAD"])
        _log.debug("perform_self_update: ls-remote ok=%s stdout=%s stderr=%s", ok, stdout.strip()[:80], stderr.strip()[:80])
        if not ok or not stdout.strip():
            return False, f"Could not check remote version:\n{stderr.strip() or stdout.strip() or 'unknown error'}"
        remote_sha = stdout.split()[0]
        _say(f"Latest version: {remote_sha[:8]}")
        _log.info("perform_self_update: local=%s remote=%s match=%s",
                  old_sha[:8] if old_sha else "?", remote_sha[:8], old_sha == remote_sha)

        if _shas_match(old_sha, remote_sha):
            return True, f"You are already using the latest version. ({old_sha[:8]})"

        _log.info("perform_self_update: running pip install --force-reinstall --no-deps")
        _log.info("[update] Remote: %s, updating...", remote_sha[:8])
        _say("Updating via pip...")
        ok, stdout, stderr = _run_capture(
            tool_dir,
            pip_cmd,
            timeout=300,  # pip installs can take longer
        )
        if not ok and "externally-managed-environment" in stderr:
            _log.info("perform_self_update: externally-managed environment detected, retrying with --break-system-packages")
            ok, stdout, stderr = _run_capture(
                tool_dir,
                pip_cmd + ["--break-system-packages"],
                timeout=300,
            )
        _log.info("perform_self_update: pip install ok=%s", ok)
        if ok:
            # Clean stale .pyc files specifically from the tool's package subtree
            from lib.utils import get_assets_path
            assets_dir = get_assets_path()
            site_packages_dir = os.path.dirname(assets_dir)
            removed = 0
            pyc_targets = glob.glob(os.path.join(site_packages_dir, "lib", "**", "*.pyc"), recursive=True) + \
                          glob.glob(os.path.join(site_packages_dir, "__pycache__", "git_interactive_rebase*.pyc"))
            for pyc in pyc_targets:
                try:
                    os.remove(pyc)
                    removed += 1
                    _log.debug("perform_self_update: removed stale pyc: %s", pyc)
                except OSError:
                    pass
            _log.info("perform_self_update: removed %d stale .pyc files", removed)
            new_sha = remote_sha
            write_error = _try_write_app_version(new_sha)
            if write_error:
                return False, (
                    "The tool was updated via pip, but the version metadata "
                    f"could not be saved:\n{write_error}"
                )
            _log.info("perform_self_update: new_sha=%s", new_sha)
            return True, f"Update complete.\n\nOld: {old_sha[:8]}\nNew: {new_sha[:8]}"
        return False, f"pip install failed:\n{stderr.strip() or stdout.strip() or 'unknown error'}"

    # git-clone install
    ok, stdout, stderr = _run_capture(tool_dir, ["git", "status", "--porcelain"])
    if not ok:
        return False, f"Could not check working tree status:\n{stderr.strip()}"
    if stdout.strip():
        return False, (
            "The tool's local clone has uncommitted changes, so it was not updated.\n\n"
            "Please commit or stash them and try again."
        )

    # Report the current version before touching the network.
    ok, stdout, stderr = _run_capture(tool_dir, ["git", "rev-parse", "HEAD"])
    local_sha = stdout.strip() if ok else ""
    _say(f"Current version: {local_sha[:8] if local_sha else '?'}")
    _log.info("[update] Local: %s, checking remote...", local_sha[:8] if local_sha else '?')

    _say("Fetching latest version from GitHub...")
    # Fetch first so branch detection has access to up-to-date remote refs
    _run_capture(tool_dir, ["git", "fetch", "--all", "--prune"])
    git_remote, default_branch = _detect_default_branch(tool_dir)

    _log.info("[update] Fetching from %s...", git_remote)
    ok, _, stderr = _run_capture(tool_dir, ["git", "fetch", git_remote])
    if not ok:
        return False, f"git fetch failed:\n{stderr.strip()}"

    # BUG-2 fix: validate remote_sha before allowing git reset --hard.
    ok, stdout, stderr = _run_capture(tool_dir, ["git", "rev-parse", f"{git_remote}/{default_branch}"])
    if not ok or not stdout.strip():
        return False, (
            f"Could not resolve remote ref '{git_remote}/{default_branch}'.\n"
            f"The fetch may have succeeded but the branch tracking ref is missing.\n"
            f"{stderr.strip()}"
        )
    remote_sha = stdout.strip()
    _say(f"Latest version: {remote_sha[:8]}")

    if _shas_match(local_sha, remote_sha):
        return True, f"You are already using the latest version. ({local_sha[:8]})"

    contains_remote = local_contains_remote_commit(
        tool_dir, remote_sha, local_sha)
    if contains_remote is None:
        _log.info(
            "[update] Could not determine whether local checkout contains "
            "remote %s (local=%s); refusing reset",
            remote_sha[:8], local_sha[:8],
        )
        return False, (
            "Could not determine how the tool's local clone relates to the "
            "remote, so it was not updated.\n\n"
            f"Local:  {local_sha[:8]}\n"
            f"Remote: {remote_sha[:8]}\n\n"
            "Your local commits were left untouched. This can happen in a "
            "shallow clone or when Git cannot read one of the commits."
        )
    if contains_remote:
        _log.info(
            "[update] Local checkout already contains remote commit %s; "
            "skipping reset (local=%s)",
            remote_sha[:8], local_sha[:8],
        )
        return True, f"You are already using the latest version. ({local_sha[:8]})"

    # A reset is only safe when the local checkout is a strict ancestor of
    # the remote tip (a fast-forward update). If local and remote have both
    # moved, resetting would discard local commits, so refuse instead.
    local_in_remote = _ancestry_state(tool_dir, local_sha, remote_sha)
    if local_in_remote == "unknown":
        _log.info(
            "[update] Could not determine local ancestry against remote %s "
            "(local=%s); refusing reset",
            remote_sha[:8], local_sha[:8],
        )
        return False, (
            "Could not determine how the tool's local clone relates to the "
            "remote, so it was not updated.\n\n"
            f"Local:  {local_sha[:8]}\n"
            f"Remote: {remote_sha[:8]}\n\n"
            "Your local commits were left untouched."
        )
    if local_in_remote != "ancestor":
        _log.info(
            "[update] Local checkout has diverged from remote %s "
            "(local=%s, remote=%s); refusing reset",
            git_remote, local_sha[:8], remote_sha[:8],
        )
        return False, (
            "The tool's local clone has diverged from the remote, so it was "
            "not updated.\n\n"
            f"Local:  {local_sha[:8]}\n"
            f"Remote: {remote_sha[:8]}\n\n"
            "Your local commits were left untouched. Please reconcile the "
            "local and remote branches manually, then try again."
        )

    _log.info("[update] Remote: %s, updating...", remote_sha[:8])
    _say("Updating...")
    ok, _, stderr = _run_capture(tool_dir, ["git", "reset", "--hard", f"{git_remote}/{default_branch}"])
    if not ok:
        return False, f"git reset --hard failed:\n{stderr.strip()}"

    ok, stdout, _ = _run_capture(tool_dir, ["git", "rev-parse", "HEAD"])
    new_sha = stdout.strip() if ok else "?"
    return True, f"Update complete.\n\nOld: {local_sha[:8] if local_sha else '?'}\nNew: {new_sha[:8]}"
