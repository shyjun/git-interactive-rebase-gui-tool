import os
import subprocess
from lib.logger import _log


def get_current_branch(repo_path):
    """Fetches current branch name."""
    try:
        cmd = ["git", "branch", "--show-current"]
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, check=True, encoding='utf-8', errors='replace')
        return result.stdout.strip() or "DETACHED"
    except:
        return "Unknown"


def get_remotes(repo_path):
    """Returns configured remote names, preserving git's order."""
    try:
        result = subprocess.run(
            ["git", "remote"], cwd=repo_path, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )
        if result.returncode != 0:
            return []
        return [line.strip() for line in result.stdout.splitlines()
                if line.strip()]
    except Exception:
        return []


def _remote_ref_exists(repo_path, ref_name):
    """True when ``refs/remotes/<ref_name>`` exists."""
    if not ref_name:
        return False
    try:
        result = subprocess.run(
            ["git", "show-ref", "--verify", "--quiet",
             f"refs/remotes/{ref_name}"],
            cwd=repo_path, capture_output=True,
        )
        return result.returncode == 0
    except Exception:
        return False


def _ref_exists(repo_path, ref_name):
    """True when *ref_name* resolves to an existing ref or commit."""
    if not ref_name:
        return False
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", ref_name],
            cwd=repo_path, capture_output=True,
        )
        return result.returncode == 0
    except Exception:
        return False


def get_branch_upstream(repo_path, branch=None):
    """Returns the branch's configured upstream short ref, or ``""``.

    The result looks like ``origin/main`` or ``upstream/main`` and comes
    directly from Git's branch configuration.
    """
    if branch is None:
        branch = get_current_branch(repo_path)
    if not branch or branch in ("DETACHED", "Unknown"):
        return ""
    try:
        result = subprocess.run(
            ["git", "for-each-ref", "--format=%(upstream:short)",
             f"refs/heads/{branch}"],
            cwd=repo_path, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )
        if result.returncode != 0:
            return ""
        lines = [line.strip() for line in result.stdout.splitlines()
                 if line.strip()]
        return lines[0] if lines else ""
    except Exception:
        return ""


def resolve_branch_upstream(repo_path, branch=None, fallback_remote="origin"):
    """Returns the remote-tracking ref to use as *branch*'s upstream.

    Prefers the branch's configured upstream. When no upstream is configured,
    falls back to ``<fallback_remote>/<branch>`` if it exists, or to the only
    matching remote-tracking branch when exactly one remote has that branch
    name. Returns ``""`` when the target is missing or ambiguous.
    """
    if branch is None:
        branch = get_current_branch(repo_path)
    if not branch or branch in ("DETACHED", "Unknown"):
        return ""
    configured = get_branch_upstream(repo_path, branch)
    if configured:
        return configured if _ref_exists(repo_path, configured) else ""
    candidates = []
    for remote in get_remotes(repo_path):
        candidate = f"{remote}/{branch}"
        if _remote_ref_exists(repo_path, candidate):
            candidates.append(candidate)
    if fallback_remote:
        preferred = f"{fallback_remote}/{branch}"
        if preferred in candidates:
            return preferred
    if len(candidates) == 1:
        return candidates[0]
    return ""


def split_remote_branch_ref(repo_path, ref_name):
    """Split ``upstream/feature/x`` into ``('upstream', 'feature/x')``.

    Configured remote names (including names containing ``/``) are matched
    longest-first; if no configured remote matches, the first slash is used.
    """
    ref = str(ref_name or "").strip()
    if ref.startswith("refs/remotes/"):
        ref = ref[len("refs/remotes/"):]
    for remote in sorted(get_remotes(repo_path), key=len, reverse=True):
        if remote and ref.startswith(f"{remote}/"):
            return remote, ref[len(remote) + 1:]
    if "/" in ref:
        return ref.split("/", 1)
    return "", ref


