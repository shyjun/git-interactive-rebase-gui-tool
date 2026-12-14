import os
import re
import subprocess
import platform

from .core import (
    _apply_mode_changes,
    _git_capture,
    _pad_diff_separators,
    _parse_numstat_z,
    _stats_from_numstat,
)
from lib.logger import _log


def _popen_no_window(cmd, cwd):
    """Launch a process silently — no console flash on Windows."""
    kwargs = {"cwd": cwd}
    if platform.system() == "Windows":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    subprocess.Popen(cmd, **kwargs)


def _get_file_size(repo_path, ref, filepath):
    """Get file size in bytes at a given ref. Returns -1 if not found."""
    try:
        result = subprocess.run(
            ["git", "cat-file", "-s", f"{ref}:{filepath}"],
            cwd=repo_path, capture_output=True, text=True,
            encoding='utf-8', errors='replace')
        if result.returncode == 0:
            return int(result.stdout.strip())
    except (ValueError, subprocess.SubprocessError):
        pass
    return -1


def _get_working_tree_file_size(repo_path, filepath):
    """Get file size in bytes from the working tree. Returns -1 if not found."""
    try:
        fullpath = os.path.join(repo_path, filepath)
        if os.path.isfile(fullpath):
            return os.path.getsize(fullpath)
    except OSError:
        pass
    return -1


def _get_staged_file_size(repo_path, filepath):
    """Get file size in bytes from the staging area (index). Returns -1 if not found."""
    try:
        result = subprocess.run(
            ["git", "ls-files", "-s", "--", filepath],
            cwd=repo_path, capture_output=True, text=True,
            encoding='utf-8', errors='replace')
        if result.returncode == 0 and result.stdout.strip():
            parts = result.stdout.strip().split()
            if len(parts) >= 4:
                return int(parts[3])
    except (ValueError, subprocess.SubprocessError):
        pass
    return -1


def get_staged_diff(repo_path):
    """Returns the diff of all staged changes."""
    try:
        cmd = ["git", "diff", "--cached"]
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, check=True,
                                encoding='utf-8', errors='replace')
        return result.stdout
    except subprocess.CalledProcessError as e:
        raise Exception(f"Failed to get staged diff: {e.stderr}")


def get_merge_base(repo_path, ref):
    """Returns the merge-base of HEAD with *ref* (e.g. 'origin/main').

    Returns None when the branches share no common ancestor. A genuine git
    failure (anything but the 'no common ancestor' exit code 1) raises an
    Exception carrying git's stderr."""
    try:
        cmd = ["git", "merge-base", "HEAD", ref]
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, check=True, encoding='utf-8', errors='replace')
        sha = result.stdout.strip()
        return sha if sha else None
    except subprocess.CalledProcessError as e:
        if e.returncode == 1:
            return None
        raise Exception(f"Failed to find merge-base: {e.stderr}")


def get_diff_between(repo_path, start_sha, end_sha):
    """Fetches the combined diff of all changes between *start_sha* and *end_sha*."""
    try:
        cmd = ["git", "diff", start_sha, end_sha]
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, check=True, encoding='utf-8', errors='replace')
        return result.stdout
    except subprocess.CalledProcessError as e:
        raise Exception(f"Failed to fetch branch diff: {e.stderr}")


def _parse_name_status_z(output):
    """Parse ``git diff --name-status -z`` output into (status, path1, path2) tuples.

    Each record is a status field (``A``, ``M``, ``D``, ``R100``, ...)
    followed by NUL-separated paths. Renames carry two paths (old, new); all
    other statuses carry one. Splitting on NUL keeps paths containing tabs or
    newlines intact.
    """
    entries = []
    fields = output.split("\0")
    i, n = 0, len(fields)
    while i < n:
        status = fields[i]
        if not status:
            i += 1
            continue
        code = status[0]
        if code == 'R' and i + 2 < n:
            entries.append(('R', fields[i + 1], fields[i + 2]))
            i += 3
        elif i + 1 < n:
            entries.append((code, fields[i + 1], ''))
            i += 2
        else:
            break
    return entries


