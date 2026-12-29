#!/usr/bin/env python3
"""
Project: git-interactive-rebase-gui-tool
Description: A premium PySide6 GUI for interactive git rebasing, squashing, and rephrasing.
Author: shyjun(n.shyju@gmail.com)
Version: 1.0.0
Date: Feb 2026
"""
import argparse
import faulthandler
# Copyright (c) 2026 shyjun
# This project is licensed under the MIT License - see the LICENSE file for details.
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime

from lib.git_helpers import (
    STASH_NOTHING_STASHED,
    classify_tracked_changes,
    commit_file,
    discard_changes,
    get_branch_base_info,
    get_full_commit_message,
    get_full_head_sha,
    get_head_sha,
    get_merge_base,
    get_recent_history_start,
    get_stash_status,
    get_unstaged_files,
    normalize_branch_ref,
    perform_self_update,
    stash_changes,
    stash_pop,
    stash_pop_can_apply,
    validate_repo,
)
from lib.startup import default_location, repo_error_dialog
from lib.utils import get_assets_path
from lib.win_spawn import install as install_quiet_spawn

# GUI / PySide6 symbols are loaded lazily in _load_gui_imports() so CLI-only
# paths (--update, --version, --help) work even when PySide6 is not installed
# in the active Python environment.
QApplication = None
QMessageBox = None
QIcon = None
Qt = None
QTimer = None
GitInteractiveRebaseApp = None
get_theme_stylesheet = None
UnstagedChangesDialog = None
ProgressDialog = None
StashNoticeDialog = None
BulkCommitWorker = None
AmendWorker = None
is_pickable = None
recover_repository = None
install_excepthook = None
migrate_legacy_settings = None
tool_settings = None
install_unclean_exit_detection = None
_cli_quiet = False


def _log(msg):
    if not _cli_quiet:
        print(msg)


def _load_gui_imports():
    """Import PySide6 and GUI modules only when launching the GUI."""
    global _log, install_excepthook, migrate_legacy_settings, tool_settings
    global install_unclean_exit_detection
    global QApplication, QMessageBox, QIcon, Qt, QTimer
    global is_pickable, recover_repository, GitInteractiveRebaseApp, get_theme_stylesheet
    global UnstagedChangesDialog, ProgressDialog, StashNoticeDialog
    global BulkCommitWorker, AmendWorker

    from lib.app_window.helpers import _log as gui_log
    from lib.crash_report import install_excepthook as _install_excepthook
    from lib.settings_store import (
        migrate_legacy_settings as _migrate_legacy_settings,
        tool_settings as _tool_settings,
    )
    from lib.unclean_exit import install_unclean_exit_detection as _install_unclean
    from PySide6.QtWidgets import (
        QApplication as _QApplication,
        QMessageBox as _QMessageBox,
    )
    from PySide6.QtGui import QIcon as _QIcon
    from PySide6.QtCore import (
        Qt as _Qt,
        QTimer as _QTimer,
    )
    from lib.repo_picker import (
        is_pickable as _is_pickable,
        recover_repository as _recover_repository,
    )
    from lib.app_window import (
        GitInteractiveRebaseApp as _GitInteractiveRebaseApp,
        get_theme_stylesheet as _get_theme_stylesheet,
    )
    from lib.dialogs import (
        UnstagedChangesDialog as _UnstagedChangesDialog,
        ProgressDialog as _ProgressDialog,
        StashNoticeDialog as _StashNoticeDialog,
    )
    from lib.app_window.workers import (
        BulkCommitWorker as _BulkCommitWorker,
        AmendWorker as _AmendWorker,
    )

    _log = gui_log
    install_excepthook = _install_excepthook
    migrate_legacy_settings = _migrate_legacy_settings
    tool_settings = _tool_settings
    install_unclean_exit_detection = _install_unclean
    QApplication = _QApplication
    QMessageBox = _QMessageBox
    QIcon = _QIcon
    Qt = _Qt
    QTimer = _QTimer
    is_pickable = _is_pickable
    recover_repository = _recover_repository
    GitInteractiveRebaseApp = _GitInteractiveRebaseApp
    get_theme_stylesheet = _get_theme_stylesheet
    UnstagedChangesDialog = _UnstagedChangesDialog
    ProgressDialog = _ProgressDialog
    StashNoticeDialog = _StashNoticeDialog
    BulkCommitWorker = _BulkCommitWorker
    AmendWorker = _AmendWorker