def _git_config_value(repo_path, key):
    try:
        result = subprocess.run(
            ["git", "config", "--get", key], cwd=repo_path,
            capture_output=True, text=True, encoding="utf-8",
            errors="replace",
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except Exception:
        pass
    return ""


def get_push_remote(repo_path, branch=None):
    """Returns the remote ``git push`` should target for *branch*.

    Follows Git's precedence: ``branch.<name>.pushRemote``,
    ``remote.pushDefault``, ``branch.<name>.remote``, then ``origin`` (or the
    first configured remote when no remote is named ``origin``).
    """
    if branch is None:
        branch = get_current_branch(repo_path)
    remotes = get_remotes(repo_path)
    if branch and branch not in ("DETACHED", "Unknown"):
        for key in (
            f"branch.{branch}.pushRemote",
            "remote.pushDefault",
            f"branch.{branch}.remote",
        ):
            value = _git_config_value(repo_path, key)
            if value and value != "." and (not remotes or value in remotes):
                return value
    if "origin" in remotes:
        return "origin"
    return remotes[0] if remotes else "origin"


def get_local_branches_map(repo_path, current_branch=None, extra_remotes=None):
    """Returns a dict mapping short_sha to a list of branch names (local + specific remotes).

    Queries the local branches plus master/main/current-branch refs on every
    configured remote (and the current branch's configured upstream), instead
    of enumerating every remote-tracking ref, which is much faster on repos
    with many remote branches.
    """
    try:
        if current_branch is None:
            current_branch = get_current_branch(repo_path)

        # Build the list of remote ref patterns to query across every remote.
        remote_patterns = []
        valid_current = bool(
            current_branch and current_branch not in ("DETACHED", "Unknown"))
        for remote in get_remotes(repo_path):
            remote_patterns.append(f"refs/remotes/{remote}/master")
            remote_patterns.append(f"refs/remotes/{remote}/main")
            if valid_current:
                remote_patterns.append(
                    f"refs/remotes/{remote}/{current_branch}")
        if valid_current:
            upstream = get_branch_upstream(repo_path, current_branch)
            if upstream and _ref_exists(repo_path, upstream):
                if not upstream.startswith("refs/remotes/"):
                    upstream = f"refs/remotes/{upstream}"
                remote_patterns.append(upstream)
        if extra_remotes:
            for r in extra_remotes:
                r = str(r or "").strip()
                if not r:
                    continue
                if r.startswith("refs/remotes/"):
                    remote_patterns.append(r)
                elif r.startswith("refs/heads/") or r.startswith("refs/tags/"):
                    continue
                elif "/" in r and _remote_ref_exists(repo_path, r):
                    remote_patterns.append(f"refs/remotes/{r}")
        # De-duplicate while keeping deterministic order.
        remote_patterns = list(dict.fromkeys(remote_patterns))

        cmd = ["git", "for-each-ref", "--format=%(objectname:short) %(refname:short)",
               "refs/heads/"] + remote_patterns

        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, check=True, encoding='utf-8', errors='replace')

        branch_map = {}
        for line in result.stdout.strip().split('\n'):
            if not line.strip(): continue
            parts = line.strip().split(maxsplit=1)
            if len(parts) == 2:
                sha, branch = parts
                branch_map.setdefault(sha, []).append(branch)
        return branch_map
    except subprocess.CalledProcessError as exc:
        err = exc.stderr.strip() if exc.stderr else str(exc)
        _log(f"[git_helpers] get_local_branches_map: git for-each-ref failed: {err}")
        return {}