def get_files_between(repo_path, start_sha, end_sha):
    """Returns (status, path1, path2) tuples for files changed between *start_sha* and *end_sha*.

    This is the net diff between the two endpoints, so a file added and then
    deleted inside the range does not appear. status is a single letter — A
    (added), D (deleted), M (modified), R (renamed), T (type changed), etc. —
    matching :func:`get_commit_files_with_status`. For renames path1 is the
    old path and path2 the new one; otherwise path2 is empty.
    """
    try:
        cmd = ["git", "diff", "--name-status", "-z", "-M", start_sha, end_sha]
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, check=True, encoding='utf-8', errors='replace')
        return _parse_name_status_z(result.stdout)
    except subprocess.CalledProcessError as e:
        raise Exception(f"Failed to list changed files: {e.stderr}")


def get_file_diff_between(repo_path, start_sha, end_sha, filepath):
    """Returns the diff for a single file between *start_sha* and *end_sha*."""
    return _pad_diff_separators(
        _git_capture(repo_path, ["git", "diff", start_sha, end_sha, "--", filepath],
                     "Failed to get file diff"))


def get_rename_diff_between(repo_path, start_sha, end_sha, old_path, new_path):
    """Returns the diff section for a renamed file between two commits.

    Both paths must be passed as pathspecs so git keeps rename detection
    intact (``similarity index``, ``rename from``/``rename to``); filtering on
    the new path alone would make git report the file as newly added.
    """
    return _pad_diff_separators(
        _git_capture(repo_path, ["git", "diff", "-M", start_sha, end_sha, "--", old_path, new_path],
                     "Failed to get rename diff"))


def get_file_stats_between(repo_path, start_sha, end_sha):
    """Returns a dict mapping filepath -> (added_lines, deleted_lines, old_size, new_size, old_mode, new_mode) between *start_sha* and *end_sha*.

    Uses a single `git diff --numstat -z -M` run: NUL-separated output gives
    unambiguous old/new path pairs for renames (no guessing at git's
    abbreviated "dir/{old => new}" keys), so stats are keyed the way the UI
    reads them — the "old => new" contract key and the new path.
    """
    try:
        cmd_numstat = ["git", "diff", "--numstat", "-z", "-M", start_sha, end_sha]
        result_numstat = subprocess.run(cmd_numstat, cwd=repo_path, capture_output=True, text=True, check=True, encoding='utf-8', errors='replace')

        records = _parse_numstat_z(result_numstat.stdout)
        stats, binary_paths = _stats_from_numstat(
            records,
            old_size_fn=lambda p: _get_file_size(repo_path, start_sha, p),
            new_size_fn=lambda p: _get_file_size(repo_path, end_sha, p),
        )

        for filepath in binary_paths:
            old_size = _get_file_size(repo_path, start_sha, filepath)
            new_size = _get_file_size(repo_path, end_sha, filepath)
            stats[filepath] = (0, 0, old_size, new_size)

        mode_map = get_mode_changes_between(repo_path, start_sha, end_sha)
        if mode_map:
            _apply_mode_changes(stats, mode_map, records)
        return stats
    except subprocess.CalledProcessError as exc:
        err = exc.stderr.strip() if exc.stderr else str(exc)
        _log(f"[git_helpers] get_file_stats_between: git diff --numstat failed between {start_sha} and {end_sha}: {err}")
        return {}


def get_mode_changes_between(repo_path, start_sha, end_sha):
    """Fetch file mode changes between two commits using git diff --raw.

    Uses -M so rename rows pair up like the --numstat -M output does (see
    get_commit_mode_changes)."""
    try:
        cmd = ["git", "diff", "--raw", "-M", start_sha, end_sha]
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, check=True, encoding='utf-8', errors='replace')
        from .commits import parse_git_raw_mode_changes
        return parse_git_raw_mode_changes(result.stdout)
    except Exception:
        return {}