def _report_repo_error(kind, message, allow_gui=True):
    """Report a repository validation failure.

    With a real display the user gets the usual dialog. Otherwise (headless,
    or Qt's offscreen platform) fall back to stderr so the process never
    blocks on an invisible modal dialog.
    """
    title, body = repo_error_dialog(kind, message)
    if allow_gui:
        _log(f"[error] {message}")
        QMessageBox.critical(None, title, body)
        return
    _log(f"[error] {title}: {message}")


def _classify_startup_stash_result(stash_sha, stash_err):
    """Classify ``stash_changes()`` output from startup.

    Returns ``(managed_sha, ack_message, error_detail)``. The
    ``STASH_NOTHING_STASHED`` sentinel is normalized to ``None`` so it can
    never be stored as a managed stash SHA or treated as truthy later.
    """
    if stash_sha is STASH_NOTHING_STASHED:
        return None, (
            "info", "No Changes Stashed",
            "There was nothing to stash (e.g. changes are in untracked files). "
            "Please handle them manually.",
        ), None
    if stash_sha is not None:
        _log(f"Changes stashed successfully (SHA: {stash_sha}).")
        return stash_sha, (
            "info", "Stash Successful",
            f"Changes stashed successfully (SHA: {stash_sha[:8]}).",
        ), None
    detail = f"\n\n{stash_err}" if stash_err else ""
    return None, None, detail


def _background_child_argv(argv, repo_path=None):
    """Return *argv* for the background child.

    ``--no-fork`` (and an explicit ``-C <repo_path>`` when the user picked a
    different repository) are inserted before any ``--`` sentinel so argparse
    still parses them as flags.
    """
    child = list(argv)
    insert_at = child.index('--') if '--' in child else len(child)
    if repo_path:
        child[insert_at:insert_at] = ['-C', repo_path]
        insert_at += 2
    child.insert(insert_at, '--no-fork')
    return child