def get_tags_map(repo_path):
    """Returns a dict mapping commit short_sha to a list of tag names.

    Handles both lightweight and annotated tags in a single pass by
    using %(*objectname:short) to dereference annotated tags to their
    underlying commit SHA.
    """
    try:
        # %(objectname:short) = tag object SHA (annotated) or commit SHA (lightweight)
        # %(*objectname:short) = commit SHA (annotated) or empty (lightweight)
        # %(refname:short)     = tag name
        cmd = ["git", "for-each-ref",
               "--format=%(objectname:short)\t%(*objectname:short)\t%(refname:short)",
               "refs/tags/"]
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, check=True,
                                encoding='utf-8', errors='replace')
        tag_map = {}
        for line in result.stdout.strip().split('\n'):
            if not line.strip():
                continue
            parts = line.split('\t')
            if len(parts) != 3:
                continue
            obj_sha, deref_sha, tag = parts
            # Use dereferenced SHA for annotated tags, original for lightweight
            commit_sha = deref_sha if deref_sha else obj_sha
            if commit_sha:
                tag_map.setdefault(commit_sha, []).append(tag)
        return tag_map
    except subprocess.CalledProcessError:
        return {}


def get_head_sha(repo_path):
    """Fetches current HEAD SHA (short)."""
    try:
        cmd = ["git", "rev-parse", "--short", "HEAD"]
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, check=True, encoding='utf-8', errors='replace')
        return result.stdout.strip()
    except:
        return "Unknown"

def get_full_head_sha(repo_path):
    """Fetches current HEAD SHA (full)."""
    try:
        cmd = ["git", "rev-parse", "HEAD"]
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, check=True, encoding='utf-8', errors='replace')
        return result.stdout.strip()
    except:
        return "Unknown"

def get_root_commit(repo_path):
    """Fetches the very first commit SHA in the repository."""
    try:
        cmd = ["git", "rev-list", "--max-parents=0", "HEAD"]
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, check=True, encoding='utf-8', errors='replace')
        return result.stdout.strip().split('\n')[0]
    except Exception as e:
        raise Exception(f"Failed to find root commit: {e}")

def get_recent_history_start(repo_path, count=1000):
    """
    Returns the SHA of the commit 'count' first-parent steps back from HEAD.
    If history is shorter than 'count', returns the root commit.
    Uses --first-parent so the skip count matches the range count exactly,
    even in repos with many merge commits (e.g. the Linux kernel).
    """
    try:
        cmd = ["git", "rev-list", "--first-parent", "--max-count=1", f"--skip={count}", "HEAD"]
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, encoding='utf-8', errors='replace')
        sha = result.stdout.strip()
        if sha:
            return sha
        return get_root_commit(repo_path)
    except:
        return get_root_commit(repo_path)

def get_branch_base_info(repo_path):
    """
    Finds the merge-base of HEAD with the most likely upstream branch.
    Uses 'git merge-base HEAD <upstream>' which is immune to unrelated branches
    that happen to contain our commits somewhere in their history.
    Returns (base_sha, branch_name) or (None, None).
    """
    try:
        current = get_current_branch(repo_path)
        _log(f"[get_branch_base_info] Current branch: {current}")

        if not current or current == "DETACHED":
            _log("[get_branch_base_info] DETACHED HEAD state, cannot detect base")
            return None, None

        # Collect all local branches with their tip SHAs
        cmd_branches = ["git", "for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads/"]
        res_branches = subprocess.run(cmd_branches, cwd=repo_path, capture_output=True, text=True, encoding='utf-8', errors='replace')
        head_sha = get_full_head_sha(repo_path)

        others = []
        for line in res_branches.stdout.strip().split('\n'):
            parts = line.strip().split(maxsplit=1)
            if len(parts) == 2:
                tip_sha, branch = parts
                if branch == current:
                    continue
                if tip_sha == head_sha:
                    _log(f"[get_branch_base_info] Skipping sibling branch '{branch}' (same tip as HEAD)")
                    continue
                others.append(branch)

        _log(f"[get_branch_base_info] Found {len(others)} candidate upstream branch(es)")

        if not others:
            _log("[get_branch_base_info] No other branches found to compare against")
            return None, None

        # Try candidates in priority order: master > main > anything else
        PREFERRED = ["master", "main"]
        candidates = [b for b in PREFERRED if b in others] + [b for b in others if b not in PREFERRED]

        for upstream in candidates:
            cmd_mb = ["git", "merge-base", "HEAD", upstream]
            res_mb = subprocess.run(cmd_mb, cwd=repo_path, capture_output=True, text=True, encoding='utf-8', errors='replace')
            if res_mb.returncode == 0:
                base_sha = res_mb.stdout.strip()
                if base_sha:
                    # Sanity check: ensure there is at least 1 commit after the base
                    cmd_check = ["git", "rev-list", f"{base_sha}..HEAD"]
                    res_check = subprocess.run(cmd_check, cwd=repo_path, capture_output=True, text=True, encoding='utf-8', errors='replace')
                    unique = [c for c in res_check.stdout.strip().split('\n') if c.strip()]
                    _log(f"[get_branch_base_info] merge-base with '{upstream}': {base_sha[:8]}, unique commits: {len(unique)}")
                    if unique:
                        _log(f"[get_branch_base_info] Detected base: SHA={base_sha[:8]}..., branch={upstream}")
                        return base_sha, upstream

        _log("[get_branch_base_info] No diverging base found against any candidate upstream")
        return None, None

    except Exception as exc:
        _log(f"[git_helpers] get_branch_base_info raised: {exc}")
        return None, None