def _get_file_size(repo_path, ref, filepath):
    """Get file size in bytes at a given ref. Returns -1 if not found."""
    try:
        result = subprocess.run(
            ["git", "cat-file", "-s", f"{ref}:{filepath}"],
            cwd=repo_path, capture_output=True, text=True,
            encoding='utf-8', errors='replace')
        if result.returncode == 0:
            return int(result.stdout.strip())
    except (ValueError, subprocess.SubprocessError):
        pass
    return -1


def get_unstaged_diff(repo_path, ignore_submodules=False):
    """Returns the combined diff of all unstaged (worktree vs index) changes."""
    try:
        cmd = ["git", "diff"]
        if ignore_submodules:
            cmd.append("--ignore-submodules=all")
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, check=True, encoding='utf-8', errors='replace')
        diff_text = result.stdout
        # Inject separator padding
        diff_text = re.sub(r'(\n)(diff --git )', r'\1\n\2', diff_text)
        return diff_text
    except subprocess.CalledProcessError as e:
        raise Exception(f"Failed to fetch unstaged diff: {e.stderr}")


def get_unstaged_mode_changes(repo_path, ignore_submodules=False):
    """Fetch file mode changes for unstaged files using git diff --raw."""
    try:
        cmd = ["git", "diff", "--raw"]
        if ignore_submodules:
            cmd.append("--ignore-submodules=all")
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, check=True, encoding='utf-8', errors='replace')
        from .commits import parse_git_raw_mode_changes
        return parse_git_raw_mode_changes(result.stdout)
    except Exception:
        return {}


def get_unstaged_file_stats(repo_path, ignore_submodules=False):
    """Returns a dict mapping filepath -> (added_lines, deleted_lines, old_size, new_size, old_mode, new_mode) for unstaged changes."""
    try:
        cmd = ["git", "diff", "--numstat"]
        if ignore_submodules:
            cmd.append("--ignore-submodules=all")
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, check=True, encoding='utf-8', errors='replace')
        stats = {}
        binary_files = []
        for line in result.stdout.strip().split('\n'):
            if not line.strip():
                continue
            parts = line.split('\t', 2)
            if len(parts) == 3:
                added_str, deleted_str, filepath = parts
                filepath = filepath.strip()
                try:
                    added = int(added_str)
                    deleted = int(deleted_str)
                    stats[filepath] = (added, deleted, 0, 0)
                except ValueError:
                    binary_files.append(filepath)
        if binary_files:
            for filepath in binary_files:
                old_size = _get_file_size(repo_path, "HEAD", filepath)
                new_size = _get_working_tree_file_size(repo_path, filepath)
                stats[filepath] = (0, 0, old_size, new_size)

        mode_map = get_unstaged_mode_changes(repo_path, ignore_submodules=ignore_submodules)
        if mode_map:
            for f, m in mode_map.items():
                s = stats.get(f)
                if s:
                    stats[f] = (s[0], s[1], s[2], s[3], m[0], m[1])
                else:
                    old_s = _get_file_size(repo_path, "HEAD", f)
                    new_s = _get_working_tree_file_size(repo_path, f)
                    stats[f] = (0, 0, old_s if old_s >= 0 else 0, new_s if new_s >= 0 else 0, m[0], m[1])
        return stats
    except subprocess.CalledProcessError as exc:
        err = exc.stderr.strip() if exc.stderr else str(exc)
        _log(f"[git_helpers] get_unstaged_file_stats: git diff --numstat failed: {err}")
        return {}


def get_staged_mode_changes(repo_path):
    """Fetch file mode changes for staged files using git diff --cached --raw."""
    try:
        cmd = ["git", "diff", "--cached", "--raw"]
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, check=True, encoding='utf-8', errors='replace')
        from .commits import parse_git_raw_mode_changes
        return parse_git_raw_mode_changes(result.stdout)
    except Exception:
        return {}


