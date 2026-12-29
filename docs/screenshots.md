# Screenshots & Feature Guide

Visual documentation for the Git Interactive Rebase GUI Tool. Each section describes a feature, with screenshots where useful.

**Note:** [Vim official repository](https://github.com/vim/vim) is used for demonstration purposes.

**Screenshots:** images are captured separately and stored in the [git-interactive-rebase-gui-tool-screenshots](https://github.com/shyjun/git-interactive-rebase-gui-tool-screenshots) repo under `screenshots/` (`.webp` format), referenced here as raw URLs.

---

## Table of Contents

1. [Launch](#1-launch)
2. [Main Interface](#2-main-interface)
3. [Context Menu](#3-context-menu)
4. [Repo Menu](#4-repo-menu)
5. [Configure Menu](#5-configure-menu)
6. [Multi-Select Menu](#6-multi-select-menu)
7. [File-Operations menu](#7-file-operations-menu)
8. [Search & Filter](#8-search--filter)
9. [Diff Search Bar](#9-diff-search-bar)
10. [Diff Viewer](#10-diff-viewer)
    - [10.1 Plain Diff](#101-plain-diff)
    - [10.2 File-wise Diff](#102-file-wise-diff)
    - [10.3 Tree-wise Diff](#103-tree-wise-diff)
    - [10.4 Diff at Bottom, Left, or Right Pane](#104-diff-at-bottom-left-or-right-pane)
11. [Diff Pane](#11-diff-pane)
12. [Rephrase Commit](#12-rephrase-commit)
13. [Drop Commit](#13-drop-commit)
14. [Reorder Commits](#14-reorder-commits)
15. [Multi-Select Actions](#15-multi-select-actions)
16. [Squash Commits](#16-squash-commits)
17. [Split Dialog](#17-split-dialog)
    - [17.1 Option 1: Move file(s) changes out of a commit](#option-1-move-files-changes-out-of-a-commit)
    - [17.2 Option 2: Split each file changes to separate commits](#option-2-split-each-file-changes-to-separate-commits)
    - [17.3 Option 3: Split all changes in one file to separate commits](#option-3-split-all-changes-in-one-file-to-separate-commits)
    - [17.4 Option 4: Drop file(s) changes from a commit](#option-4-drop-files-changes-from-a-commit)
18. [Refine Changes in File](#18-refine-changes-in-file)
    - [18.1 Selectively Drop Changes / Hunks](#181-selectively-drop-changes--hunks)
    - [18.2 Keep Only Selected Changes / Hunks](#182-keep-only-selected-changes--hunks)
    - [18.3 Move Selected Changes to a Separate Commit](#183-move-selected-changes-to-a-separate-commit)
    - [18.4 Edit Hunk](#184-edit-hunk)
19. [Uncommitted Changes Handling](#19-uncommitted-changes-handling)
    - [19.1 At Startup](#at-startup)
    - [19.2 During a Session: Rescan Repository](#during-a-session-rescan-repository)
    - [19.3 Commit Selectively](#commit-selectively)
        - [19.3.1 Hunk-level commit with git add -p](#hunk-level-commit-with-git-add--p)
20. [Reset Options](#20-reset-options)
21. [Rebase Options](#21-rebase-options)
22. [Remote and Upstream Operations](#22-remote-and-upstream-operations)
23. [Browse Branch](#23-browse-branch)
24. [Browse File Log](#24-browse-file-log)
25. [Browse Log of a Commit](#25-browse-log-of-a-commit)
26. [Browse Reflog](#26-browse-reflog)
27. [Browse Stashes](#27-browse-stashes)
28. [PR Diff / PR Preview](#28-pr-diff--pr-preview)
29. [Consolidated Diff](#29-consolidated-diff)
30. [Find Merge-base](#30-find-merge-base)
31. [Cherry-pick](#31-cherry-pick)
32. [Apply Patch](#32-apply-patch)
33. [Create Patch](#33-create-patch)
34. [Viewer Mode](#34-viewer-mode)
35. [Themes (Light / Dark)](#35-themes-light--dark)
36. [Zoom Controls](#36-zoom-controls)
37. [Mark / Unmark Commit](#37-mark--unmark-commit)
38. [Show Local Branches](#38-show-local-branches)
39. [Copy to Clipboard](#39-copy-to-clipboard)
40. [Update the Tool](#40-update-the-tool)
41. [Tag Commit](#41-tag-commit)
42. [Blame a file](#42-blame-a-file)
43. [Browse Tags](#43-browse-tags)
44. [External Tools Dialog](#44-external-tools-dialog)
45. [Handle Staged Changes](#45-handle-staged-changes)
46. [Commit Staged Changes Selectively](#46-commit-staged-changes-selectively)
47. [Add Untracked Files Dialog](#47-add-untracked-files-dialog)
48. [Staged / Unstaged Changes Warning at Startup / Rescan](#48-staged--unstaged-changes-warning-at-startup--rescan)
49. [Destructive Operations Blocked When Staged Changes Exist](#49-destructive-operations-blocked-when-staged-changes-exist)
50. [Auto-background on Launch](#50-auto-background-on-launch)
51. [Full Height Diff View](#51-full-height-diff-view)
52. [Collapsible Commit Details Header](#52-collapsible-commit-details-header)
53. [Collapsible File List in Diff Tabs](#53-collapsible-file-list-in-diff-tabs)
54. [Collapsible File List in Branch/Commit Dialogs](#54-collapsible-file-list-in-branchcommit-dialogs)
55. [Font Selection Dialog](#55-font-selection-dialog)
56. [Fault Handling](#56-fault-handling)
    - [56.1 Exception Handling](#561-exception-handling)
    - [56.2 Crash Handling](#562-crash-handling)
57. [Submodule Manager](#57-submodule-manager)
58. [Rename/Move a File/Folder](#58-renamemove-a-filefolder)
59. [Remove a File from Repo](#59-remove-a-file-from-repo)
60. [Preferences Window](#60-preferences-window)
61. [Branches Window](#61-branches-window)
62. [Keyboard Shortcuts](#62-keyboard-shortcuts)

---

## 1. Launch

Launch the application with auto-detected arguments, or start in read-only Viewer Mode.

**Launch forms:** after `pip install`, run `git_interactive_rebase`. If the command isn't found (common on Windows — the console-script exe lives in a Python `Scripts` folder that may not be on PATH), use `python -m git_interactive_rebase` instead; it works regardless of where pip installed the launcher. When running from a clone, use `python3 git_interactive_rebase.py` (as in the examples below).

**Requires a graphical display.** Plain SSH or headless (`init 3`) sessions are detected at startup and the tool exits cleanly with an error — SSH X forwarding (`ssh -X`) works on Linux.

### Option 1: Auto-detect branch base (default, recommended)

Just run the tool with **no arguments** — it automatically detects the base branch (for example, `main` or `master`) and shows the commits since the branch divergence point.

This is the most useful way to launch: it shows **only your branch's changes**, i.e. everything you've done since the branch split from the base — ideal for reviewing and cleaning up your feature branch before raising a PR.

If detection fails, it falls back to displaying the **200 most recent commits from HEAD**. In this case, a **Load 100 more** button appears in the status bar and at the bottom of the commit list — click it to extend the view further back in history, 100 commits at a time, until the root commit is reached.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/head-commits.webp`

![Launch Options](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/head-commits.webp)

**Description:** The screenshot above shows the application launched using `python3 git_interactive_rebase.py HEAD~N` (where `N` is the number of commits to show).

### Option 2: Pass a branch, file, tag, or commit ref

The tool auto-detects the type of positional arguments:

```bash
python3 git_interactive_rebase.py <branch>          # browse a branch (read-only)
python3 git_interactive_rebase.py <tag>             # browse from a tag (read-only)
python3 git_interactive_rebase.py <file>            # open file log (read-only)
python3 git_interactive_rebase.py <folder>          # open folder log (read-only, like gitk <folder>) — File-wise/Tree-wise tabs show only files under the folder
python3 git_interactive_rebase.py <commit-ref>      # start from a specific commit
python3 git_interactive_rebase.py <branch> <file>   # browse branch, filtered to file
python3 git_interactive_rebase.py <tag> <file>      # browse tag, filtered to file
python3 git_interactive_rebase.py <branch> <folder> # browse branch, filtered to folder
```

Detection priority: file → directory → branch → tag → commit ref → error.

You can specify commits using:

- A specific commit SHA
- `HEAD~N` to go back **N commits**
- `HEAD^^^...` where each `^` represents one commit

```bash
python3 git_interactive_rebase.py <commit-sha>
python3 git_interactive_rebase.py HEAD~N
python3 git_interactive_rebase.py HEAD^^^
```

### Option 3: Start in Viewer Mode (read-only)

Launch the tool with all history-modifying operations disabled. Useful for safely browsing a repository (see [Viewer Mode](#34-viewer-mode)).

```bash
python3 git_interactive_rebase.py --viewer-mode
```

### Option 4: Update the tool

Update to the latest version (git-clone installs refuse if the local clone has uncommitted changes) and exit:

```bash
python3 git_interactive_rebase.py --update
```

Print the tool's version (short git id) and exit:

```bash
python3 git_interactive_rebase.py --version
```

### Option 5: Verbose / Quiet logging

Enable verbose logging for debugging performance or UI issues. In normal mode, only errors and essential startup messages are shown. With `--verbose`, all internal timing and state logs (`[perf]`, `[ctx]`, `[diff]`, `[stats]`, `[thread]`, `[rescan]`) are printed. With `--quiet`, routine log output is suppressed and only errors and warnings are shown.

```bash
python3 git_interactive_rebase.py --verbose
python3 git_interactive_rebase.py -v
python3 git_interactive_rebase.py --quiet
python3 git_interactive_rebase.py -q
```

**Note:** If `git` is not installed or not in your PATH, the tool shows a "Git not found" dialog at startup and exits. If the current directory is not a valid git repository, a "Not a Git Repository" dialog is shown instead.

---

## 2. Main Interface

The main window displays your commit history in an interactive list with action controls.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/main-interface.webp`

![Main Interface](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/main-interface.webp)

**Description:** The main window shows the commit list with SHA, message, and branch indicators. The details panel displays commit metadata (SHA, author, date, changed files). A **diff pane** is docked on the right side (marked in the screenshot above) — click any commit to view its diff there (added lines in green, removed lines in red, with line numbers), in either **Plain Diff** or **File-wise Diff** mode (see [10](#10-diff-viewer) and [11](#11-diff-pane)). The top toolbar includes search (with **`<` / `>`** buttons to jump to the previous / next matching commit), the **Search Options** dropdown (Match Case / Whole Word / Display Only Matching), theme toggle, zoom controls, a **Git Diff** button (main window only — opens the unstaged-changes diff viewer with Plain / File-wise / Tree-wise tabs; shows *"No unstaged changes"* when there is nothing to view), a **Git Status** button (main window only — runs `git status` and shows the output in a dialog with a Copy to Clipboard button), a **Repo** menu (View PR Diff, View a Commit, Cherry-pick 1 Commit, Apply Patch, Add Untracked File(s), Handle Staged Changes, Browse Branch, Browse File Log, Blame a File, Browse Log of a Commit, Browse Reflog, Browse Stashes, Browse Tags, Open File at Commit, Find Merge-base, Rename/Move a File/Folder, Remove a File from Repo, Submodules, Checkout Branch, and Branches), and reset options.

The status bar always shows the running tool's version (`Version: <short-sha>`). It also holds a **Configure** button whose **Show/Hide** menu lets you toggle which markers/columns and controls are visible — each choice is remembered across sessions:

- **Show Remote Controls** → remote controls (fetch/pull, reset to upstream, push)
- **Show Rebase** → rebase markers
- **Show Multi-Select** → multi-select controls for squashing, marking, dropping, or moving commits
- **Show Local Branches** → local/remote branch names next to commits
- **Show Tags** → tag names next to commits (purple `{tag}` labels)
- **Show Stats** → per-commit line stats
- **Show Date** → commit dates
- **Show Author** → commit author names
- **Show Diffs** → the right-side diff pane
- **Reset Column Widths** → restore author, stats, and date column widths to defaults

The same visibility choices and Reset Column Widths button are available under **Configure → Preferences… → Appearance** (see [Preferences Window](#60-preferences-window)). The status bar also shows the commit count. Right-click any commit to access the context menu with all rebase actions.

---

## 3. Context Menu

Access all commit actions via right-click menu.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/main-menus.webp`

![Context Menu](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/main-menus.webp)

**Description:** Right-click any commit to see the context menu with all available actions:

- Show / View commit {sha} (opens the tabbed Plain + File-wise viewer)
- View commits in merge (for merge commits only — opens a browse-style window showing the commits from the merged branch)
- Create Patch (save the commit as a format-patch file, re-appliable via Apply Patch)
- Tag (create a lightweight or annotated git tag on the commit)
- Mark / Unmark commit
- Copy SHA / Copy Message / Copy Both
- Reset hard to this commit
- Reset HEAD to here (keep changes unstaged)
- Set Best Commit ID
- Rephrase
- Drop
- Revert
- Squash commits (with above / below, or select multiple)
- Move Commit (up / down, or drag to reorder)
- Split Commit (drop file(s) changes, move file(s) out, split to separate commits)
- Refine changes (hunk-level)
- Consolidated Diff (set start, diff to here, from here till HEAD, git difftool)
- Browse file log
- **Create Branch Here…** — at the bottom of the menu, after a separator following the clipboard actions; creates a local branch pointing at this commit without switching to it (see [Branches Window](#61-branches-window))

In the file-wise diff viewer and blame viewer, right-clicking a file also shows:

- Open → With System Default App
- Blame file
- Diff against a different version of this file (see [File-Operations menu](#7-file-operations-menu))

---

## 4. Repo Menu

The **Repo** button in the main window's toolbar groups the repository-wide tools in one menu.

**Description:** Click **Repo** in the toolbar to open the menu (see [Context Menu](#3-context-menu) screenshot). It offers:

- **View PR Diff** → Open a read-only **PR Preview** showing the combined branch diff versus its merge-base (see [PR Diff / PR Preview](#28-pr-diff--pr-preview))
- **View a Commit…** → Open any commit by SHA in a read-only tabbed viewer (Plain / File-wise diff)
- **Cherry-pick 1 Commit** → Cherry-pick a single commit by SHA (see [Cherry-pick](#31-cherry-pick))
- **Apply Patch…** → Apply a unified-diff or format-patch file, leaving the changes unstaged or committing them with the patch's own message (see [Apply Patch](#32-apply-patch))
- **Add Untracked File(s)…** → Stage untracked files or stage and commit/amend them (see [Add Untracked Files Dialog](#47-add-untracked-files-dialog))
- **Handle Staged Changes…** → Open the staged-changes dialog (see [Handle Staged Changes](#45-handle-staged-changes))
- **Browse Branch** → Open a read-only window of another branch's history (see [Browse Branch](#23-browse-branch))
- **Browse File Log** → Open a read-only window of a single file's history (see [Browse File Log](#24-browse-file-log))
- **Blame a File** → Open a read-only blame viewer for a single file (see [Blame a file](#42-blame-a-file))
- **Browse Log of a Commit** → Open a read-only history window for any commit SHA or ref, prompted with the number of commits to show (see [Browse Log of a Commit](#25-browse-log-of-a-commit))
- **Browse Reflog** → Open a read-only window of the repository's HEAD reflog (see [Browse Reflog](#26-browse-reflog))
- **Browse Tags** → Open a read-only window listing all tags with their commit info (see [Browse Tags](#43-browse-tags))
- **Browse Stashes** → Open a read-only window of the repository's stash list (see [Browse Stashes](#27-browse-stashes))
- **Open File at Commit…** → Browse and open a file at any commit, branch, or tag with the system default app. Enter a SHA/branch/tag, type or browse for a file, and open that version of the file (see [Open with System Default App](#102-file-wise-diff))
- **Find Merge-base…** → Compute the merge-base between the current branch and another branch (see [Find Merge-base](#30-find-merge-base))
- **Rename/Move a File/Folder…** → Rename or move a file/folder in the working tree, then choose **Stage** (index only), **Commit** (new commit), or **Amend** (into HEAD, message editable); the commit/amend dialogs open before anything moves, so cancelling aborts cleanly (see [Rename/Move a File/Folder](#58-renamemove-a-filefolder))
- **Remove a File from Repo…** → Remove a tracked file/folder from the working tree (`git rm`, folders removed recursively), then choose **Stage** (index only), **Commit** (new commit), or **Amend** (into HEAD, message editable); a Yes/No confirmation appears before anything is deleted and warns when uncommitted changes would be discarded (`git rm -f`) — untracked paths are rejected, since they have no history to restore from (see [Remove a File from Repo](#59-remove-a-file-from-repo))
- **Submodules…** → Open the manager for submodules and embedded gitlinks — stage, discard, or commit pointer changes (see [Submodule Manager](#57-submodule-manager))
- **Checkout Branch** → Switch to another local branch, or create a local tracking branch from a `<remote>/*` branch on any configured remote (`origin/*`, `upstream/*`, …), after confirming the working tree is clean; disabled while a rebase is in progress. Short names resolve when they uniquely match a remote branch (or prefer `origin`). Undo/redo, failsafe, BEST_COMMITID, and consolidated-diff targets are reset/re-based to the new branch
- **Branches…** → Open the branch window to switch, browse, rename, or delete local branches, browse/switch remote-tracking branches from all configured remotes, and create local tracking branches where appropriate (see [Branches Window](#61-branches-window))

---

## 5. Configure Menu

The **Configure** button in the status bar controls which markers, columns, and panels are visible, and provides Preferences, Reset Preferences, and update actions.

**Description:** Click **Configure** in the status bar to open the menu (see [Context Menu](#3-context-menu) screenshot). The **Show/Hide** submenu lets you toggle each item; the choices are remembered across sessions:

- **Show Remote Controls** → remote controls (fetch/pull, reset to upstream, push)
- **Show Rebase** → rebase markers (see [Rebase Options](#21-rebase-options))
- **Show Multi-Select** → multi-select controls for squashing, marking, dropping, or moving commits
- **Show Local Branches** → local/remote branch names next to commits (see [Show Local Branches](#38-show-local-branches))
- **Show Tags** → tag names next to commits (see [Tag Commit](#41-tag-commit))
- **Show Stats** → per-commit line stats
- **Show Date** → commit dates
- **Show Author** → commit author names
- **Show Diffs** → the right-side diff pane (see [Diff Pane](#11-diff-pane))
- **Reset Column Widths** → restore author, stats, and date column widths to defaults

The same visibility settings and Reset Column Widths action are also in **Configure → Preferences… → Appearance** (see [Preferences Window](#60-preferences-window)).

The menu also includes:

- **Fonts** → Choose the monospace font family and size (see [Font Selection Dialog](#55-font-selection-dialog)); also available under Preferences → Appearance → Font
- **External tools integration** → Configure diff tool (Not configured / Git configured / Custom command); shares the same panel as Preferences → External Tools (see [External Tools Dialog](#44-external-tools-dialog))
- **Help** → links to the demo video, README, and contact
- **Check for updates** → compares the running version against the remote
- **Check for updates at startup** → tickable option to auto-check on launch (default: enabled)
- **Preferences…** → Open the Preferences window for Appearance, Commit, External Tools, Updates, Repository, and Advanced settings (see [Preferences Window](#60-preferences-window))
- **Reset Preferences** → confirm, clear all preferences — including theme, font, visibility, update checks, external tool choice, and per-repository overrides — back to defaults, and restart
- **Restart** → only shown when running from a cloned repository; restarts the tool with the latest source

---

## 6. Multi-Select Menu

The **Perform action on selected commits** menu lists the actions that can be applied to the commits checked in multi-select mode.

**Description:** (see [Context Menu](#3-context-menu) screenshot)

**Description:** Enter multi-select mode with **Select multiple commits**, then open the **Perform action on selected commits** menu (next to the selection button). Each commit gets a tick box, and the menu offers the following actions based on how many commits are checked:

- **Squash selected commits** → Available when **2 or more** adjacent commits are checked (see [Squash Commits](#16-squash-commits))
- **Mark selected commits** → Available when **1 or more** commits are checked (see [Mark / Unmark Commit](#37-mark--unmark-commit))
- **Drop selected commits** → Available when **1 or more** commits are checked (see [Drop Commit](#13-drop-commit))
- **Move selected commits** → Shows a hint explaining that a contiguous (adjacent) block of checked commits can be dragged to a new position (see [Reorder Commits](#14-reorder-commits))

The actions are described in detail in [Multi-Select Actions](#15-multi-select-actions).

---

## 7. File-Operations menu

Right-click a file in the **File-wise Diff** tab for per-file actions.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/commit-viewer-and-file-operations-menu.webp`

![File-Operations menu](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/commit-viewer-and-file-operations-menu.webp)

**Description:** Right-click any file in the file-wise file list to open the context menu. The available actions depend on how the viewer was opened.

**Multi-select:** when more than one file is checked, single-file actions are greyed out — **Open with System Default App**, **Blame file**, **Diff against a different version of this file**, **Copy filename**, **Copy full path**, **Rename onwards**, **Remove onwards**, **Refine**, and **Browse file log**. Right-clicking still works, and the bulk **Move / Drop** actions remain enabled and apply to **every** checked file.

**Always available (all modes):**

- **Open → With System Default App** — opens the file using the system's default application. When the viewer is browsing a different branch or commit, the file is extracted via `git show` to a temp location first.
- **Blame file** → Opens a read-only blame viewer (see [Blame a file](#42-blame-a-file))
- **Diff against a different version of this file** → Opens a dialog to diff the file against a different commit, branch, or tag using `git difftool`. The dialog matches the "Open File at Commit" layout: ref combo on top, editable file path with Browse (resolves files at the selected ref, so renamed files are handled). Warns if no difftool is configured, verifies the file exists at the target ref before running, and shows a message if the file content is identical at both versions.
- **Copy filename to clipboard**
- **Copy fullpath to clipboard** — copies the full repository path of the file
- **Browse file log** → opens a read-only viewer of that file's history

**When the commit is in the current branch** (right-click **Show / View commit {sha}**, or double-click from the main list, and not in browse/viewer mode):

- **Move [selected file(s)] changes out of this commit** — move changes to a new commit (disabled when the commit has only one file; label updates dynamically: "Move **selected file** changes…" / "Move **selected files** changes…" / "Move file changes…" depending on how many files are checked)
- **Drop [selected file(s)] changes from this commit** — drop changes from the commit (disabled when the commit has only one file; same dynamic label pattern as Move)
- **Remove file from this commit onwards**
- **Refine/Edit changes in selected file**

When the viewer was opened by SHA via **Repo → View a Commit…**, the commit may be arbitrary (even outside the current branch), so only the safe actions (**Open**, **Copy filename**, **Copy fullpath**, **Blame file**, **Browse file log**) are shown.

---

## 8. Search & Filter

Quickly locate commits using live search and advanced filtering options.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/search-filter.webp`

![Search & Filter](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/search-filter.webp)

**Description:** Click the search bar or press `/` to focus it. Type to filter commits live. Matching commits are shown instantly as you type.

Filtering supports the following modes (enable one or multiple at the same time for more precise searching):

- **Message / SHA** → Search by commit message text or SHA (short, partial, or full 40-character SHA-prefix)
- **Filenames** → Search commits that modified a specific file
- **Diff** → Search inside commit diff/content (runs in the background; requires at least **3 characters**)
- **Author** → Search by author name or email

**Search Options** (dropdown next to the search bar):

- **Match Case** → Match exact letter case
- **Whole Word** → Match complete words only (always starts **off** on each launch)
- **Display Only Matching** → Hide non-matching commits; matching commits are bolded when this is off

**`<` / `>` buttons** (between the search bar and Search Options): jump to the previous / next matching commit. Navigation wraps around at the ends, skips hidden rows, and the buttons are disabled while there are no matches. Hold a button to keep stepping.

This is especially useful when trying to locate where a change was introduced and you only remember a filename, symbol, function name, commit message, or code snippet.

Press `Esc` to clear the search and return to the full commit history.

---

## 9. Diff Search Bar

Quickly search for text inside any displayed diff.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/diff-search.webp`

![Diff Search Bar](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/diff-search.webp)

**Description:** The diff search bar is a shared toolbar available in **every** diff view — the main window's **Plain Diff** / **File-wise Diff** / **Tree-wise Diff** tabs, the **View a Commit** viewer, **PR Diff / Unstaged Diff**, the **Split / Drop / Confirm** dialogs, and the **Commit Selectively** preview. It is visible by default; press `Ctrl+F` to focus it.

Search supports:

- **Previous / Next navigation (`<` / `>`)** → Jump between matches
- **Match counter** → Shows current match position (e.g., `2/10`)
- **Match highlighting** → Matching text gets a blue background wash and bold text for easy visibility
- **⚙ Gear menu** (right side) → additional options:
  - **Match Case** → Match exact letter case
  - **Whole Word** → Match complete words only
  - **Regular Expression** → Use regex patterns for search
  - **Line Numbers** → Highlight matching line numbers
  - **Line Wrap** → Wrap long lines to fit the view width

Press `Esc` to clear the search.

---

## 10. Diff Viewer

The commit diff can be viewed in three modes (tabs):

- **Plain Diff** → the full commit diff in one scrollable view (see [10.1](#101-plain-diff))
- **File-wise Diff** → the commit's changes listed file by file (see [10.2](#102-file-wise-diff))
- **Tree-wise Diff** → the commit's changes in a folder/file tree with stats (see [10.3](#103-tree-wise-diff))

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/plain-file-tree-diff.webp`

![Plain / File-wise / Tree-wise Diff](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/plain-file-tree-diff.webp)

**File list toolbar:** Every file list in the diff viewer — the File-wise list, the Tree-wise tree, and the equivalent lists in dialogs such as Branch Diff, Single Commit View, Split/Drop, Commit Selectively, Commit Staged Selectively, and Add Untracked Files — has a **hover-revealed floating toolbar**. Move the mouse over the list to reveal a small four-button strip pinned to the list's top-right corner:

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/file-list-hover-toolbar.webp`

![File list hover toolbar](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/file-list-hover-toolbar.webp)

- **Filter files** (magnifier) — opens a filter bar **docked as a row above the list** (the list shrinks, so no file row — including the selected one — is ever covered; closing the row collapses it again), and type to narrow the list live: matching names are highlighted in yellow, an `N/M` counter shows matches out of visible entries, and the `<` / `>` buttons jump between matches. In the tree, typing a folder name shows all of its files with the tree auto-expanded to them. Checkboxes on hidden rows are preserved, and the filter closes automatically when the list reloads (e.g. switching commits). Press **Esc** in the filter input, or click ✕, to clear it.
- **Select all** (✓) — check every file in the list in one click (both the file list and the tree stay in sync, and the diff pane refreshes once).
- **Select none** (✗) — uncheck every file in one click.
- **Show only selected** (eye) — a **sticky toggle**: while it is on, unchecked rows are hidden so you can see and untick exactly what is still selected — unticked rows stay visible until you toggle the mode off. It combines with the text filter (both must match), re-applies after Select all / Select none, does not change your current selection, and turns off automatically when the list reloads (e.g. switching commits). The eye gets an accent ring while active.

Select all, Select none, and Show only selected are available wherever the toolbar appears, including the Commit Selectively, Split, and Drop dialogs.

---

### 10.1 Plain Diff

Browse a commit's diff as a single combined view.

**Description:** The **Plain Diff** tab shows the full commit diff in one scrollable, syntax-highlighted view with line numbers — useful for reviewing the complete change set at a glance (see screenshot above).

---

### 10.2 File-wise Diff

Browse a commit's changes file by file.

**Description:** Switch to the **File-wise Diff** tab (in the right panel, or in the commit viewer) to list all changed files for the selected commit. Select any file to view its specific diff. This makes it easy to understand what each file contributed to the commit. Renames are shown as one `old => new` row. Deleted files are marked as `filename (Deleted)` and new files as `filename (Added new file)` (see screenshot above).

Right-click a file in the file-wise file list for per-file actions — see [File-Operations menu](#7-file-operations-menu) for the full list of available actions.

---

### 10.3 Tree-wise Diff

Browse a commit's changes as a folder/file tree with per-file stats.

**Description:** Switch to the **Tree-wise Diff** tab to view the commit's changes organized as a hierarchical folder tree. Each folder shows a combined `+N/-M` stat count, and each file shows its own `+N/-M` stats. Click a folder to expand/collapse it. Click a file to view its diff in the panel below. Click a folder to view a concatenated diff of all files inside. Right-click a file for the same actions as the File-wise Diff tab (see screenshot above).

The tree supports zoom and theme colors — font size and colors follow the Plain Diff view settings. Hovering the tree reveals the filter button (see the file list filter note in [Diff Viewer](#10-diff-viewer)): type a file or folder name to narrow the tree, with matches highlighted as you type.

This tab is available in the main window, the Single Commit View dialog, and the Branch Diff dialog.

---

### 10.4 Diff at Bottom, Left, or Right Pane

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/diff-at-right-pane.webp`

![Diff at Right Pane](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/diff-at-right-pane.webp)

**Description:** The Single Commit View and Branch Diff dialogs (Consolidated Diff, PR Diff, Unstaged/Staged viewers) offer three diff layouts, switched with radio buttons in the header:

- **Diff: Bottom** (default) → each tab shows the file list on top and its diff pane below it.
- **Diff: Left** → the diff moves to a dedicated pane on the left side spanning the **full dialog height**. The file lists then fill the full tab height, and the left pane shows the diff of whichever tab is active — the Plain Diff, or the checked files in File-wise / Tree-wise.
- **Diff: Right** → the diff moves to a dedicated pane on the right side spanning the **full dialog height**. The file lists then fill the full tab height, and the right pane shows the diff of whichever tab is active — the Plain Diff, or the checked files in File-wise / Tree-wise.

The full-height side pane makes long diffs easier to review and lets you keep the file list and diff visible side by side: click or check files on one side and read their diff on the other without any vertical cramping.

The choice is remembered across sessions. Switching to **Diff: Left** or **Diff: Right** widens the dialog as needed, and the splitter between the panes can be dragged to rebalance the space.

---

## 11. Diff Pane

A diff viewer is docked at the right side of the main window.

**Description:** A diff viewer is docked towards the main window's right-side pane (see [Main Interface](#2-main-interface) screenshot, right side highlighted). Click any commit to view its diff there — added lines in green, removed lines in red, with line numbers. The pane offers three modes: **Plain Diff**, **File-wise Diff**, and **Tree-wise Diff** (see [10](#10-diff-viewer)).

- **Configure → Show/Hide → Show Diffs** toggles the right-side diff pane; the choice is remembered across sessions. The diff pane is **visible by default**.
- The File-wise and Tree-wise lists in this pane support the hover-revealed file list filter (see [Diff Viewer](#10-diff-viewer)).

---

## 12. Rephrase Commit
Update the commit message without changing the commit contents.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/rephrase-and-drop-commit.webp`

![Rephrase Commit](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/rephrase-and-drop-commit.webp)

**Description:** Right-click a commit and select "Rephrase" to open the rephrase dialog. Edit the commit message and click **"Proceed"** to apply the new message. Clicking **"Cancel"**, pressing `Esc`, or closing the window asks **"Discard Commit Message?"** first (default **No**), so an accidental keystroke cannot lose your edits.

---

## 13. Drop Commit
Remove a commit entirely from the history.

**Description:** Right-click a commit and select "Drop" to see a confirmation dialog. Confirm to remove the commit from the history. This action is irreversible without resetting. (See [Rephrase Commit](#12-rephrase-commit) screenshot for the dialog style.)

---

## 14. Reorder Commits
Change commit order to organize history before rebasing.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/drag-reorder.webp`

![Reorder Commits](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/drag-reorder.webp)

**Description:** Reorder commits using either drag-and-drop or quick move actions from the context menu.

Available options include:

- **Drag to Reorder** → Click and drag a commit to a new position in the history
- **Move Up / Move Down** → Move a commit relative to nearby commits using the context menu
- **Swap with Above / Below Commit** → Quickly exchange positions with adjacent commits

A visual indicator shows where the commit will be placed before confirming the reorder.

Merge commits are supported — when reordering merge commits, the tool uses `--rebase-merges` to preserve the branch topology. In multi-select mode you can also drag a whole block of adjacent (contiguous) checked commits to a new position together (see [Multi-Select Actions](#15-multi-select-actions)).

---

## 15. Multi-Select Actions

Perform an action on multiple commits at once — squash an adjacent range, mark many commits, drop several in one go, or reorder a contiguous block. The **Perform action on selected commits** menu is shown in the [Multi-Select Menu](#6-multi-select-menu) screenshot.

Enter multi-selection mode with the **Select multiple commits** button in the toolbar (or via the context menu), then check the commits you want to act on. Each commit gets a tick box; the **Perform action on selected commits** menu (next to the selection button) offers the available actions based on how many commits are checked:

- **Squash selected commits** → Available when **2 or more** adjacent commits are checked. Opens the squash dialog to combine them into one (see [Squash Commits](#16-squash-commits))
- **Mark selected commits** → Available when **1 or more** commits are checked. Marks all checked commits at once (see [Mark / Unmark Commit](#37-mark--unmark-commit))
- **Drop selected commits** → Available when **1 or more** commits are checked. Drops the checked commits one by one, **newest first**. If a drop fails part-way through, you can **skip that commit and continue** with the remaining pending ones, or **stop** and handle it manually (see [Drop Commit](#13-drop-commit))
- **Move selected commits** → Available when **1 or more** commits are checked. Shows a hint explaining that a contiguous (adjacent) block of checked commits can be dragged to a new position to reorder them together (see [Reorder Commits](#14-reorder-commits)).
- **Create patch(s) from selected commits** → Available when **1 or more** commits are checked. Opens a submenu with two options:
  - **Consolidated single patch** → Combines all selected commits into one unified-diff file (requires **2 or more** commits). A save dialog lets you choose the output file.
  - **Multiple patches** → Creates one format-patch file per commit in a chosen folder (requires **1 or more** commits). Each patch carries the commit's own message, so it round-trips through [Apply Patch](#32-apply-patch).
- **Git Difftool (requires exactly 2 commits)** → Available when **exactly 2** commits are checked. Shows a confirmation dialog with the command, then runs `git difftool <sha1> <sha2>` to open your configured difftool.
- **Drag to reorder** → In multi-select mode you can also click and drag the checked commits as a group to a new position. The checked commits must form one **adjacent (contiguous) block**; dragging works like the normal reorder drag (see [Reorder Commits](#14-reorder-commits)). A confirmation dialog shows the range being moved before it is applied.

To leave selection mode without acting, click **Cancel multiple selection** (or press `Esc`, or use the context menu) to deselect everything and return to normal mode.

---

## 16. Squash Commits
Combine multiple commits into one.

### Option 1: Squash Commit with above / below commit

Squash a commit with its immediate neighbor (above or below).

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/squash-context-menu.webp` (context menu)

![Squash Context Menu](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/squash-context-menu.webp)

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/squash-dialogue.webp` (dialog)

![Squash Dialog](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/squash-dialogue.webp)

**Description:** Right-click a commit and select "Squash with above" or "Squash with below" to open the squash dialog. You can either select a commit message from one of the commits being squashed, or enter your own custom commit message. Click "Confirm" to apply. The dialog also includes a **Sign off** checkbox (see the sign-off note below).

### Option 2: Select multiple commits and squash them together

Squash multiple adjacent commits at once.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/squash-dialogue.webp`

![Multi Squash](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/squash-dialogue.webp)

**Description:** In multi-select mode (see [Multi-Select Actions](#15-multi-select-actions)), select multiple adjacent commits by clicking on them, then choose **Squash selected commits** from the **Perform action on selected commits** menu (or use the context menu) to open the squash dialog. Edit the combined commit message in the dialog and click "Confirm" to apply. This dialog includes the same **Sign off** checkbox.

> **Sign off:** The **Sign off** checkbox adds a `Signed-off-by: Name <email>` trailer (the same result as `git commit -s`) using the repository's `user.name` and `user.email`. It starts checked when the effective default is on — resolved as repository override → global Preferences default → off (see [Preferences Window](#60-preferences-window)). If the Git identity is not configured, the checkbox is disabled with a message. Existing `Signed-off-by` trailers are preserved and Git does not duplicate the same signer. Manage the global default in **Configure → Preferences… → Commit** and per-repository overrides in **Repository**.

---

## 17. Split Dialog
Break a commit into multiple smaller commits by file or change.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/split-context-menu.webp`

![Split Context Menu](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/split-context-menu.webp)

The **Split Commit** submenu offers:

- **drop selected file(s) changes from this commit** — Drop file changes from a commit (see Option 4 below)
- **move selected file(s) changes out of this commit** — Move file changes to a new commit (see Option 1 below)
- **split each file changes to separate commits** — One commit per changed file (see Option 2)
- **split all changes in one file to separate commits** — Per-hunk split for single-file commits (see Option 3)

The menu labels update dynamically based on how many files are checked in the diff pane:

- "drop **selected file** changes from this commit" / "move **selected file** changes out of this commit" — one file checked
- "drop **selected files** changes from this commit" / "move **selected files** changes out of this commit" — two or more files checked
- "drop file changes from this commit" / "move file changes out of this commit" — no files checked (acts on the right-clicked file)

### Option 1: Move file(s) changes out of a commit

Move changes of one or more files to a separate commit (only for commits with multiple file changes).

The dialog presents two tabs with checkboxes:

- **Filewise Diff** tab — a flat list of changed files with checkboxes and per-file `+N / -M` stats
- **Tree-wise Diff** tab — a folder/file tree with checkboxes and per-folder stats

Check any number of files in either tab. Selections are **synchronized bidirectionally** between tabs — check a file in Filewise and it is checked in Tree-wise, and vice versa. Checking a folder checks all its children. The diff pane below shows the combined diff of all checked files.

Click a tab title to collapse/expand the file list (▶/▼ arrows). Use **Ctrl+F** to search within the diff.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/split-move-single-file-1.webp`

![Split Move Single File 1](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/split-move-single-file-1.webp)

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/split-move-single-file-2.webp`

![Split Move Single File 2](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/split-move-single-file-2.webp)

### Option 2: Split each file changes to separate commits

Available only in commits with multiple file changes. Creates one commit per changed file.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/split-each-to-separate.webp`

![Split Each to Separate](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/split-each-to-separate.webp)

### Option 3: Split all changes in one file to separate commits

Breaks all changes in a single file into individual commits per file change. Available only in commits with single file changes.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/split-all-to-separate.webp`

![Split All to Separate](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/split-all-to-separate.webp)

### Option 4: Drop file(s) changes from a commit

Drop (discard) the changes of one or more files from a commit without creating a new commit. Available only for commits with multiple file changes.

The dialog presents the same two-tab UI as the Move dialog (see Option 1 above):

- **Filewise Diff** tab — checkboxes with per-file stats
- **Tree-wise Diff** tab — folder tree with checkboxes and stats
- Bidirectional sync between tabs
- Collapsible file lists (click tab titles)
- Combined diff preview of checked files
- **Ctrl+F** search

Check the files whose changes you want to drop, then click **Drop selected file changes from this commit**. A confirmation dialog shows the files being dropped before proceeding.

The operation uses interactive rebase to un-stage the target files and re-commit the remaining ones with the original commit message. After success, the original commit is selected (now containing only the remaining files).

---

## 18. Refine Changes in File
Selectively refine changes/hunks inside a file within a commit.

This is useful when a file accidentally contains mixed changes such as feature work, debug code, documentation updates, or unrelated edits.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/refine-changes-in-file-1.webp`

![Refine Changes in File](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/refine-changes-in-file-1.webp)

**Description:** Select one or more hunks using the checkboxes. Use **Select All / Deselect All** to quickly adjust selection. Depending on the action chosen, selected or unselected hunks are retained, removed, or moved.

---

### 18.1 Selectively Drop Changes / Hunks

Drop only selected changes/hunks from a file while keeping the remaining changes in the commit intact.

**Description:** Select the hunks to remove and click **"Drop Selected Hunks"**.

- **Checked hunks** → Removed from the commit
- **Unchecked hunks** → Kept in the commit

Useful for removing accidental debug code, temporary changes, or unrelated edits.

---

### 18.2 Keep Only Selected Changes / Hunks

Keep only selected changes/hunks and drop everything else from the file within the commit.

**Description:** Select the hunks you want to retain and click **"Apply Only Selected Hunks"**.

- **Checked hunks** → Kept in the commit
- **Unchecked hunks** → Dropped from the commit

Useful when a commit contains mixed or unrelated changes and only part of it should remain.

---

### 18.3 Move Selected Changes to a Separate Commit

Move selected changes/hunks into a new separate commit.

**Description:** Select the hunks to move and click **"Move Selected Changes to New Commit"**.

- **Checked hunks** → Moved to a new commit
- **Unchecked hunks** → Remain in the current commit

Useful when a change accidentally landed in the wrong commit. Move it out, reorder the new commit, and squash it with the intended commit later.

---

### 18.4 Edit Hunk

Edit a selected hunk using a lightweight patch editor.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/refine-changes-in-file-2.webp`

![Edit Hunk](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/refine-changes-in-file-2.webp)

**Description:** Right-click a hunk and choose **"Edit Hunk"** to manually modify the patch content before applying changes.

The editor allows fine-grained cleanup of a hunk by directly editing the patch text.

Features include:

- **Editable patch content** → Modify added/removed lines directly
- **Reset to Original Hunk** → Restore the original patch if needed
- **Apply** → Save valid patch changes
- **Cancel** → Discard edits

> **Note:** Only valid patch/diff format edits are supported. Invalid edits may fail to apply.

Useful for quickly cleaning up accidental changes, temporary code, debug prints, small formatting fixes, or unwanted lines before finalizing commit history.

---

## 19. Uncommitted Changes Handling

Safely handle uncommitted changes (both staged and unstaged) — both when launching the app and while it is already running.

When uncommitted changes are detected, the tool pauses and provides multiple safe options before continuing.

### Repository State Requirements

History-rewriting operations (rephrase, drop, squash, split, reorder, refine) require a **clean working tree and index** — no staged or unstaged changes. If the repository contains:

- unstaged changes, or
- staged changes

these operations are disabled with a warning directing you to handle them first.

**`git commit --amend` is different:** staged changes can be intentionally included in the amended HEAD commit, so amend remains available when appropriate. Interactive rebase is different: Git requires the index to be clean before starting the rebase.

### At Startup

**Description:** If unstaged or uncommitted changes are detected during launch, the tool shows a warning dialog and provides multiple ways to safely proceed. See [Staged / Unstaged Changes Warning at Startup / Rescan](#48-staged--unstaged-changes-warning-at-startup--rescan) for the screenshot.

Available options include:

- **Stash and proceed to app** → Temporarily stash current changes and launch the application. When exiting the app, if it was launched this way, you are prompted to directly **stash pop** and restore the changes. A **Pop Managed Stash** button appears in the toolbar while a stash exists.
- **Commit Selectively** → Choose which files (or diff hunks) to commit before starting the app (see [Commit Selectively](#commit-selectively))
- **Commit each file changes separately and start app** → Automatically create one commit per modified file before launch
- **Commit all unstaged changes to a single "bulk" commit** → Opens a commit message dialog (pre-filled with file list) and saves all current changes into one commit
- **Amend all changes to the current `HEAD` commit** → Amend HEAD commit with the unstaged changes; a commit-message dialog opens pre-filled from the current HEAD message, so you can edit it or keep it unchanged (cancel aborts the amend)
- **Discard changes** → Discard the unstaged changes
- **Start in Viewer Mode** → Start the app in viewer mode. No history modifying operations will be allowed (see [Viewer Mode](#34-viewer-mode))
- **Exit** → Cancel launch and resolve changes manually

> **Note:** Untracked files are **not considered** during this process and are left untouched (not stashed or modified).

### During a Session: Rescan Repository

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/rescan-repository.webp`

![Rescan Repository for Changes](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/rescan-repository.webp)

**Description:** The application can remain open while you continue working in your editor or terminal. If new unstaged or uncommitted changes are introduced outside the tool, use **Rescan Repository** to re-evaluate the repository state. The rescan first refreshes the commit history (same as the **Refresh** button), then checks the working tree.

When unstaged changes are detected, the tool provides the same safe handling options available during startup (see [Staged / Unstaged Changes Warning at Startup / Rescan](#48-staged--unstaged-changes-warning-at-startup--rescan)). When only staged changes are present (no unstaged changes), a warning dialog appears with the **Repo** button highlighted, directing you to **Repo → Handle Staged Changes**.

- Stash changes and continue
- Commit Selectively (choose which files / hunks to commit)
- Commit each file separately
- Commit all unstaged changes into a single bulk commit (with editable message)
- Amend all changes to the current `HEAD` commit
- Discard the changes
- Switch to Viewer Mode
- **Close** the dialog and resolve changes manually — the last button reads **Close** here (at startup the same button reads **Exit**, which quits the tool)

If an app-created stash already exists, new changes are **merged into the existing stash** rather than creating a second one. In **Viewer Mode**, history-modifying rescan options are disabled (see [Viewer Mode](#34-viewer-mode)).

This makes it easy to keep the application open throughout a development session while safely incorporating newly created changes into your interactive rebase workflow.

### Commit Selectively

Pick exactly which **files** — or even individual **hunks** — to commit, leaving the rest untouched for later. Ideal when your working tree holds a *mix* of unrelated changes.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/commit-selectively.webp`

![Commit Selectively](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/commit-selectively.webp)

**Description:** Open **Commit Selectively** from the unstaged-changes dialog (at startup or via **Rescan Repository**). A dialog lists every modified file with a checkbox and its `+N -M` stats; the bottom pane shows the **combined diff** of the checked files (with a separator before each file). Use **Select All / Deselect All** and the live counter to adjust quickly. Then choose:

- **Commit Selected Files** → Stage the checked files and commit them (a message dialog opens)
- **commit --amend selected files** → Stage the checked files and amend into HEAD (message pre-filled from HEAD, editable)
- **Drop Selected Files** → Discard unstaged changes for the checked files (`git checkout -- <files>`) with a Yes/No confirmation. The dialog refreshes in-place after the drop — dropped files disappear from the list, counter updates, and the diff pane recalculates.
- **git add -p** → Drill into individual **hunks** of the checked files (see below)

Unchecked files stay completely untouched, and cancelling at any point leaves the repository unchanged. The file list has the hover-revealed filter for narrowing long change sets (see [Diff Viewer](#10-diff-viewer)).

#### Hunk-level commit with `git add -p`

Stage *parts* of a file — perfect when one file contains mixed edits (feature code + debug prints, real change + formatting churn).

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/git-add-p-hunks.webp`

![Git Add -p Hunk Selection](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/git-add-p-hunks.webp)

**Description:** Click the orange **git add -p** button. Every hunk of the checked files is listed, **grouped under a per-file header**, each with its own checkbox showing the `Change N` label, diff header, line count, and syntax-coloured body. Then finish with:

- **git commit** → Stage only the *checked* hunks and commit with a new message
- **git commit --amend** → Stage only the checked hunks and amend into HEAD (message pre-filled, editable)

**What happens to the rest:**

- **Checked hunks** → staged and committed
- **Unchecked hunks** → stay untouched in the working tree, available for a later commit
- **Binary / no-hunk files** → a checked file with no parseable hunks is staged whole, so it is not silently lost

Cancelling at any point stages nothing, and a failed staging/commit resets the index so nothing is half-committed. Complements [Refine Changes in File](#18-refine-changes-in-file): refine mixed changes out of past commits, and use `git add -p` to keep future commits clean from the start.

> **Sign off note:** Commit, amend, rephrase, and squash dialogs include a **Sign off** checkbox that adds a `Signed-off-by: Name <email>` trailer (the same result as `git commit -s`) using the repository's `user.name` and `user.email`. It starts checked when the effective default is on — resolved as repository override → global Preferences default → off — and is disabled with a message if the Git identity is not configured. Existing `Signed-off-by` trailers are preserved and Git does not duplicate the same signer. This covers commit/amend, rephrase, squash (above/below and multi-select), staged and selective commits, hunk commits, untracked-file commits, bulk commit/amend, rename/move, remove-file, and submodule pointer commits; other history rewrites such as refine/move-hunk, split, cherry-pick, and revert are unchanged. Manage the global default in **Configure → Preferences… → Commit** and per-repository overrides in **Repository** (see [Preferences Window](#60-preferences-window)).

> **Submodule note:** **Bulk Commit** and **Amend** now commit exactly the file list they show — a submodule pointer change is never silently swept in. Commit pointer changes deliberately via **Repo → Submodules…** (see [Submodule Manager](#57-submodule-manager)). Discard, stash, and the selective-commit flows were already pathspec-based and unaffected.

---

## 20. Reset Options
Fail-safe options to reset your branch to a safe state.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/reset-options.webp`

![Reset Options](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/reset-options.webp)

**Description:** Use the "Reset" menu to access fail-safe options:

- **Reset to Best Commit ID**: Reset to a user-defined safe commit. To set the Best Commit ID, right-click any commit and select "Set Best Commit ID"
- **Reset to Start Time Head**: Reset to the commit state when the app launched
- **Reset to Custom Commit**: Choose any commit to reset to

Right-click a commit and select **"Reset HEAD to here (keep changes unstaged)"** to run `git reset --mixed` and reset HEAD to a commit while keeping all changes in your working directory as unstaged changes.

---

## 21. Rebase Options
Rebase your commits onto a different branch.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/rebase-options.webp`

![Rebase Options](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/rebase-options.webp)

**Description:** Click "Rebase" to open the rebase dialog. Choose to rebase onto:

- master
- main
- A custom branch

The rebase runs in the background without blocking the UI.

The Rebase button can be hidden or shown via **Configure → Show/Hide → Show Rebase** in the status bar (see [2. Main Interface](#2-main-interface)); the choice is remembered across sessions.

---

## 22. Remote and Upstream Operations

Keep your branch in sync with the **right remote** — which is not always `origin`. The toolbar group is titled **Remote / Upstream** and supports forks and repositories with multiple remotes.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/origin-options.webp` (Remote / Upstream group)

![Remote and Upstream Operations](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/origin-options.webp)

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/push-dialog.webp` (push dialog)

![Push Dialog](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/push-dialog.webp)

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/fetch-progress.webp` (fetch/pull progress dialog)

![Fetch Progress](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/fetch-progress.webp)

**Description:** The **Remote / Upstream** group in the toolbar provides remote operations. All of them run in the background with a progress dialog, are disabled in viewer mode, and refresh the commit list (and any open browse windows) when done.

The progress dialog shows git's **real progress**: the current phase (Counting → Compressing → Receiving → Resolving deltas) with a live percentage, each phase restarting from 0. Operations that report nothing (local commands, `git ls-remote`) keep the indeterminate bar.

- **Abort button** (fetch, the pull flow's fetch stage, and push): stops the transfer immediately, switches the label to *Aborting…*, and finishes as **"Aborted by user"** — an information box, not an error, and no history refresh (nothing changed). The button is one-shot, and Esc/window-close stay blocked as before.
- **No overall timeout**: a slow-but-healthy transfer runs as long as it needs; only a remote that goes **completely silent for 2 minutes** is stopped automatically ("No response from remote after 120s").
- The **`git pull --rebase` / `git pull` stage has no Abort button** — killing it mid-flight would leave the repository stuck mid-rebase. The fetch stage right before it is abortable, and closing the tool aborts any running operation so no `git` process is left behind.

### 22.1 How the upstream is resolved (pull and reset)

Pull and reset-to-upstream use the same resolution order:

1. **Configured upstream first.** If the branch has an upstream configured (for example `main` tracks `upstream/main`), that exact ref is used.
2. **Safe fallback when no upstream is configured.**
   - `origin/<branch>` if that remote-tracking ref exists; otherwise
   - the only matching `<remote>/<branch>` when exactly one configured remote has that branch name.
3. **No guessing otherwise.** If the target is missing or ambiguous, the operation refuses with a warning and changes nothing.

A configured upstream is **never** silently replaced by `origin`. If `main` is configured to track `upstream/main` but that ref has not been fetched yet, the tool says *"No upstream branch found for 'main'."* — choose **Fetch only** (or run `git fetch upstream`), then fetch again.

| Branch configuration | Available tracking refs | Resolved target |
|---|---|---|
| `main` tracks `upstream/main` | `origin/main`, `upstream/main` | `upstream/main` |
| No upstream configured | `origin/feature` exists | `origin/feature` |
| No upstream configured | only `upstream/topic` exists | `upstream/topic` |
| No upstream configured | `fork-a/topic` and `fork-b/topic` exist, no `origin/topic` | none — warning (ambiguous) |
| Configured `upstream/main`, not fetched yet | `origin/main` exists | none — warning to fetch first |

### 22.2 Fork workflow example (`origin` = fork, `upstream` = canonical)

A typical GitHub fork setup:

```bash
git clone git@github.com:me/project.git   # origin = your fork
cd project
git remote add upstream git@github.com:org/project.git
git fetch upstream
git branch --set-upstream-to=upstream/main main
```

With that configuration:

- **Pull** resolves `upstream/main`, fetches from `upstream`, previews conflicts against `upstream/main`, and runs the pull against `upstream main`.
- **Reset to upstream** labels itself `git reset --hard upstream/main` and resets to the canonical branch.
- **Push** defaults according to Git's push-remote configuration. Because `main` tracks `upstream/main`, plain precedence points at `upstream` unless you set a push remote for your fork:

```bash
# Per-branch default (recommended):
git config branch.main.pushRemote origin

# Or repository-wide fallback:
git config remote.pushDefault origin
```

You can also open the Push dialog and pick **origin** in the **Remote** drop-down for a one-off push without changing config.

### 22.3 Pull flow

- **git fetch/pull** opens the **Pull** dialog (yellow icon, three radio options, Cancel/action buttons where the action reads **Fetch** for the fetch option and **Pull** otherwise). The dialog title and subtitle show the resolved upstream, for example **Pull from upstream** and *"Fetch updates from `upstream/main`…"*.

  - **Fetch only** (`git fetch`) — updates remote-tracking refs only; never touches your branch or working tree, and needs no upstream. If the target was resolved via fallback rather than branch config, the fetch names that remote explicitly.
  - **Fetch and merge** (default, `git pull --no-rebase`) — runs `git fetch`, then previews the merge with the read-only `git merge-tree` against the **same resolved upstream** that the pull will use. If any conflict is likely, the pull is **not run**, and the warning names the resolved upstream and conflicting files so you can resolve them yourself; otherwise the merge runs.
  - **Fetch and rebase** (`git pull --rebase`) — same fetch + conflict pre-check, then rebases your local commits on top of the resolved upstream when safe.
  - The merge/rebase options require a resolved upstream and a clean working tree (no unstaged changes). The actual pull passes the resolved remote and branch explicitly, e.g. `git pull --no-rebase --progress upstream main`, so the conflict preview and execution cannot target different branches.

### 22.4 Reset to upstream

- **git reset --hard <upstream>** — the button label updates dynamically after refresh:
  - `git reset --hard upstream/main` when `main` tracks `upstream/main`;
  - `git reset --hard origin/<branch>` for the normal single-remote/fallback case;
  - `git reset --hard (no upstream)` when no safe target exists.

  With a target, the confirmation dialog names the exact ref (e.g. **Confirm Reset to Upstream** / `reset --hard upstream/main`). An undo snapshot is taken first, and if `HEAD` already equals that upstream commit the app reports **Nothing to do** without touching anything. With no resolved target, no reset is offered.

### 22.5 Push target and Remote selector

- **git push [--force]** — opens a dialog with a **Remote** drop-down listing every configured remote and a subtitle that updates to the selected target. The default remote follows Git precedence:
  1. `branch.<name>.pushRemote`
  2. `remote.pushDefault`
  3. `branch.<name>.remote` (the branch's configured remote/upstream)
  4. `origin` if present, otherwise the first configured remote (or `origin` as the final label when no remote is configured)

  The chosen remote and branch are included explicitly in the command:

  ```
  git push origin main
  git push --force origin main
  git push --force-with-lease origin main
  ```

  Pushing a detached HEAD is refused with a warning because there is no current branch to name. In fork workflows, set `branch.main.pushRemote origin` (or `remote.pushDefault origin`) for a persistent default, or select `origin` in the dialog when needed.

### 22.6 Remote branch discovery, marker colours, and checkout

- Branch pickers, **Browse Branch**, **Checkout Branch**, and commit branch labels enumerate **all configured remotes** under `refs/remotes/*` (excluding `*/HEAD`), not just `origin/*`.
- Remote branch labels from any configured remote (for example `origin/main`, `upstream/main`, `upstream/release`) are styled as remote (orange); local branches remain green.
- Short names in branch pickers/browsing resolve to a remote only when they uniquely match one remote branch; local branches always win, and `origin` is preferred if several remotes match the same short name.
- Selecting a remote branch in **Checkout Branch** creates a local tracking branch with `git checkout -t <remote>/<branch>` and refuses if the local branch already exists (selecting local `topic` instead of `upstream/topic`, for example).
- **Branches…** (Repo menu) now lists local branches followed by remote-tracking branches from all configured remotes. Remote rows are read-only for rename/delete, but can be **Switch to** (creates a local tracking branch) or **Browse branch**; see [Branches Window](#61-branches-window).

### 22.7 Preferences label

The visibility preference is labelled **Show Remote Controls** instead of **Show Origin**. The underlying saved key (`show_origin_options`) is unchanged, so existing visibility choices carry over across upgrades.

For a deeper walkthrough, troubleshooting, and safety notes, see [Remote & Upstream Workflows](remote-workflows.md).

---

## 23. Browse Branch
Open any other branch's history in a separate read-only window.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/browse-branch.webp`

![Browse Branch](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/browse-branch.webp)

**Description:** Use **Repo → Browse Branch** and choose a branch (and how many commits to show). The branch history opens in a non-modal, read-only window — styled with a dimmed grey "viewer" overlay so you always know it is read-only and distinct from the main window. You can:

- Select a single commit, or check multiple commits in multi-select mode
- **Cherry-pick selected commit(s)** into your current branch (oldest-first order)
- **View Commit** in a tabbed diff viewer (right-click context menu)
- Copy SHA / message to the clipboard
- Refresh the branch history

### Selecting Multiple Commits & Cherry-picking

Click **Select commits** to enter checkbox selection mode, then tick the commits you want to bring over. Click **Cherry-pick selected commit(s)** to apply them to your current branch:

- A confirmation dialog shows the exact apply order (oldest-first, matching the branch chronology) before anything is done.
- Commits are then cherry-picked one by one. If a pick fails, you choose how to proceed: **Undo entire cherry-pick** (reset back to the starting point), **Skip this and continue with the next**, or **Stop cherry-pick here** to finish manually. Both the failure dialog and the final summary include a **Copy to clipboard** button for easy sharing of results.
- A final summary reports which commits were cherry-picked, skipped, or left unapplied.
- The main window's commit list refreshes automatically after the picks finish, and the browse window **restores your selection** — the picked commit stays selected (single pick) or the checked commits stay ticked (multi pick), so you can immediately continue working from the same place.
- **Cancel selection** exits selection mode without making any changes.

---

## 24. Browse File Log
View the complete history of a single file.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/browse-file-log.webp`

![Browse File Log](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/browse-file-log.webp)

**Description:** Use **Repo → Browse File Log**, or right-click a file in the file-wise diff viewer and choose **Browse file log**. A read-only window opens showing the history of that file (following renames via `git log --follow`), with the diff pane scoped to that file. Like Browse Branch, it uses a dimmed grey "viewer" overlay to distinguish it from the main window. Double-click or right-click any commit to **View Commit** in a tabbed diff viewer. The toolbar includes a **Blame File** button to open the blame viewer for the browsed file. Copy SHA / message to the clipboard via the context menu.

---

## 25. Browse Log of a Commit
Open a read-only history window for any commit.

**Description:** Use **Repo → Browse Log of a Commit**, enter a commit SHA (or ref like `HEAD` or a branch name), and choose how many of the most recent commits to show. The commit is validated before opening, and its history opens in a read-only window (same style as [Browse Branch](#23-browse-branch) / [Browse File Log](#24-browse-file-log)). Right-click any commit to **View Commit** in a tabbed diff viewer, or copy SHA / message to the clipboard.

---

## 26. Browse Reflog
Open a read-only window of the repository's HEAD reflog.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/browse-reflog.webp`

![Browse Reflog](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/browse-reflog.webp)

**Description:** Use **Repo → Browse Reflog** to open a read-only window listing the most recent reflog entries (newest first, up to 50 by default). Each row shows the commit SHA, the reflog selector (`HEAD@{0}`, `HEAD@{1}`, …) and the reflog subject. Added/deleted stats are not shown (reflog entries don't carry that data). The diff pane is hidden in this window. Actions:

- **Copy SHA to clipboard** → Copy the selected entry's commit SHA
- **Show log** → Open a read-only history window for that entry's commit (asks how many commits to show, default 50)
- **Double-click** an entry → same as **Show log**

Right-click an entry for **Show log** / **Copy SHA to clipboard**.

---

## 27. Browse Stashes
Open a read-only window of the repository's stash list.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/browse-stash.webp`

![Browse Stashes](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/browse-stash.webp)

**Description:** Use **Repo → Browse Stashes** to open a read-only window listing the repository's stashes (newest first). Each row shows the stash SHA, the selector (`stash@{0}`, `stash@{1}`, …) and the stash subject. Unlike the reflog browser, the **diff pane is always visible** here, with both **Plain Diff** and **File-wise Diff** tabs (stashes are diffed against their base commit). The list refreshes automatically after any stash operation.

Toolbar buttons (also available via right-click):

- **Copy** → Copy the selected stash's SHA to the clipboard
- **Apply + Keep** → Apply the stash and keep it in the list (asks for confirmation first)
- **Apply + Drop** → Apply the stash, and drop it after a successful apply (asks for confirmation first)
- **Drop** → Drop the stash after a Yes/No confirmation

If an apply fails, the stash is **never dropped** and you are told so explicitly. Stash subjects are not commit messages, so the message-copy actions are intentionally omitted.

---

## 28. PR Diff / PR Preview
Preview the combined diff of your current branch against its merge-base.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/pr-diff.webp`

![PR Diff / PR Preview](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/pr-diff.webp)

**Description:** Use **Repo → View PR Diff** to open a read-only **PR Preview** showing the combined branch diff versus its merge-base — the same view a reviewer would see in a pull request.

When the tool is launched **without** a commit argument, it auto-detects your branch base (see [1. Launch](#1-launch)) and shows commits up to that point. This view is the same idea applied to the whole branch: it diffs your branch against its merge-base, so you can review everything you've changed relative to `main`/`master` in one place. Non-modal, so it stays open while you keep working.

---

## 29. Consolidated Diff
Diff any range of history in one combined view.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/consolidated-diff.webp`

![Consolidated Diff](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/consolidated-diff.webp)

**Description:** Use the **Consolidated Diff** context submenu on any commit:

- **Set start commit** → Mark the selected commit as the range start
- **Diff to here** → Show the combined diff from the start commit to the selected commit
- **From Here Till HEAD** → Show the combined diff from the selected commit up to HEAD
- **Git Difftool from \<start\> to Here** → Run `git difftool` between the start commit and the selected commit (disabled if no start SHA is set)
- **Git Difftool from Here to HEAD** → Run `git difftool` between the selected commit and HEAD

The result opens in a read-only combined view. You can also set the start commit by right-clicking **"Mark the selected from commit for consolidated diff"**.

The File-wise and Tree-wise tabs compare the two endpoints directly, so added files are marked `filename (Added new file)`, deleted files `filename (Deleted)`, and renames appear as one `old => new` row (selecting it shows the rename diff, not a full-file add).

---

## 30. Find Merge-base
Compute the merge-base between your current branch and any other branch.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/find-merge-base.webp`

![Find Merge-base](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/find-merge-base.webp)

**Description:** Use **Repo → Find Merge-base…**, pick another branch, and the tool shows the merge-base commit. Copy the SHA to the clipboard with one click.

---

## 31. Cherry-pick
Apply commits from another branch (or by SHA) onto your current branch.

**Description:** Cherry-pick in two ways:

- **Repo → Cherry-pick 1 Commit** → You will be asked to enter a commit SHA to apply
- **Browse Branch → Cherry-pick selected commit(s)** → Select one or more commits in a browse window and inject them (multi-commit picks apply **oldest-first** so history stays linear)

Before applying, a **pre-flight confirmation** shows the exact order the selected commits will be applied in (numbered, with subjects and target branch). If a commit fails, you are told why (conflict, already applied/no change, or other) with the conflicting files listed, and you can choose to **Undo the entire cherry-pick**, **Skip and continue**, or **Stop and handle manually**. Both the failure dialog and the final summary include a **Copy to clipboard** button for easy sharing of results. A final summary shows how many commits were cherry-picked / skipped / not applied, with every SHA listed.

---

## 32. Apply Patch
Apply a unified-diff or format-patch file to your repository.

**Description:** Use **Repo → Apply Patch…** to apply a patch file, mirroring the browse-file-log workflow:

- **Browse** for a `.patch`/`.diff` file (or type its path)
- Toggle **Create a commit from the patch** to commit the changes using the patch's own commit message, or leave it unchecked to apply the changes **unstaged** in the working tree
- The patch is dry-run checked (`git apply --check`) before applying, so a failing patch never leaves the repository partially modified — you are shown the git error instead
- On success you are prompted to **Rescan Repo** to pick up the new changes
- The original patch file is **not modified or deleted**

---

## 33. Create Patch
Save any commit as a patch file from the context menu.

**Description:** Right-click a commit and choose **Create Patch** (right below **Show / View commit**) to export it as a format-patch file:

- A save dialog opens, defaulting to `<sha>-<subject>.patch`
- The patch is generated with `git format-patch` and carries the commit's own message, so it round-trips: re-apply it later via **Repo → Apply Patch…** (including as a commit)
- Works for every commit in the list, including root commits
- Greyed out in multi-select mode like the other single-commit actions

---

## 34. Viewer Mode
Run the tool as a read-only browser.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/viewer-mode.webp`

![Viewer Mode](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/viewer-mode.webp)

**Description:** Launch with `--viewer-mode` to disable all history-modifying operations (rebase, squash, rephrase, split, cherry-pick, reset, etc.). The tool highlights the **Exit Viewer Mode** button and shows a notice when entering Viewer Mode; press it to re-enable editing operations without restarting. Viewer windows (Browse Branch, Browse File Log, Browse Log of a Commit, Browse Reflog, Browse Stashes, PR Preview) open in Viewer Mode automatically. In Viewer Mode, Preferences locks history-modifying visibility options and hides the Repository overrides page, and the [Branches Window](#61-branches-window) keeps **Browse branch** available while disabling rename, delete, and switch.

---

## 35. Themes (Light / Dark)
Toggle between light and dark themes for comfortable viewing.

> **Note:** Most screenshots in this documentation use the **light theme (default)**.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/dark-theme.webp`

![Dark Theme](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/dark-theme.webp)

**Description:** Switch between light and dark themes to suit your preference. The light theme (default) provides a clean, high-contrast interface for daytime use, while the dark theme features a VS Code-inspired charcoal palette that is easy on the eyes during extended sessions. Click the theme toggle (sun/moon icon) to switch, or choose the theme under **Configure → Preferences… → Appearance → Theme** (see [Preferences Window](#60-preferences-window)). Theme preference is automatically saved across sessions.

---

## 36. Zoom Controls
Adjust the font size for better readability.

**Description:** Use the zoom controls (+/- buttons) in the toolbar to increase or decrease the font size (see [Main Interface](#2-main-interface) screenshot). Font size preference is automatically saved across sessions.

---

## 37. Mark / Unmark Commit
Mark commits for easy identification.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/mark-commits.webp`

![Mark / Unmark Commit](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/mark-commits.webp)

**Description:** Right-click any commit and select "Mark / Unmark commit" to toggle a mark. Marked commits display with a distinct background color for easy identification. This helps you keep track of important commits like releases, milestones, or commits that need further attention. Right-click again to unmark.

**Note:** In the screenshot, the 2nd and 4th commits are already marked.

---

## 38. Show Local Branches
Display local and remote branch names alongside commits.

**Description:** Toggle the "show local branches" option (via **Configure → Show/Hide → Show Local Branches** in the main window, see [2. Main Interface](#2-main-interface)) to display branch names next to commits. Local branches are shown in green, and remote-tracking branches from any configured remote (e.g., `origin/main`, `upstream/main`, `origin/master`) are shown in orange. This helps you identify which branch a commit belongs to or originated from, making it easier to understand the commit's context and lineage. This option is **enabled by default**.

**Note:** In the screenshot, local branches feat1, master, and memleak_fix are visible.

---

## 39. Copy to Clipboard
Quickly copy commit details for sharing, debugging, or reference.

**Description:** Right-click any commit and select one of the following options (visible in [Main Menus](#3-context-menu)):

- **Copy SHA** → Copy the commit SHA
- **Copy Message** → Copy the commit message
- **Copy Both** → Copy both SHA and commit message

A brief **"Copied!"** notification appears to confirm the action.

---

## 40. Update the Tool

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/update-available-dialog.webp`

![Update the Tool](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/update-available-dialog.webp)

**Description:** When a newer version is available on GitHub, the app tells you about it (via **Configure → Check for updates**). The dialog offers:

- **Update Now** → Update the tool right away. A progress bar runs while the tool updates itself (via `git pull` for a cloned installation, or `pip` upgrade for a pip installation), then reports success or failure and asks you to restart the tool.
- **Copy to clipboard** → Copy the manual update command to run later.
- **Cancel** → Dismiss the dialog.

For a cloned installation, the update refuses to run if the local clone has uncommitted changes — commit or stash them and try again.

The version shown in the status bar, Help dialog, and update checks is the **running version** loaded when the session started. If the source checkout or pip package is updated outside the app while it is running, **Check for updates** compares against that running version: when the on-disk copy already matches GitHub it reports **Update downloaded — restart to load `<sha>`** instead of **No Updates**.

For Git checkouts, the check also uses commit ancestry: if local unpushed commits put your checkout ahead of GitHub, the older remote commit is already contained in local history, so both manual and startup checks treat it as **No Updates / Up to date** rather than a false update. The self-update path likewise will not `git reset --hard` over a checkout that already contains the remote commit. Pip installs continue to compare version SHAs since they have no local Git history.

#### Startup update check

The status bar always shows the running tool's version (`Version: <short-sha>`). By default the tool automatically checks for updates in the background when it starts:

- **Checking for updates…** appears while the check runs.
- **Up to date** appears if the running version is current, then auto-hides after 5 seconds so only the version remains.
- **Update available: \<remote-sha\>** appears in orange if a newer version exists and stays visible.
- **Update check failed** appears if GitHub cannot be reached and stays visible (hover for details).
- **Restart required** appears after an in-app update succeeds or when the on-disk copy is already at the latest remote SHA but newer than the running version. In the latter case the manual check dialog says **Update downloaded — restart to load `<sha>`**.

Uncheck **Configure → Check for updates at startup** — or the same option under **Configure → Preferences… → Updates** — to disable the automatic check. Manual checks via **Configure → Check for updates** or **Preferences → Updates → Check now** update the same indicator.

When running from a cloned repository, press **Ctrl+F9** after updating to restart with the latest code.

---

## 41. Tag Commit

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/tag-commit.webp`

![Tag Commit](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/tag-commit.webp)

**Description:** Right-click a commit and select **Tag** to open the tagging dialog. Enter a tag name, optionally tick **Annotate** to create an annotated tag with a message, and click **Create Tag**. The new tag appears in the commit list when **Show Tags** is enabled (see [Configure Menu](#5-configure-menu)). Both lightweight and annotated tags are supported.

Use **Browse Tags** (Repo menu) to see all tags in the repository (see [Browse Tags](#43-browse-tags)).

---

## 42. Blame a file

Open a per-line blame viewer for any file in a commit, with search, filtering, and commit inspection.

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/blame-a-file.webp`

![Blame a file](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/blame-a-file.webp)

**Description:** Right-click a file in the **File-wise Diff** tab (or any file list context menu) and select **Blame file** to open a read-only blame viewer styled with a dimmed grey overlay (matching the other browse windows). The viewer shows a table with columns:

- **Commit** — Short SHA (coloured dot, bold) — right-click for context menu
- **Author** — Commit author (hideable via **Show Author** checkbox)
- **Date** — Commit timestamp (hideable via **Show Date** checkbox)
- **Subject** — Commit summary (hideable via **Show Subject** checkbox)
- **Line** — Line number in the file
- **Code** — Line content (monospace, same zoom level as the main window)

Right-click any row to open the context menu:

- **View commit** → Opens the same tabbed diff viewer (Plain + File-wise) as the main window
- **Copy SHA to clipboard** → Copies the commit SHA
- **Blame before this** → Opens a new blame window showing the file as it was in the parent commit (useful for seeing what changed in the blamed line's commit). Shows a friendly message if the file didn't exist before that commit.

The bottom bar also includes **Always On Top**, **Show Author / Date / Subject** column toggles, **Refresh** (re-runs `git blame`), and **Exit**. The search bar supports filtering by **Author**, **Subject**, and **Code** via the **Search Options** dropdown.

---

## 43. Browse Tags

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/browse-tags.webp`

![Browse Tags](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/browse-tags.webp)

**Description:** Open **Browse Tags** from the **Repo** menu to view all tags in the repository. The window shows a table with columns:

- **Tag** — Tag name
- **Commit** — Short SHA of the tagged commit (with coloured dot)
- **Subject** — Commit message summary
- **Date** — Commit timestamp

Right-click a tag to open its commit log or copy details. Double-click a tag to view the commit. The window supports search and filtering like other browse windows.

---

## 44. External Tools Dialog

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/external-tools-dialog.webp`

![External Tools Dialog](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/external-tools-dialog.webp)

**Description:** Open **External tools integration** from the **Configure** menu — or **Configure → Preferences… → External Tools** — to configure external diff tool integration. The standalone dialog and the Preferences page share the same **Diff tool** panel, with three modes:

- **Not configured** — External difftool integration is disabled.
- **Use Git configured difftool** — Uses the difftool configured in your Git settings (`diff.tool`). Shows the detected tool name and status.
- **Use custom command** — Specify a custom diff tool command and arguments (e.g. `kdiff3 {file1} {file2}`).

Click **Refresh** to re-detect the Git difftool, **Save** to persist the choice, or **Cancel** to dismiss. Inside Preferences, changes follow **Apply** / **OK** / **Cancel** instead (see [Preferences Window](#60-preferences-window)). The preference is stored in QSettings and remembered across sessions.

---

## 45. Handle Staged Changes

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/handle-staged-changes.webp`

![Handle Staged Changes](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/handle-staged-changes.webp) The dialog stays open after each action and refreshes the staged files list automatically. When no staged files remain, the dialog closes automatically.

Actions available:
- **Commit / Unstage Staged Changes Selectively** — opens a file picker with checkboxes, tree view, and diff preview
- **Unstage All** — unstages everything (`git reset HEAD`)
- **View Staged Diff** — 3-tab diff viewer (Plain, File-wise, Tree-wise)
- **Discard Staged Changes** — discards all staged changes (with confirmation)
- **Amend HEAD Commit** — amends staged changes into HEAD (message pre-filled from HEAD)
- **Stash Changes** — stashes all changes (staged and unstaged)
- **Close** — closes the dialog

Buttons are disabled when no staged files remain. All history-modifying operations (commit, unstage, discard, amend, stash) save undo state, so you can reverse them with **Undo** (`Ctrl+Z`).

---

## 46. Commit Staged Changes Selectively

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/commit_or_unstage-staged-selectively.webp`

![Commit Staged Changes Selectively](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/commit_or_unstage-staged-selectively.webp)

Features:
- **File List tab** — checkboxes with per-file `+N / -M` stats
- **Tree View tab** — folder/file hierarchy with checkboxes (folders auto-tick when all children checked)
- **File list filter** — hover either list and click the magnifier to narrow it by name (matches highlighted)
- **Diff preview pane** — shows combined diff of checked files (Ctrl+F search)
- **Amend HEAD with Selected** — amend only checked files into HEAD
- **Commit Selected Files** — commit only checked files
- **Unstage Selected** — unstage only checked files
- **Cancel** — close without changes

The commit/amend message dialogs include the optional **Sign off** checkbox described in [Uncommitted Changes Handling](#19-uncommitted-changes-handling).

---

## 47. Add Untracked Files Dialog

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/add-untracked-files.webp`

![Add Untracked Files Dialog](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/add-untracked-files.webp)
- **File List tab** — checkboxes with per-file stats
- **Tree View tab** — folder/file hierarchy with checkboxes
- **File list filter** — hover either list and click the magnifier to narrow it by name
- **git commit selected files** — stage only the checked files and commit them with a new message (`git commit --only`)
- **git commit --amend selected files** — stage only the checked files and amend them into the HEAD commit, message pre-filled from HEAD (`git commit --amend --only`)
- **Add/Stage Selected Files** — stage only the checked files (`git add`)
- **Cancel** — close without changes

Select files and click **Add/Stage Selected Files** to run `git add` on them, **git commit selected files** to stage and commit just the checked files with a new message, or **git commit --amend selected files** to stage and amend them into the HEAD commit (message editable). The commit/amend message dialogs include the optional **Sign off** checkbox described in [Uncommitted Changes Handling](#19-uncommitted-changes-handling). The two commit buttons are disabled until at least one file is checked, and changes already staged in other files are never swept into the commit or the amend. Committing or amending saves undo state, so **Undo** (`Ctrl+Z`) reverses them. If unstaged changes exist in tracked files, the tool warns and blocks this operation.

---

## 48. Staged / Unstaged Changes Warning at Startup / Rescan

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/staged-unstaged-changes-warning.webp`

![Staged / Unstaged Changes Warning](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/staged-unstaged-changes-warning.webp)

The **Repo** button is also highlighted with an orange blink to draw attention. This warning appears both at startup and when **Rescan Repository** finds staged or unstaged changes.

The warning's **Show unstaged changes** button and the toolbar's **Git Diff** button open the same read-only unstaged-changes viewer (see [Main Interface](#2-main-interface)).

---

## 49. Destructive Operations Blocked When Staged Changes Exist

**Description:** When staged changes are present in the repository, history-modifying (destructive) operations are blocked with a warning dialog. The **Repo** button is highlighted to guide you to **Repo → Handle Staged Changes**.

Blocked operations include:
- Rebase onto / Commit reorder
- Squash / Fixup / Autosquash
- Split Commit (file-wise and bulk)
- Refine Changes in File
- Rephrase Commit
- Revert Commit
- Reset Hard / Remove Commit
- Move Commit Up / Down
- Drag-and-drop reorder

**Cherry-pick** is not blocked — it can proceed with staged changes present.

This prevents accidental data loss when the staging area contains changes that could be overwritten by history-modifying operations.

---

## 50. Auto-background on Launch

**Description:** When run from a terminal, the tool automatically detaches and runs in the background. The terminal returns immediately with a message like `Tool started in background (PID xxx)`. This works on both Linux (`os.fork`) and Windows (`subprocess.Popen` with `DETACHED_PROCESS`). The `--version` and `--update` flags skip auto-background to keep terminal output. `--quiet` and `--verbose` do not change auto-background behavior.

---

## 51. Full Height Diff View

**Description:** A **▼ Full Height ▼** toggle button sits below the commit list and diff pane, spanning the full window width. The button is **always visible** in the main window (regardless of diff pane visibility). Clicking it collapses the commit message header and hides all bottom control groups (failsafe, remote/upstream, multi-select, rebase) to maximize the diff viewing area. The button text changes to **▲ Show buttons ▲**. While full height is active, the main control row gains **git fetch/pull** and **git push [--force]** buttons (before **Git Diff**) — the same dialogs and safety checks as the Remote / Upstream group — so you can sync with the remote without leaving full height.

Clicking **▲ Show buttons ▲** restores the normal layout — the commit message expands and only the control groups that were enabled via the Configure menu reappear.

This is useful when reviewing large diffs where you need maximum vertical space.

---

## 52. Collapsible Commit Details Header

**Description:** The commit details header in the right-side pane (and in the Single Commit View dialog) has a clickable disclosure arrow (▼/▶). Clicking the arrow collapses the commit message, leaving only the compact metadata header visible. This gives more space to the diff pane without using the Full Height toggle. Click again to expand.

The splitter handle is locked when collapsed to prevent accidental resizing. Dragging is re-enabled when expanded.

---

## 53. Collapsible File List in Diff Tabs

**Description:** The **File-wise Diff** and **Tree-wise Diff** tab titles act as toggle buttons. Each tab title shows a ▼ or ▶ prefix indicating whether the file list is visible. Clicking the active tab toggles the file list visibility:

- **▼ File-wise Diff** — file list is visible
- **▶ File-wise Diff** — file list is collapsed, diff pane gets more space

Clicking a different tab switches normally without toggling. This works in the main window, Branch Diff dialog, and Single Commit View dialog. Both lists also have the hover-revealed filter button (see [Diff Viewer](#10-diff-viewer)).

**Exception — Unstaged Diff dialog:** the **Git Diff** button and the warning dialog's **Show unstaged changes** button open an unstaged-changes viewer whose file list and tree **never collapse**. Clicking the active tab title does nothing (no ▼/▶ toggle), the splitters refuse to collapse either side, the list/tree keep a 60px minimum, and each of the three diff views keeps a 200px minimum.

---

## 54. Collapsible File List in Branch/Commit Dialogs

**Description:** The Branch Diff dialog and Single Commit View dialog also support the collapsible file list toggle on their File-wise Diff and Tree-wise Diff tabs, identically to the main window behavior described in [Collapsible File List in Diff Tabs](#53-collapsible-file-list-in-diff-tabs).

---

## 55. Font Selection Dialog

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/font-selection-dialog.webp`

![Font Selection Dialog](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/font-selection-dialog.webp)

**Description:** Open via **Configure → Fonts** in the status bar. A minimal dialog lets you pick a monospace font family and size:

- **Font** → dropdown listing only monospaced fonts from the system (via `QFontComboBox.MonospacedFonts`)
- **Size** → spinner with range 6–32 (default: 10)
- **Preview** → live preview with git/code-oriented sample text
- **OK** → applies the selected font and size, saved across sessions
- **Cancel** → discards changes

The same font family and size controls are available under **Configure → Preferences… → Appearance → Font** (see [Preferences Window](#60-preferences-window)). The selected font is used across the main window and all browse/viewer windows. Font preferences persist across sessions.

---

## 56. Fault Handling

**Screenshot:** `https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/fault-handling.webp`

![Fault Handling](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/fault-handling.webp)

**Description:** The tool has two layers of fault handling: **[56.1 Exception Handling](#561-exception-handling)** deals with unexpected Python exceptions *inside* the running application and shows a dialog with the full traceback, while **[56.2 Crash Handling](#562-crash-handling)** covers failures that kill the process outright — those print a native traceback to the terminal, and the next launch detects that the previous run did not exit normally.

### 56.1 Exception Handling

**Description:** If an unexpected (unhandled) Python exception ever reaches the top level — a bug the app did not anticipate — the tool shows this dialog instead of dying with only a terminal traceback. The complete crash report is displayed in the large read-only text area, using your configured monospace font (see [55. Font Selection Dialog](#55-font-selection-dialog)) and the current theme.

Buttons:

- **Copy to Clipboard** → copies the complete crash report (tool version, Python version, OS/platform, exception, and full traceback) so it can be pasted into a bug report
- **Open GitHub Issue** → opens the repository's *New issue* page in your default browser, with the issue title and body pre-filled from the crash report
- **Noted. Continue** → dismisses the dialog and lets the application keep running
- **Exit App** → cleanly terminates the application

Notes:

- Expected/recoverable errors (git failures, invalid arguments, missing files the app checks for, etc.) are already handled inside the app and do **not** show this dialog — it appears only for genuinely unexpected exceptions.
- The crash report is also printed to the terminal (stderr), so the traceback is never lost even if the dialog itself cannot be shown.

### 56.2 Crash Handling

**Description:** Some failures never reach Python's exception machinery — a segmentation fault, `kill -9`, a power loss, or a system shutdown kills the process before any dialog can appear. Two mechanisms cover that case:

- **Native traceback via `faulthandler`:** OS-level faults such as segmentation faults are not Python exceptions. The application enables `faulthandler` at startup, so a native crash prints a native traceback to the terminal — and stays completely silent when nothing goes wrong.
- **Previous Run detection:** at startup the tool writes a small marker file (`git-interactive-rebase-gui-<PID>.json`) into the system temp directory and removes it on a clean exit. If the previous run left a marker behind, the next launch checks whether that process is still alive — and, to guard against PID reuse, whether it is still *this* tool — then shows a single **Previous Run** dialog listing the old instance's tool version, location, command line, start time, and PID, cleans up the stale markers, and continues startup normally. Markers belonging to running instances are never touched, so two concurrently open copies of the tool never report each other.

If the crashed run printed anything to the terminal (for example the `faulthandler` traceback above), include it when filing an issue via the dialog's **Open GitHub Issues** button — **Noted. Continue** just dismisses the dialog.

---

## 57. Submodule Manager

Track and act on submodule pointer changes without leaving the app.

**Description:** Open **Repo → Submodules…** in the toolbar's Repo menu (see [Repo Menu](#4-repo-menu)). The dialog lists every git submodule **and embedded gitlink** in the repository — a nested git repository added with plain `git add`, which has a gitlink entry in the index but **no `.gitmodules` mapping**. Embedded repos are flagged in the **Type** column and handled with a per-path fallback, since `git submodule update` cannot act on them.

| Column | Meaning |
|--------|---------|
| ✓ | Tick box — only rows with changes are tickable |
| Path | Path of the submodule / embedded repository |
| Type | `submodule` (mapped in `.gitmodules`) or `embedded` |
| Status | Current state of the repo (see below) |
| Current SHA | HEAD of the nested repository |
| Recorded SHA | Gitlink recorded in the index / `HEAD` of the parent repo |

All columns are user-resizable, with dividers in the header.

**Status values:**

- **no change** — recorded and current SHA match, nested working tree clean
- **pointer changed** — the nested repository has commits the parent doesn't record yet (or vice versa)
- **modified content** — pointer matches but there are uncommitted changes inside the nested repository
- **not initialized** — the path exists in the index but the nested repository hasn't been cloned/checked out
- **conflict** — the gitlink is in a conflicted (`U`) state

**Rows and actions:**

- Rows with changes are **ticked by default and enabled**; unchanged rows are unticked and disabled (whole row). **Check All / Uncheck All** toggle only the modifiable rows, so with several submodules you act on exactly the subset you want.
- **Stage Pointer** — `git add -- <path>` for the ticked rows
- **Discard Pointer Change** — reverts the pointer to the recorded gitlink (`git submodule update`, with a `git -C <path> checkout <recorded-sha>` fallback for embedded repos), after a confirmation. Safely refuses if that would lose work inside the nested repository.
- **Commit Pointer…** — opens a message dialog and commits only the ticked pointer changes (`git commit --only -m <msg> -- <paths>`), so nothing else in the index is swept in. An undo snapshot is saved before the commit, and history refreshes afterwards.
- In **Viewer Mode** the dialog is read-only and the action buttons are disabled.

> **Note:** The unstaged-changes flows (Bulk Commit, Amend) now commit exactly the file list they display — a submodule pointer change is never silently included. Use this dialog to review and commit pointer changes deliberately. Stash, discard, and the selective-commit flows were already pathspec-based and unaffected.

**Note on logs:** in a repository containing embedded gitlinks, `git submodule status` fails with `no submodule mapping found in .gitmodules for path '<path>'`. This is expected and harmless — enumeration uses `git ls-files -s` instead, so embedded repos still appear in the dialog.

![Submodule Manager](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/submodule-manager.webp)

---

## 58. Rename/Move a File/Folder

Rename or move any file or folder in the working tree without leaving the tool.

**Description:** Open **Repo → Rename/Move a File/Folder…** (see [Repo Menu](#4-repo-menu)). The dialog has two path rows:

- **From** — the path to rename/move, with **File…** and **Folder…** browsers
- **To** — the full new path; the **Folder…** browser fills `<picked folder>/<current name>`, so an in-place rename is just editing the name

Both fields take repo-relative paths (backslashes and a leading `./` are normalized) and render in the app's monospace font.

**Actions** — same button style as [Commit Selectively](#commit-selectively): colored border, bold label, and a small colored note underneath.

| Button | Note | What happens |
|--------|------|--------------|
| **commit --amend the rename/move** (purple) | (amend HEAD message) | The message dialog opens first, pre-filled from HEAD — cancel aborts before anything moves. Then the path is moved and amended into HEAD with exactly these two paths (`git commit --amend --only`). |
| **Commit the Rename/Move** (blue, default) | (new commit, only these paths) | The message dialog opens first (default `rename/move <from> -> <to>`); cancel aborts cleanly. Then the path is moved and committed as a new commit containing exactly these two paths (`git commit --only`). |
| **Stage the Rename/Move** (green) | (stage for Handle Staged Changes) | Moves the path and stages both sides (`git add -A`); a confirmation points you to **Repo → Handle Staged Changes**. |
| **Cancel** | Cancel | Closes the dialog; nothing moves. |

**Guards:** the source must exist; both paths must be inside the repository; the destination must be free (a case-only rename such as `Foo.txt` → `foo.txt` is allowed); neither path may be the repository root or live under `.git/`; a folder can never be moved into itself. Missing destination folders are created automatically, and a cross-filesystem move falls back to `shutil.move`.

**Notes:**

- Commit and Amend require an unchanged HEAD (you are prompted to refresh if it drifted) and save an undo state before mutating history; Viewer Mode disables the action entirely.
- Only the two paths are committed or amended — unrelated pre-staged changes stay staged and untouched.
- The commit / amend message dialogs open **before** the move happens, so cancelling at that point leaves the repository unchanged.
- The staged form shows up as `R  old -> new` in `git status`; git's rename detection pairs the deletion and the addition.

![Rename/Move a File/Folder](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/rename-move.webp)

---

## 59. Remove a File from Repo

Delete a tracked file or folder from the working tree without leaving the tool.

**Description:** Open **Repo → Remove a File from Repo…** (see [Repo Menu](#4-repo-menu)). The dialog has one path row:

- **Path** — the repo-relative path to remove, with **File…** and **Folder…** browsers (a folder is removed recursively with `git rm -r`)

The info line spells out the semantics: the path is deleted from the working tree and staged as a deletion; it stays in git history and can be restored from any commit.

**Actions** — same button style as [Commit Selectively](#commit-selectively): colored border, bold label, and a small colored note underneath.

| Button | Note | What happens |
|--------|------|--------------|
| **commit --amend the removal** (purple) | (amend HEAD message) | The confirmation appears first, then the message dialog opens pre-filled from HEAD — cancel aborts before anything is deleted. Then the path is removed (`git rm`) and the deletion is amended into HEAD with exactly this path (`git commit --amend --only`). |
| **Commit the Removal** (blue, default) | (new commit, only this path) | The confirmation appears first, then the message dialog (default `remove <path>`); cancel aborts cleanly. Then the path is removed and the deletion is committed as a new commit containing exactly this path (`git commit --only`). |
| **Stage the Removal** (green) | (stage for Handle Staged Changes) | After the confirmation, `git rm` deletes the path and stages the deletion itself — no extra `git add` — and a message points you to **Repo → Handle Staged Changes**. |
| **Cancel** | Cancel | Closes the dialog; nothing is deleted. |

**Guards:** the path must exist, be inside the repository, and be neither the repository root nor under `.git/`. Only **tracked** paths can be removed — an untracked path is rejected with a *not tracked* error, because deleting it would leave nothing to restore from.

**Notes:**

- A **Yes/No confirmation always appears before anything is deleted** — *No* leaves the repository untouched. The Commit / Amend message dialogs open after the confirmation and before the deletion, so cancelling at that point also aborts cleanly.
- If the path has uncommitted changes, the confirmation warns that removing it discards them and the removal proceeds with `git rm -f`.
- `git rm` stages the deletion itself, so **Stage** needs no separate `git add`.
- Commit and Amend require an unchanged HEAD (you are prompted to refresh if it drifted) and save an undo state before mutating history; Viewer Mode disables the action entirely.
- The staged deletion shows up as `D  path` in `git status`.

<!-- PLACEHOLDER SCREENSHOT: capture the Remove a File from Repo dialog (Repo → Remove a File from Repo…) with a path filled in and add it to the git-interactive-rebase-gui-tool-screenshots repo as screenshots/remove-file.webp -->
![Remove a File from Repo](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/remove-file.webp)

---

## 60. Preferences Window

A side-bar based dialog that collects all persistent settings in one place.

**Description:** Open **Configure → Preferences…** (or the keyboard shortcut's menu entry). The window has a **sidebar** on the left listing six categories; selecting one shows the corresponding page on the right. All edits are **staged** — **Cancel** discards every change, **Apply** saves without closing, and **OK** saves and closes.

> **Screenshot placeholder:** capture the Preferences window with the Appearance page selected and add it to the git-interactive-rebase-gui-tool-screenshots repo as `screenshots/preferences-window.webp`.

<!-- PLACEHOLDER SCREENSHOT:
![Preferences Window](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/preferences-window.webp)
-->

### Categories

| Category | What it controls |
|----------|------------------|
| **Appearance** | **Theme** — Light / Dark radio buttons. **Font** — monospace font family (`QFontComboBox`) and size (6–32). **Visibility** — check boxes for each of the markers and columns that the Configure → Show/Hide submenu also toggles (Remote Controls, Rebase, Multi-Select, Local Branches, Tags, Stats, Date, Author, Diffs), plus a **Reset Column Widths** button that resets author/stats/date column widths on the next Apply or OK. In read-only browse windows, history-modifying visibility options are locked off. |
| **Commit** | **Sign-off default** — whether commit-message dialogs start with the **Sign off** checkbox checked. Affected dialogs are: commit, amend, rephrase, and squash (above/below and multi-select). Repositories can override this from the Repository page. |
| **External Tools** | The same **Diff tool** panel as the standalone **Configure → External tools integration** dialog (see [External Tools Dialog](#44-external-tools-dialog)). |
| **Updates** | **Check for updates at startup** — tickable option. **Check now** button with a running status label, the same mechanism as **Configure → Check for updates** (see [Update the Tool](#40-update-the-tool)). |
| **Repository** | **Commit sign-off override** for the currently open repository only: **Use global default** (inherits the Commit page's setting), **Always sign off**, or **Never sign off**. Hidden in read-only browse windows. |
| **Advanced** | **Reset Preferences** button that erases *all* preferences — Appearance, Commit defaults, External Tools, Updates, Repository overrides — restores factory defaults, and restarts the application. |

### Resolution order for repository-specific settings

When the tool decides a value (e.g. whether to check the Sign off box), the first match wins:

1. **Repository override** — stored in `QSettings` under a per-repo key (only Commit sign-off for now).
2. **Global default** — the setting on the Commit page.
3. **Built-in default** — the application's own hard-coded default.

---

## 61. Branches Window

Manage local branches and browse/check out remote-tracking branches: create, switch, browse, rename, delete, and track remotes.

### Create Branch Here… (context menu)

**Description:** Right-click any commit in the main history and choose **Create Branch Here…** at the bottom of the menu (after a separator following the clipboard actions). The dialog shows the target commit SHA and subject, then asks for a new branch name.

**Validation:** The name is checked with `git check-ref-format --branch`. If a local branch with that name already exists, or the name is invalid, an inline error is shown and the dialog stays open until corrected or cancelled.

**Behavior:** `git branch <name> <sha>` — the new branch points at the commit but is **not** checked out. HEAD stays on the current branch. The commit list refreshes after creation so the new branch label appears. Blocked in read-only mode and while a rebase is in progress.

> **Screenshot placeholder:** capture the create-branch dialog with a name filled in and add it to the git-interactive-rebase-gui-tool-screenshots repo as `screenshots/create-branch-dialog.webp`.

<!-- PLACEHOLDER SCREENSHOT:
![Create Branch Dialog](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/create-branch-dialog.webp)
-->

### Branches Window (Repo → Branches…)

**Description:** Open **Repo → Branches…** to see a non-modal window listing every local branch plus every remote-tracking branch from all configured remotes (for example `origin/*` and `upstream/*`). It stays open while you click **Browse branch**, so you can open read-only history windows for multiple branches without reopening it; it closes automatically when switching branches or when you press Close. Reopening **Repo → Branches…** while it is open raises and refreshes the existing window instead of creating a duplicate.

**Columns:**

| Column | Meaning |
|--------|---------|
| Current | `●` for the currently checked-out branch, empty otherwise (remote rows are never current) |
| Branch | Display name, e.g. local `main` or remote `upstream/main` |
| Tip SHA | Short SHA of the branch's tip commit |
| Subject | One-line commit subject of the tip commit |

**Ordering:** Local branches come first — the current branch first, then alphabetically (case-insensitive). Remote-tracking branches from every configured remote follow, alphabetically. Symbolic `*/HEAD` refs are excluded.

**Styling:** Local branch names use the normal table text color. Remote branch names are subtly tinted with the same remote-branch color used in the history view (orange), while selected rows keep the standard selection text color for readability.

**Buttons and remote rows:**

| Button | Behavior |
|--------|----------|
| **Refresh** | Reloads the local and remote branch list from the repository. |
| **Switch to** | Uses the standard checkout flow (`handle_checkout_branch`) — checks for clean working tree, confirms, runs `git checkout`, re-bases undo/redo and reset targets for the new branch, closes the Branches window on success. Selecting a **remote** row creates a local tracking branch (`git checkout -t <remote>/<branch>`) and refuses if the local branch already exists. **Disabled** for the current branch, in read-only mode, and during a rebase. |
| **Browse branch** | Opens a read-only history window for the selected branch (default limit 50 commits) while keeping the Branches window open, so you can browse several branches from it. Works for both local and remote branches. **Always enabled** even in read-only mode and during a rebase. |
| **Rename…** | Prompts with an inline dialog, validates the new name (no duplicate, valid ref-format). Only one rename per open window and it refreshes the list after success. **Disabled** for remote rows, in read-only mode, and during a rebase. |
| **Delete Branch** | First asks for confirmation. Safe delete (`git branch -d`) — if the branch is not fully merged, a second dialog asks **Force delete?** before using `git branch -D`. The current branch cannot be selected or deleted; remote rows are also excluded. **Disabled** for remote rows, in read-only mode, and during a rebase. |
| **Close** | Dismisses the window. |

**Remote branch entries:** Remote rows are read-only for rename/delete, but **Switch to** creates a local tracking branch and **Browse branch** opens their history. This makes both remotes' branches visible in one place — for a fork, you can see and act on `origin/*` and `upstream/*` branch tips side by side.

**Changed signal:** Renames and deletions emit a `changed` signal that causes the main window to refresh the commit list and update its title — the undo/redo stack is **not** affected because HEAD does not change.

> **Screenshot placeholder:** capture the Branches window with a few local and remote branches and add it to the git-interactive-rebase-gui-tool-screenshots repo as `screenshots/branches-window.webp`.

<!-- PLACEHOLDER SCREENSHOT:
![Branches Window](https://raw.githubusercontent.com/shyjun/git-interactive-rebase-gui-tool-screenshots/main/screenshots/branches-window.webp)
-->

---

## 62. Keyboard Shortcuts
Keyboard shortcuts for faster navigation and workflow.

| Shortcut | Action |
|----------|--------|
| `/` | Focus the commit search bar |
| `Esc` | Clear search, close dialogs (commit-message prompts confirm before discarding; progress dialogs stay open), exit search mode, or exit multi-select mode |
| `Ctrl+F` | Focus the diff search bar (available in every diff view) |
| `Ctrl+Q` | Exit the application |
| `Ctrl+Z` | Undo the last operation (disabled while editing text) |
| `Ctrl+Y` | Redo the last undone operation |
| `F5` | Refresh commit list |
| `Shift+F5` | Rescan repository (refreshes history first, then checks for unstaged changes) |
| `Ctrl+F9` | Restart with latest code (cloned repos only, when update detected) |

**Notes:**

- `Esc` behaves contextually and may close dialogs, clear filters, exit search, or exit multi-select mode depending on the active state. Closing a commit-message dialog (`Esc`, **Cancel**, or the window close button) asks **"Discard Commit Message?"** first (default **No**). **Progress dialogs** shown during operations (rebase, reset, fetch/pull/push, etc.) are not dismissible with Esc or the window close button — they close automatically when the operation completes. Fetch and push dialogs additionally offer an **Abort** button, which stops a running network operation immediately (reported as *aborted*, not failed).
- `Ctrl+F` focuses the diff search bar, which is available in every diff view (see [Diff Search Bar](#9-diff-search-bar)).