def commit_exists(repo_path, commit_id):
    """Checks whether a commit-like revision (SHA, short SHA, or ref) resolves
    to an existing commit in the repository."""
    try:
        cmd = ["git", "rev-parse", "--verify", "--quiet", f"{commit_id}^{{commit}}"]
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, encoding='utf-8', errors='replace')
        return result.returncode == 0
    except Exception:
        return False

def branch_exists(repo_path, branch_name):
    """Checks if a local or remote branch exists.

    Accepts a short name (``feature``) or a qualified remote branch from any
    configured remote (``origin/feature``, ``upstream/feature``).
    """
    if not branch_name:
        return False
    try:
        for ref in (f"refs/heads/{branch_name}",
                    f"refs/remotes/{branch_name}"):
            result = subprocess.run(
                ["git", "show-ref", "--verify", ref],
                cwd=repo_path, capture_output=True,
            )
            if result.returncode == 0:
                return True
        for remote in get_remotes(repo_path):
            result = subprocess.run(
                ["git", "show-ref", "--verify",
                 f"refs/remotes/{remote}/{branch_name}"],
                cwd=repo_path, capture_output=True,
            )
            if result.returncode == 0:
                return True
        # Preserve conventional fallback even when only stale tracking refs
        # for origin exist.
        return _remote_ref_exists(repo_path, f"origin/{branch_name}")
    except Exception:
        return False


def validate_branch_name(repo_path, branch_name):
    """Validate a new local branch name.

    Returns ``(ok, error_message)``.  Uses Git's own ref-format rules so
    names are checked identically to ``git branch``.
    """
    name = (branch_name or "").strip()
    if not name:
        return False, "Branch name cannot be empty."
    if name.startswith("-"):
        return False, f"Invalid branch name '{name}'."
    try:
        result = subprocess.run(
            ["git", "check-ref-format", "--branch", name],
            cwd=repo_path, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )
    except Exception as exc:
        return False, str(exc)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        return False, detail or f"Invalid branch name '{name}'."
    return True, ""


def local_branch_exists(repo_path, branch_name):
    """Return True when a local branch ref exists (ignores remote branches)."""
    if not branch_name:
        return False
    try:
        result = subprocess.run(
            ["git", "show-ref", "--verify", "--quiet",
             f"refs/heads/{branch_name}"],
            cwd=repo_path, capture_output=True,
        )
        return result.returncode == 0
    except Exception:
        return False


def create_branch(repo_path, branch_name, start_point):
    """Create a local branch at *start_point* without checking it out.

    Returns ``(ok, error_message)``.
    """
    name = (branch_name or "").strip()
    ok, error = validate_branch_name(repo_path, name)
    if not ok:
        return False, error
    if local_branch_exists(repo_path, name):
        return False, f"Branch '{name}' already exists."
    try:
        result = subprocess.run(
            ["git", "branch", name, start_point],
            cwd=repo_path, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )
        if result.returncode == 0:
            return True, ""
        detail = (result.stderr or result.stdout or "").strip()
        return False, detail or f"git branch exited with code {result.returncode}"
    except Exception as exc:
        return False, str(exc)