def get_staged_file_stats(repo_path):
    """Returns a dict mapping filepath -> (added_lines, deleted_lines, old_size, new_size, old_mode, new_mode) for staged changes."""
    try:
        cmd = ["git", "diff", "--cached", "--numstat"]
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, check=True, encoding='utf-8', errors='replace')
        stats = {}
        binary_files = []
        for line in result.stdout.strip().split('\n'):
            if not line.strip():
                continue
            parts = line.split('\t', 2)
            if len(parts) == 3:
                added_str, deleted_str, filepath = parts
                filepath = filepath.strip()
                try:
                    added = int(added_str)
                    deleted = int(deleted_str)
                    stats[filepath] = (added, deleted, 0, 0)
                except ValueError:
                    binary_files.append(filepath)
        if binary_files:
            for filepath in binary_files:
                old_size = _get_file_size(repo_path, "HEAD", filepath)
                new_size = _get_staged_file_size(repo_path, filepath)
                stats[filepath] = (0, 0, old_size, new_size)

        mode_map = get_staged_mode_changes(repo_path)
        if mode_map:
            for f, m in mode_map.items():
                s = stats.get(f)
                if s:
                    stats[f] = (s[0], s[1], s[2], s[3], m[0], m[1])
                else:
                    old_s = _get_file_size(repo_path, "HEAD", f)
                    new_s = _get_staged_file_size(repo_path, f)
                    stats[f] = (0, 0, old_s if old_s >= 0 else 0, new_s if new_s >= 0 else 0, m[0], m[1])
        return stats
    except subprocess.CalledProcessError as exc:
        err = exc.stderr.strip() if exc.stderr else str(exc)
        _log(f"[git_helpers] get_staged_file_stats: git diff --cached --numstat failed: {err}")
        return {}


def get_unstaged_file_diff(repo_path, filepath):
    """Returns the diff for a single file's unstaged changes.
    For untracked files (not in the index), uses --no-index against /dev/null
    so the full file content is shown as added lines."""
    try:
        result = subprocess.run(
            ["git", "ls-files", "--error-unmatch", "--", filepath],
            cwd=repo_path, capture_output=True, text=True, timeout=5)
        is_tracked = result.returncode == 0
    except Exception:
        is_tracked = False

    if is_tracked:
        return _pad_diff_separators(
            _git_capture(repo_path, ["git", "diff", "--", filepath],
                         "Failed to get unstaged file diff"))
    else:
        # git diff --no-index exits 1 when differences exist — that's normal
        try:
            result = subprocess.run(
                ["git", "diff", "--no-index", "--", "/dev/null", filepath],
                cwd=repo_path, capture_output=True, text=True, timeout=15,
                encoding='utf-8', errors='replace')
            return _pad_diff_separators(result.stdout)
        except subprocess.TimeoutExpired:
            return ""


def get_staged_file_diff(repo_path, filepath):
    """Returns the diff for a single file's staged changes."""
    return _pad_diff_separators(
        _git_capture(repo_path, ["git", "diff", "--cached", "--", filepath],
                     "Failed to get staged file diff"))