def main():
    global _cli_quiet

    # Print a native traceback if a native fault ever occurs (silent otherwise).
    faulthandler.enable()

    # Windows: suppress the console-window flash every git.exe child would
    # otherwise open. Must run before the first spawn (git #1 below).
    install_quiet_spawn()

    # 1. Runtime check for Git CLI
    if not shutil.which("git"):
        raise RuntimeError("Git CLI not found. Please install Git and ensure it is in PATH.")

    parser = argparse.ArgumentParser(description="git-interactive-rebase-gui-tool: A premium PySide6 GUI for interactive git rebasing.")
    parser.add_argument("-C", "--location", type=str, default=default_location())
    parser.add_argument("--base", type=str, default=None, help="Rebase base commit SHA or ref (replaces positional base commit).")
    parser.add_argument("--viewer-mode", action="store_true", help="Run in read-only viewer mode.")
    parser.add_argument("--update", action="store_true", help="Update the tool to the latest version and exit.")
    parser.add_argument("--version", action="store_true", help="Print the tool's version (short git id) and exit.")
    parser.add_argument("--no-fork", action="store_true", help=argparse.SUPPRESS)  # internal flag: already backgrounded
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose logging (perf, ctx, diff, stats, thread, progress)")
    parser.add_argument("-q", "--quiet", action="store_true", help="Suppress routine log output; keep errors and warnings")
    parser.add_argument("positional", nargs="*", help="Branch, file, tag, or commit ref (auto-detected)")
    args = parser.parse_args()

    if args.quiet:
        _cli_quiet = True

    if args.version:
        # BUG-1 / BUG-12 fix: anchor to lib package, not the console-script wrapper.
        import lib
        tool_dir = os.path.abspath(os.path.join(os.path.dirname(lib.__file__), ".."))
        short_sha = get_head_sha(tool_dir)
        if short_sha == "Unknown":
            try:
                assets_dir = get_assets_path()
                vpath = os.path.join(assets_dir, "app_version.json")
                if os.path.exists(vpath):
                    with open(vpath, encoding='utf-8') as f:  # BUG-12 fix
                        data = json.load(f)
                        short_sha = data.get("sha", "Unknown")
            except Exception as exc:
                _log(f"[tool version] could not read app_version.json: {exc}")
        if not short_sha or short_sha == "Unknown":
            short_sha = "Unknown"
        else:
            short_sha = short_sha[:8]  # BUG-5 fix: always show abbreviated 8-char SHA
        print(f"git-interactive-rebase-gui-tool {short_sha}")
        sys.exit(0)

    if args.update:
        # BUG-1 fix: derive tool_dir from the lib package location, not __file__.
        # When installed via pip, __file__ is the generated console-script wrapper
        # inside /usr/local/bin/ (or equivalent), which is NOT the tool's root.
        # lib.__file__ is always inside site-packages/<lib>, so its parent is the
        # correct installation root regardless of how the tool was invoked.
        import lib
        tool_dir = os.path.abspath(os.path.join(os.path.dirname(lib.__file__), ".."))
        try:
            ok, message = perform_self_update(tool_dir, report=_log)
        except Exception as exc:
            ok, message = False, f"Update failed: {exc}"
        print(message)
        sys.exit(0 if ok else 1)

    _load_gui_imports()
    from lib.app_window.helpers import set_quiet, set_verbose
    if args.verbose:
        set_verbose(True)
    if args.quiet:
        set_quiet(True)
    install_excepthook()

    repo_path = os.path.abspath(os.path.expanduser(args.location))

    from lib.display_check import check_display, is_offscreen

    # Validate the repository before the background fork: the launcher is the
    # process the shell waits on, so a failure here must exit non-zero instead
    # of being reported by a detached child that already returned 0.
    repo_ok, repo_root, repo_error, repo_message = validate_repo(repo_path)
    recovered = False
    if not repo_ok:
        display_ok, _display_msg = check_display()
        allow_gui = display_ok and not is_offscreen()
        if allow_gui and is_pickable(repo_error):
            # Let the user point the tool at the right folder instead of
            # bouncing them out with an error.
            QApplication.instance() or QApplication(sys.argv)
            picked_ok, picked_root = recover_repository(repo_path, repo_error)
            if not picked_ok:
                _log("[info] repository selection cancelled.")
                sys.exit(1)
            repo_ok, repo_root = True, picked_root
            recovered = True
        else:
            if allow_gui:
                QApplication.instance() or QApplication(sys.argv)
            _report_repo_error(repo_error, repo_message, allow_gui=allow_gui)
            sys.exit(1)
    repo_path = repo_root

    # Fail fast, before forking, if no GUI display can be opened — Qt would
    # otherwise abort() with a fatal, uncatchable SIGABRT (headless SSH,
    # DISPLAY set but authorization missing, etc.).
    ok, msg = check_display()
    if not ok:
        _log(f"[error] {msg}")
        sys.exit(1)
    if is_offscreen():
        _log("[warn] QT_QPA_PLATFORM=offscreen: the tool will run without a visible window.")

    # --- Background launch so the terminal is not blocked ---
    # Re-launch ourselves as a detached child process so the shell gets its
    # prompt back immediately.  stdout/stderr are intentionally inherited so
    # all print() calls still appear in the same terminal.  Only stdin is
    # closed (DEVNULL) so the GUI doesn't accidentally read from the shell.
    # The --no-fork flag prevents the child from looping back here.
    import platform
    if not args.no_fork and platform.system() != "Windows":
        if sys.stdout and sys.stdout.isatty():
            # Insert --no-fork before any existing '--' sentinel so argparse
            # parses it as a flag; appending after '--' would make it a
            # positional argument, defeating the guard and forking forever.
            child_argv = _background_child_argv(
                sys.argv, repo_path if recovered else None
            )
            proc = subprocess.Popen(
                [sys.executable] + child_argv,
                stdin=subprocess.DEVNULL,
                # stdout / stderr inherited → prints still appear in terminal
                start_new_session=True,
            )
            _log(f"Tool started in background (PID {proc.pid})")
            sys.exit(0)

    # The background-launch block above exits the launcher process here, so
    # from this point on this process IS the tool (the forked child, or a
    # non-TTY run that never forked). Settings migration and the unclean-exit
    # marker belong to the tool alone - the launcher would only create a
    # marker to delete it again on its way out, which is pure noise (and a
    # bogus "Previous Run" dialog if the launcher is ever killed in between).

    # One-time: pull the old scattered .conf files into the one canonical
    # store (lib/settings_store.py) before anything reads settings.
    migrate_legacy_settings()
    _log(f"[settings] config file: {tool_settings().fileName()}")

    # Detect a previous run that did not exit normally (lib/unclean_exit.py).
    # Runs before any window exists; must never prevent startup.
    install_unclean_exit_detection()

    # Ignore SIGHUP so the app survives terminal close when launched with & (not available on Windows)
    import signal
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, signal.SIG_IGN)

    now = datetime.now()
    app_start_time = f"{now.strftime('%I.%M%p').lower()} {now.day}-{now.strftime('%b-%Y')}"
    _t = time.monotonic()
    head_sha = get_full_head_sha(repo_path)
    _log(f"[perf] get_full_head_sha(repo): {time.monotonic()-_t:.3f}s")
    import lib
    tool_dir = os.path.abspath(os.path.join(os.path.dirname(lib.__file__), ".."))
    _t = time.monotonic()
    tool_sha = get_head_sha(tool_dir)
    _log(f"[perf] get_head_sha(tool): {time.monotonic()-_t:.3f}s")
    if tool_sha == "Unknown":
        try:
            assets_dir = get_assets_path()
            vpath = os.path.join(assets_dir, "app_version.json")
            if os.path.exists(vpath):
                with open(vpath, encoding='utf-8') as f:  # BUG-12 fix
                    tool_sha = json.load(f).get("sha", "Unknown")
        except Exception as exc:
            _log(f"[tool version] could not read app_version.json: {exc}")
    if not tool_sha:
        tool_sha = "Unknown"
    _log(f"App started at {app_start_time} | Tool version: {tool_sha} | HEAD commit: {head_sha} | Repo: {repo_path}")

    # May already exist: install_unclean_exit_detection creates it for its
    # previous-run notification dialog when needed.
    app = QApplication.instance() or QApplication(sys.argv)

    # Global Ctrl+Q handler — closes the active window (any window)
    from PySide6.QtCore import QObject, QEvent
    class CtrlQFilter(QObject):
        def eventFilter(self, obj, event):
            if event.type() == QEvent.KeyPress:
                if event.key() == Qt.Key_Q and (event.modifiers() & Qt.ControlModifier):
                    active = app.activeWindow()
                    if active:
                        active.close()
                    return True
            return False
    app.installEventFilter(CtrlQFilter())

    # Set global application icon
    try:
        assets_dir = get_assets_path()
        icon_path = os.path.join(assets_dir, "app_icon.png")
        if os.path.exists(icon_path):
            app.setWindowIcon(QIcon(icon_path))
    except Exception as e:
        _log(f"Warning: Could not load application icon: {e}")

    # --- Detect positional arg types ---

    def _is_file(repo_path, arg):
        return os.path.isfile(os.path.join(repo_path, arg))

    def _is_dir(repo_path, arg):
        return os.path.isdir(os.path.join(repo_path, arg))

    def _is_branch(repo_path, arg):
        res = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", f"refs/heads/{arg}"],
            cwd=repo_path, capture_output=True
        )
        return res.returncode == 0

    def _is_tag(repo_path, arg):
        res = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", f"refs/tags/{arg}"],
            cwd=repo_path, capture_output=True
        )
        return res.returncode == 0

    def _is_commit_ref(repo_path, arg):
        res = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", arg],
            cwd=repo_path, capture_output=True
        )
        return res.returncode == 0

    positional = args.positional
    commit_sha = None
    base_branch = None
    detect_base = False
    browse_branch = None
    browse_file = None
    browse_tag_name = None

    if args.base:
        try:
            res = subprocess.run(["git", "rev-parse", args.base], cwd=repo_path, check=True,
                                 capture_output=True, encoding='utf-8', errors='replace')
            commit_sha = res.stdout.strip()
            _log(f"Using explicit --base '{args.base}' -> {commit_sha}")
        except Exception as e:
            _log(f"[error] could not resolve --base '{args.base}': {e}")
            QMessageBox.critical(None, "Invalid --base",
                f"Could not resolve base reference '{args.base}':\n\n{e}")
            sys.exit(1)
    elif len(positional) == 0:
        # No args: auto-detect base
        _log("No args provided. Will detect branch base after window opens.")
        _t = time.monotonic()
        try:
            base_sha = get_recent_history_start(repo_path, count=200)
        except Exception as e:
            _log(f"[error] could not read repository: {e}")
            QMessageBox.critical(None, "Repository error",
                f"Something went wrong reading this repository.\n\n{e}\n\n"
                "If a clone or other git operation is still running, "
                "wait for it to finish and try again.")
            sys.exit(1)
        _log(f"[perf] get_recent_history_start: {time.monotonic()-_t:.3f}s")
        commit_sha = base_sha
        detect_base = True
    elif len(positional) == 1:
        arg = positional[0]
        if _is_file(repo_path, arg):
            _log(f"Arg '{arg}' is a file. Opening file log.")
            browse_file = arg
        elif _is_dir(repo_path, arg):
            _log(f"Arg '{arg}' is a directory. Opening folder log.")
            browse_file = arg
        elif _is_branch(repo_path, arg):
            _log(f"Arg '{arg}' is a branch. Browsing branch.")
            browse_branch = normalize_branch_ref(repo_path, arg)
        elif _is_tag(repo_path, arg):
            _log(f"Arg '{arg}' is a tag. Browsing from tag.")
            browse_tag_name = arg
        elif _is_commit_ref(repo_path, arg):
            _log(f"Arg '{arg}' is a commit ref. Opening commit log viewer...")
            try:
                res = subprocess.run(["git", "rev-parse", arg], cwd=repo_path, check=True,
                                     capture_output=True, encoding='utf-8', errors='replace')
            except Exception as e:
                _log(f"[error] could not read repository: {e}")
                QMessageBox.critical(None, "Repository error",
                    f"Something went wrong reading this repository.\n\n{e}\n\n"
                    "If a clone or other git operation is still running, "
                    "wait for it to finish and try again.")
                sys.exit(1)
            browse_branch = res.stdout.strip()
            _log(f"Resolved '{arg}' -> {browse_branch}")
        else:
            QMessageBox.critical(None, "Error", f"Cannot understand argument: '{arg}'\n\nNot a file, directory, branch, tag, or commit reference.")
            sys.exit(1)
    elif len(positional) == 2:
        # Two args: <branch-or-tag> <file-or-dir>
        ref_arg, file_arg = positional
        if _is_file(repo_path, file_arg) or _is_dir(repo_path, file_arg):
            if _is_branch(repo_path, ref_arg):
                _log(f"Browsing branch '{ref_arg}', file '{file_arg}'")
                browse_branch = normalize_branch_ref(repo_path, ref_arg)
                browse_file = file_arg
            elif _is_tag(repo_path, ref_arg):
                _log(f"Browsing tag '{ref_arg}', file '{file_arg}'")
                browse_tag_name = ref_arg
                browse_file = file_arg
            else:
                QMessageBox.critical(None, "Error",
                    f"First argument '{ref_arg}' is not a branch or tag.")
                sys.exit(1)
        else:
            QMessageBox.critical(None, "Error",
                f"Second argument '{file_arg}' is not a valid file or directory path.")
            sys.exit(1)
    else:
        QMessageBox.critical(None, "Error", "Too many arguments. Use at most 2: <branch-or-tag> <file-or-dir>")
        sys.exit(1)

    # Apply global stylesheet before any dialog, so the startup unstaged-changes
    # dialog matches the themed look of the rest of the app.
    theme_name = tool_settings().value("theme", "light", type=str)
    QApplication.instance().setStyleSheet(get_theme_stylesheet(theme_name))

    # Check for unstaged changes (ignoring submodules as per design)
    created_stash_sha = None
    ack_messages = []  # (kind, title, text) shown after the main window appears
    deferred_selective_commit = False
    deferred_view_unstaged = False
    startup_undo_sha = None  # HEAD before a startup amend/bulk/commit-each so undo can restore it
    _t = time.monotonic()
    unstaged_files = get_unstaged_files(repo_path, ignore_submodules=True)
    _log(f"[perf] get_unstaged_files: {time.monotonic()-_t:.3f}s")
    if unstaged_files and not args.viewer_mode:
        dialog = UnstagedChangesDialog(len(unstaged_files), repo_path=repo_path, unstaged_files=unstaged_files)
        result = dialog.exec()

        if result == UnstagedChangesDialog.SelectiveCommitResult:
            # Defer until the main window exists so the dialog gets the app's
            # font/theme; runs through the shared handler.
            deferred_selective_commit = True
        elif result == UnstagedChangesDialog.ViewUnstagedResult:
            # 'Show unstaged changes' clicked before the main window exists -
            # open the viewer once the window is up (same deferral as above).
            deferred_view_unstaged = True
        elif result == UnstagedChangesDialog.Accepted:
            stash_sha, stash_err = stash_changes(repo_path)
            created_stash_sha, ack_message, error_detail = (
                _classify_startup_stash_result(stash_sha, stash_err)
            )
            if ack_message:
                ack_messages.append(ack_message)
            if error_detail is not None:
                QMessageBox.critical(None, "Error", f"Failed to stash changes. Please stash or commit manually.{error_detail}")
                sys.exit(1)
        elif result == UnstagedChangesDialog.CommitEachResult:
            startup_undo_sha = get_head_sha(repo_path)
            # We already have the files list
            progress = ProgressDialog("Committing Changes", f"Committing {len(unstaged_files)} files individually...", None)
            progress.show()
            QApplication.processEvents()

            success_count = 0
            committed_shas = []
            failed_files = []
            for i, f in enumerate(unstaged_files):
                progress.label.setText(f"Committing ({i+1}/{len(unstaged_files)}): {f}")
                QApplication.processEvents()
                ok, err = commit_file(repo_path, f, f"changes in {f}")
                if ok:
                    committed_shas.append(get_head_sha(repo_path)[:8])
                    success_count += 1
                else:
                    _log(f"Failed to commit {f}")
                    failed_files.append((f, err))

            progress.close()
            if committed_shas:
                ids = "\n".join(committed_shas)
                ack_messages.append(("info", "Commit Successful",
                                     f"Done. Successfully committed {success_count} file(s) individually.\n\nCommit IDs:\n{ids}"))
            if failed_files:
                fail_lines = "\n".join(f"  {name}: {err}".rstrip() for name, err in failed_files)
                ack_messages.append(("critical", "Some Commits Failed",
                                     f"Failed to commit {len(failed_files)} of {len(unstaged_files)} file(s):\n\n{fail_lines}"))
            _log(f"Successfully committed {success_count} files.")
        elif result == UnstagedChangesDialog.BulkCommitResult:
            startup_undo_sha = get_head_sha(repo_path)
            file_list = "\n".join(unstaged_files)
            default_msg = f"bulk commit (Number of modified files: {len(unstaged_files)})\n\nfiles:\n{file_list}"
            _font_size = int(tool_settings().value("font_size", 10))
            from lib.dialogs.commit_message_dialogs import NewCommitMessageDialog
            msg_dlg = NewCommitMessageDialog(
                "Bulk Commit",
                f"Committing all {len(unstaged_files)} modified file(s) into a single commit.",
                default_msg, _font_size, None,
                repo_path=repo_path, show_signoff=True,
            )
            if msg_dlg.exec() != 1:
                _log("Bulk commit cancelled by user.")
                ack_messages = []
                sys.exit(0)
            msg = msg_dlg.get_message()
            if not msg:
                _log("Bulk commit cancelled (empty message).")
                ack_messages = []
                sys.exit(0)
            signoff = msg_dlg.get_signoff()

            # Mirror the working reset-HEAD pattern: run the blocking git work
            # in a background thread (BulkCommitWorker) so the ProgressDialog's
            # exec() event loop stays live and paints.
            progress = ProgressDialog("Bulk Commit", "Staging and committing all changes...", None)
            _bulk_result = {}

            def _on_bulk_finished(success, detail):
                _bulk_result["ok"], _bulk_result["detail"] = success, detail
                progress.close()

            bulk_worker = BulkCommitWorker(
                repo_path, msg, unstaged_files, signoff=signoff)
            bulk_worker.git_finished.connect(_on_bulk_finished)
            bulk_worker.start()
            progress.exec()
            ok, detail = _bulk_result["ok"], _bulk_result["detail"]
            if ok:
                _log("Bulk commit successful.")
                ack_messages.append(("info", "Bulk Commit Successful",
                                     f"Done. Bulk commit successful.\n\nCommit ID:\n{get_head_sha(repo_path)[:8]}"))
            else:
                _log("Bulk commit failed.")
                ack_messages.append(("critical", "Error", f"Bulk commit failed.\n\n{detail}"))

        elif result == UnstagedChangesDialog.AmendResult:
            startup_undo_sha = get_head_sha(repo_path)
            old_head = get_head_sha(repo_path)
            # Mirror the bulk-commit message dialog: let the user edit HEAD's
            # message while amending the unstaged changes into it.
            _font_size = int(tool_settings().value("font_size", 10))
            from lib.dialogs.commit_message_dialogs import NewCommitMessageDialog
            default_msg = get_full_commit_message(repo_path, old_head) if old_head else ""
            msg_dlg = NewCommitMessageDialog(
                "Amend HEAD Commit",
                f"Amending all {len(unstaged_files)} unstaged change(s) into the HEAD commit.\n"
                "Edit the message below or keep it unchanged to preserve the original.",
                default_msg, _font_size, None,
                repo_path=repo_path, show_signoff=True,
            )
            if msg_dlg.exec() != 1:
                _log("Amend cancelled by user.")
                ack_messages = []
                sys.exit(0)
            msg = msg_dlg.get_message()
            if not msg:
                _log("Amend cancelled (empty message).")
                ack_messages = []
                sys.exit(0)
            signoff = msg_dlg.get_signoff()

            # Mirror the bulk-commit pattern: amend runs off-thread so the
            # ProgressDialog's exec() event loop stays live and paints.
            progress = ProgressDialog("Amending", "Staging and amending into HEAD...", None)
            _amend_result = {}

            def _on_amend_finished(success, detail):
                _amend_result["ok"], _amend_result["detail"] = success, detail
                progress.close()

            amend_worker = AmendWorker(
                repo_path, unstaged_files, msg, signoff=signoff)
            amend_worker.git_finished.connect(_on_amend_finished)
            amend_worker.start()
            progress.exec()
            ok, detail = _amend_result["ok"], _amend_result["detail"]
            if ok:
                new_head = get_head_sha(repo_path)
                _log("Amend successful.")
                ack_messages.append(("info", "Amend Successful",
                                     f"Done. Changes amended into HEAD commit.\n\nOLD COMMIT: {old_head[:8]}\nNEW COMMIT: {new_head[:8]}"))
            else:
                _log("Amend failed.")
                ack_messages.append(("critical", "Error", f"Amend failed.\n\n{detail}"))

        elif result == UnstagedChangesDialog.DiscardResult:
            startup_undo_sha = get_head_sha(repo_path)
            ok, detail = discard_changes(repo_path)
            if ok:
                _log("Unstaged changes discarded.")
                ack_messages.append(("info", "Discard Successful", "Done. Unstaged changes discarded (git checkout .)."))
            else:
                _log("Discard failed.")
                ack_messages.append(("critical", "Error", f"Discard failed.\n\n{detail}"))

        elif result == UnstagedChangesDialog.ViewerModeResult:
            args.viewer_mode = True
        else:
            _log("Exiting as requested by the user.")
            sys.exit(0)

    # Warn about staged changes (informational only)
    _t = time.monotonic()
    has_staged, _ = classify_tracked_changes(repo_path)
    _log(f"[perf] classify_tracked_changes: {time.monotonic()-_t:.3f}s")
    if has_staged:
        ack_messages.append(("info", "Staged Changes",
                             "You have staged changes in the repository.\n\n"
                             "Use Repo → Handle Staged Changes to commit, unstage, or discard them."))

    _t = time.monotonic()
    window = GitInteractiveRebaseApp(
        repo_path, commit_sha, app_start_time,
        base_branch=base_branch,
        viewer_mode=args.viewer_mode or bool(browse_branch or browse_file or browse_tag_name),
        browse_branch=browse_branch or browse_tag_name,
        browse_file=browse_file,
        browse_file_ref=(browse_tag_name or browse_branch) if browse_file else None,
        browse_tag=bool(browse_tag_name),
        cli_mode=bool(browse_branch or browse_tag_name),
        auto_detect_base=detect_base,
    )
    _log(f"[perf] GitInteractiveRebaseApp constructor: {time.monotonic()-_t:.3f}s")
    _t = time.monotonic()
    window.show()
    _log(f"[perf] window.show(): {time.monotonic()-_t:.3f}s")
    if startup_undo_sha:
        window.last_head = startup_undo_sha
        window.undo_btn.setEnabled(True)
    if created_stash_sha and created_stash_sha is not STASH_NOTHING_STASHED:
        window.app_managed_stash_sha = created_stash_sha
        window._update_stash_btn_visibility()
        window._flash_pop_stash_btn()

    # Highlight repo button when staged changes exist
    if has_staged:
        from lib.app_window.helpers import highlight_button_temporarily
        QTimer.singleShot(500, lambda: highlight_button_temporarily(window.repo_btn, blinks=5))

    # Deferred 'Commit Selectively' chosen at startup - run once the window is up.
    if deferred_selective_commit:
        QTimer.singleShot(0, window._commit_selectively_from_dialog)

    # Deferred 'Show unstaged changes' clicked at startup - open the viewer
    # once the window is up, parented to it so it stacks correctly.
    if deferred_view_unstaged:
        QTimer.singleShot(0, lambda: window.handle_view_unstaged_diff(parent=window))

    # Show any acknowledgment/error boxes only after the main window is up.
    if ack_messages:
        def _show_deferred_acks():
            for kind, title, text in ack_messages:
                if kind == "critical":
                    QMessageBox.critical(window, title, text)
                else:
                    QMessageBox.information(window, title, text)
        QTimer.singleShot(0, _show_deferred_acks)

    exit_code = app.exec()

    stash_sha = getattr(window, "app_managed_stash_sha", None)
    if stash_sha:
        status, _ = get_stash_status(repo_path, stash_sha)
        short_sha = stash_sha[:8]

        def show_missing_box(not_at_head):
            if not_at_head:
                text = (f"The stash created by app ({short_sha}) is found in stash list, but not at HEAD position. "
                        f"Please investigate and stash pop manually.\n\n"
                        f"Please note down the sha: {short_sha}")
            else:
                text = (f"The stash created during app start is missing. "
                        f"{short_sha} not found in stash list. "
                        f"Please investigate and stash pop manually.\n\n"
                        f"Please note down the sha: {short_sha}")
            StashNoticeDialog(text, stash_sha).exec()

        if status == "ERROR":
            QMessageBox.critical(
                None, "Error",
                f"Could not verify the status of the app-created stash ({short_sha}). "
                f"Please investigate and stash pop manually.\n\n"
                f"Please note down the sha: {short_sha}"
            )
        elif status == "NOT_FOUND":
            show_missing_box(not_at_head=False)
        elif status == "NOT_HEAD":
            show_missing_box(not_at_head=True)
        else:
            # Final reminder before exiting the process completely
            msg_box = QMessageBox(None)
            msg_box.setWindowTitle("Stash Reminder")
            msg_box.setText("A stash was created during this session. Do you want to stash pop it ??")
            yes_button = msg_box.addButton("Yes, stash pop now.", QMessageBox.YesRole)
            no_button = msg_box.addButton("No, i will do manually.", QMessageBox.NoRole)
            msg_box.exec()

            if msg_box.clickedButton() == yes_button:
                can_apply, conflict_detail = stash_pop_can_apply(repo_path, stash_sha)
                if not can_apply:
                    QMessageBox.warning(
                        None,
                        "Cannot Pop Stash",
                        f"Popping this stash would create a merge conflict (HEAD has moved since it was created), "
                        f"so it was not applied.\n\n"
                        f"{conflict_detail}\n\nThe stash (SHA: {short_sha}) was left untouched."
                    )
                else:
                    success, msg = stash_pop(repo_path, stash_sha)
                    if success:
                        _log(f"Stash {stash_sha[:8]}({msg}) popped successfully.")
                        QMessageBox.information(None, "Success", f"Stash {stash_sha[:8]}({msg}) popped successfully.")
                    else:
                        detail = f"\n\n{msg}" if msg else ""
                        QMessageBox.critical(None, "Error", "Failed to pop stash. You may need to do it manually." + detail)

    sys.exit(exit_code)

if __name__ == "__main__":
    main()