def list_local_branches(repo_path):
    """Return local branches as dicts with name, short SHA, subject, is_current.

    The currently checked-out branch is sorted first, then alphabetically.
    """
    try:
        result = subprocess.run(
            ["git", "for-each-ref",
             "--format=%(refname:short)\t%(objectname:short)\t%(subject)",
             "refs/heads/"],
            cwd=repo_path, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )
        if result.returncode != 0:
            return []
        current = get_current_branch(repo_path)
        branches = []
        for line in result.stdout.splitlines():
            if not line.strip():
                continue
            parts = line.split("\t", 2)
            if len(parts) < 2:
                continue
            name = parts[0]
            sha = parts[1]
            subject = parts[2] if len(parts) > 2 else ""
            branches.append({
                "name": name,
                "sha": sha,
                "subject": subject,
                "is_current": name == current,
            })
        branches.sort(key=lambda b: (not b["is_current"], b["name"].casefold()))
        return branches
    except Exception as exc:
        _log(f"[git_helpers] list_local_branches failed: {exc}")
        return []


def list_branches(repo_path, include_remote=True):
    """Return local branches followed by remote-tracking branches.

    Every entry has ``name``, ``sha``, ``subject``, ``is_current`` and
    ``is_remote``. Remote entries include branches from every configured
    remote and are sorted alphabetically after the local branches.
    """
    branches = list_local_branches(repo_path)
    for branch in branches:
        branch["is_remote"] = False
    if not include_remote:
        return branches
    try:
        result = subprocess.run(
            ["git", "for-each-ref",
             "--format=%(refname:short)\t%(objectname:short)\t%(subject)",
             "refs/remotes/"],
            cwd=repo_path, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )
        if result.returncode != 0:
            return branches
        remote_branches = []
        for line in result.stdout.splitlines():
            if not line.strip():
                continue
            parts = line.split("\t", 2)
            if len(parts) < 2:
                continue
            name = parts[0]
            if not name or name.endswith("/HEAD"):
                continue
            remote_branches.append({
                "name": name,
                "sha": parts[1],
                "subject": parts[2] if len(parts) > 2 else "",
                "is_current": False,
                "is_remote": True,
            })
        remote_branches.sort(key=lambda b: b["name"].casefold())
        branches.extend(remote_branches)
    except Exception as exc:
        _log(f"[git_helpers] list_branches failed: {exc}")
    return branches


def rename_branch(repo_path, old_name, new_name):
    """Rename a local branch. Returns ``(ok, error_message)``."""
    old = (old_name or "").strip()
    new = (new_name or "").strip()
    if not local_branch_exists(repo_path, old):
        return False, f"Local branch '{old}' does not exist."
    if old == new:
        return False, "New branch name must be different from the current name."
    ok, error = validate_branch_name(repo_path, new)
    if not ok:
        return False, error
    if local_branch_exists(repo_path, new):
        return False, f"Branch '{new}' already exists."
    try:
        result = subprocess.run(
            ["git", "branch", "-m", old, new],
            cwd=repo_path, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )
        if result.returncode == 0:
            return True, ""
        detail = (result.stderr or result.stdout or "").strip()
        return False, detail or f"git branch -m exited with code {result.returncode}"
    except Exception as exc:
        return False, str(exc)


def delete_branch(repo_path, branch_name, force=False):
    """Delete a local branch. Safe delete unless ``force=True``."""
    name = (branch_name or "").strip()
    if not local_branch_exists(repo_path, name):
        return False, f"Local branch '{name}' does not exist."
    if name == get_current_branch(repo_path):
        return False, f"Cannot delete the current branch '{name}'."
    flag = "-D" if force else "-d"
    try:
        result = subprocess.run(
            ["git", "branch", flag, name],
            cwd=repo_path, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )
        if result.returncode == 0:
            return True, ""
        detail = (result.stderr or result.stdout or "").strip()
        return False, detail or f"git branch {flag} exited with code {result.returncode}"
    except Exception as exc:
        return False, str(exc)