def _get_git_version(repo_path):
    """Returns (major, minor, patch) tuple of the git version, or (0,0,0)."""
    try:
        result = subprocess.run(
            ["git", "version"],
            cwd=repo_path, capture_output=True, text=True,
            encoding='utf-8', errors='replace')
        # "git version 2.46.0" or "git version 2.46.0.windows.1"
        import re
        m = re.search(r'(\d+)\.(\d+)\.(\d+)', result.stdout)
        if m:
            return (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except Exception:
        pass
    return (0, 0, 0)


def get_difftool_name(repo_path):
    """Returns the configured diff.tool name, or None if not set."""
    try:
        ver = _get_git_version(repo_path)
        if ver >= (2, 46, 0):
            cmd = ["git", "config", "get", "diff.tool"]
        else:
            cmd = ["git", "config", "--get", "diff.tool"]
        result = subprocess.run(
            cmd, cwd=repo_path, capture_output=True, text=True,
            encoding='utf-8', errors='replace')
        name = result.stdout.strip()
        return name if name else None
    except Exception:
        return None


def is_file_unchanged_between(repo_path, filepath, commit_sha, head_sha):
    """Returns True if *filepath* has not changed between *commit_sha* and *head_sha*."""
    try:
        result = subprocess.run(
            ["git", "diff", "--name-only", commit_sha, head_sha, "--", filepath],
            cwd=repo_path, capture_output=True, text=True,
            encoding='utf-8', errors='replace')
        return not result.stdout.strip()
    except Exception:
        return False


def is_file_working_tree_clean(repo_path, filepath):
    """Returns True if *filepath* has no staged or unstaged changes."""
    try:
        result = subprocess.run(
            ["git", "status", "--porcelain", "--", filepath],
            cwd=repo_path, capture_output=True, text=True,
            encoding='utf-8', errors='replace')
        return not result.stdout.strip()
    except Exception:
        return False


def run_difftool_temp_files(repo_path, source_sha, source_file, dest_sha, dest_file):
    """Extract both file versions to temp files and open the configured difftool.

    Returns (ok, message) where message is an error description on failure."""
    import os
    import tempfile
    try:
        # Extract source version
        result = subprocess.run(
            ["git", "show", f"{source_sha}:{source_file}"],
            cwd=repo_path, capture_output=True, text=True,
            encoding='utf-8', errors='replace')
        if result.returncode != 0:
            _log(f"[difftool] Failed to extract source: {result.stderr}")
            return False, f"Could not extract source file: {result.stderr}"
        src_data = result.stdout

        # Extract destination version
        result = subprocess.run(
            ["git", "show", f"{dest_sha}:{dest_file}"],
            cwd=repo_path, capture_output=True, text=True,
            encoding='utf-8', errors='replace')
        if result.returncode != 0:
            _log(f"[difftool] Failed to extract dest: {result.stderr}")
            return False, f"Could not extract destination file: {result.stderr}"
        dst_data = result.stdout

        # Write to temp files (separate dirs to avoid same-basename collision)
        src_tmp = tempfile.mkdtemp(prefix="git-difftool-src-")
        dst_tmp = tempfile.mkdtemp(prefix="git-difftool-dst-")
        src_path = os.path.join(src_tmp, os.path.basename(source_file))
        dst_path = os.path.join(dst_tmp, os.path.basename(dest_file))
        with open(src_path, 'w', encoding='utf-8') as f:
            f.write(src_data)
        with open(dst_path, 'w', encoding='utf-8') as f:
            f.write(dst_data)

        # Run difftool
        cmd = ["git", "difftool", "--no-index", "--", src_path, dst_path]
        _log(f"[difftool] Running: {' '.join(cmd)}")
        _popen_no_window(cmd, repo_path)
        return True, ""
    except Exception as e:
        _log(f"[difftool] Exception: {e}")
        return False, str(e)


def run_difftool_direct(repo_path, source_sha, source_file, dest_sha, dest_file,
                        source_is_head=False):
    """Run configured difftool comparing two file versions.

    When source_is_head is True and source == HEAD, uses the actual repo file
    (working tree) as source and only extracts the destination to a temp file.
    Otherwise falls back to git difftool between two commits.

    Returns (ok, message) where message is an error description on failure."""
    import os
    import shlex
    import tempfile
    from lib.settings_store import tool_settings
    try:
        settings = tool_settings()
        mode = settings.value("difftool/mode", "none")
        custom_cmd = settings.value("difftool/command", "") if mode == "custom" else ""

        if source_is_head:
            # Source is the working tree file — extract only dest
            result = subprocess.run(
                ["git", "show", f"{dest_sha}:{dest_file}"],
                cwd=repo_path, capture_output=True, text=True,
                encoding='utf-8', errors='replace')
            if result.returncode != 0:
                return False, f"Could not extract destination file: {result.stderr}"
            dst_tmp = tempfile.mkdtemp(prefix="git-difftool-dst-")
            dst_path = os.path.join(dst_tmp, os.path.basename(dest_file))
            with open(dst_path, 'w', encoding='utf-8') as f:
                f.write(result.stdout)
            src_path = os.path.join(repo_path, source_file)

            if custom_cmd:
                args_template = settings.value("difftool/args", "{file1} {file2}")
                if not args_template or "{file1}" not in args_template:
                    args_template = "{file1} {file2}"
                args_str = args_template.replace("{file1}", src_path).replace("{file2}", dst_path)
                cmd_parts = shlex.split(custom_cmd) + shlex.split(args_str)
            else:
                cmd_parts = ["git", "difftool", "--no-index", "--", src_path, dst_path]
            _log(f"[direct] Running: {' '.join(cmd_parts)}")
            _popen_no_window(cmd_parts, repo_path)
        else:
            cmd = ["git", "difftool", source_sha, dest_sha, "--", source_file]
            _log(f"[direct] Running: {' '.join(cmd)}")
            _popen_no_window(cmd, repo_path)
        return True, ""
    except Exception as e:
        return False, str(e)


def run_configured_difftool(repo_path, source_sha, source_file, dest_sha, dest_file):
    """Run the user-configured difftool (Git or custom) on two file versions.

    Reads the difftool configuration from QSettings. If custom command is set,
    extracts files to temp and runs the custom command. Otherwise falls back to
    git difftool.

    Returns (ok, message) where message is an error description on failure.
    """
    from lib.settings_store import tool_settings
    settings = tool_settings()
    mode = settings.value("difftool/mode", "none")
    command = settings.value("difftool/command", "")
    _log(f"[configured-difftool] mode={mode}, command={command!r}")

    if mode == "custom" and command:
        _log(f"[configured-difftool] using custom: {command}")
        return _run_custom_difftool(
            repo_path, command, settings.value("difftool/args", "{file1} {file2}"),
            source_sha, source_file, dest_sha, dest_file)

    # Fall back to git difftool
    _log("[configured-difftool] falling back to git difftool")
    return run_difftool_temp_files(repo_path, source_sha, source_file, dest_sha, dest_file)


def _run_custom_difftool(repo_path, command, args_template,
                          source_sha, source_file, dest_sha, dest_file):
    """Run a custom diff tool command on two extracted file versions."""
    import os
    import shlex
    import tempfile
    try:
        # Extract source version
        result = subprocess.run(
            ["git", "show", f"{source_sha}:{source_file}"],
            cwd=repo_path, capture_output=True, text=True,
            encoding='utf-8', errors='replace')
        if result.returncode != 0:
            return False, f"Could not extract source file: {result.stderr}"
        src_data = result.stdout

        # Extract destination version
        result = subprocess.run(
            ["git", "show", f"{dest_sha}:{dest_file}"],
            cwd=repo_path, capture_output=True, text=True,
            encoding='utf-8', errors='replace')
        if result.returncode != 0:
            return False, f"Could not extract destination file: {result.stderr}"
        dst_data = result.stdout

        # Write to temp files (separate dirs to avoid same-basename collision)
        src_tmp = tempfile.mkdtemp(prefix="git-difftool-src-")
        dst_tmp = tempfile.mkdtemp(prefix="git-difftool-dst-")
        src_path = os.path.join(src_tmp, os.path.basename(source_file))
        dst_path = os.path.join(dst_tmp, os.path.basename(dest_file))
        with open(src_path, 'w', encoding='utf-8') as f:
            f.write(src_data)
        with open(dst_path, 'w', encoding='utf-8') as f:
            f.write(dst_data)

        # Build command
        if not args_template or "{file1}" not in args_template:
            args_template = "{file1} {file2}"
        args_str = args_template.replace("{file1}", src_path).replace("{file2}", dst_path)
        cmd_parts = shlex.split(command) + shlex.split(args_str)
        _log(f"[custom-difftool] Running: {' '.join(cmd_parts)}")
        _popen_no_window(cmd_parts, repo_path)
        return True, ""
    except Exception as e:
        return False, str(e)