def normalize_branch_ref(repo_path, branch_name):
    """Converts a user-typed branch name into a ref that ``git log`` accepts.

    Returns the name unchanged when it resolves to a local or qualified
    remote ref. Otherwise, if the short name exists on a remote, returns the
    qualified ``<remote>/<name>`` so history loads deterministically instead
    of relying on git's DWIM guessing (which is ambiguous with multiple
    remotes). When several remotes match, ``origin`` is preferred.
    """
    try:
        cmd = ["git", "show-ref", "--verify", f"refs/heads/{branch_name}"]
        if subprocess.run(cmd, cwd=repo_path, capture_output=True).returncode == 0:
            return branch_name
        if _remote_ref_exists(repo_path, branch_name):
            return branch_name
        matches = []
        for remote in get_remotes(repo_path):
            candidate = f"{remote}/{branch_name}"
            if _remote_ref_exists(repo_path, candidate):
                matches.append(candidate)
        if len(matches) == 1:
            return matches[0]
        if matches:
            for candidate in matches:
                if candidate.startswith("origin/"):
                    return candidate
            return matches[0]
    except Exception:
        pass
    return branch_name


def get_branch_names(repo_path, include_remote=True):
    """Returns local branch names plus remote ones from every remote."""
    try:
        patterns = ["refs/heads/"]
        if include_remote:
            patterns.append("refs/remotes/")
        cmd = ["git", "for-each-ref", "--format=%(refname:short)"] + patterns
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True,
                                check=True, encoding='utf-8', errors='replace')
        names = []
        for line in result.stdout.splitlines():
            name = line.strip()
            if not name or name.endswith("/HEAD"):
                continue
            names.append(name)
        return names
    except subprocess.CalledProcessError as exc:
        err = exc.stderr.strip() if exc.stderr else str(exc)
        _log(f"[git_helpers] get_branch_names: git for-each-ref failed: {err}")
        return []

def resolve_ref(repo_path, ref):
    """Resolves a git ref/SHA (e.g. 'HEAD~3', 'origin/main', a full/short SHA) to a full SHA."""
    try:
        cmd = ["git", "rev-parse", ref]
        result = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, check=True, encoding='utf-8', errors='replace')
        return result.stdout.strip()
    except subprocess.CalledProcessError:
        return None


def checkout_branch(repo_path, branch_name):
    """Checks out a local branch or creates a local tracking branch.

    Remote branches from any configured remote (``origin/feature``,
    ``upstream/feature``) create a local tracking branch; a unique short name
    is resolved to its remote first. Returns ``(ok, error_message)``.
    """
    if local_branch_exists(repo_path, branch_name):
        cmd = ["git", "checkout", branch_name]
    else:
        remote_ref = branch_name if _remote_ref_exists(repo_path, branch_name) else ""
        if not remote_ref:
            normalized = normalize_branch_ref(repo_path, branch_name)
            if normalized != branch_name and _remote_ref_exists(
                    repo_path, normalized):
                remote_ref = normalized
        if remote_ref:
            _remote, local_name = split_remote_branch_ref(
                repo_path, remote_ref)
            if local_branch_exists(repo_path, local_name):
                return False, (
                    f"Local branch '{local_name}' already exists. "
                    f"Select '{local_name}' instead of '{branch_name}'."
                )
            cmd = ["git", "checkout", "-t", remote_ref]
        else:
            cmd = ["git", "checkout", branch_name]
    try:
        result = subprocess.run(
            cmd, cwd=repo_path, capture_output=True, text=True,
            encoding='utf-8', errors='replace',
        )
        if result.returncode == 0:
            return True, ""
        err = (result.stderr or result.stdout or "").strip() or f"git checkout exited with code {result.returncode}"
        return False, err
    except Exception as exc:
        return False, str(exc)
