# Git Interactive Rebase GUI Tool 🚀

🌐 **Live Demo / Project Page:** https://shyjun.github.io/git-interactive-rebase-gui-tool/

**A clean visual GUI for `git rebase -i`** — reorder, squash, split, rephrase, drop, and refine commit history, plus **browse any branch and cherry-pick commits** — all with an intuitive interface.

A Python-based Git Interactive Rebase GUI tool to visually manage commit history. Built with **PySide6**, this tool simplifies the complex process of rewriting Git history with a faster and more visual workflow.

**Keywords:** git rebase gui, interactive rebase tool, git history editor, git squash commits gui, git cherry-pick gui

## ✨ Key Features

### 🪺 History Rewriting

* **Visual Reordering**: Drag and drop commits to reorder your history, or use the **Move Commit** context-menu actions. In multi-select mode, drag a block of adjacent checked commits to a new position together.
* **Interactive Squash**: Squash a commit with its neighbor, or multi-select any range of commits to squash into one — with a dedicated dialog and real-time feedback.
* **Multi-select Actions**: **Select multiple commits**, then apply an action to all of them — **Squash selected commits** (any adjacent range), **Mark selected commits**, **Drop selected commits** (dropped one by one, newest first, with per-commit failure recovery), or **drag a contiguous checked block** to reorder it in one go.
* **Smart Rephrase**: Effortlessly update commit messages without leaving the app.
* **Instant Drop**: Remove unwanted commits with a single click (with preview).
* **Split Commits**: Split a commit's changes into multiple commits.
  * Split every file change into its own commit
  * Split all changes into separate commits
  * Move one or more files' changes out of a commit (multi-file selection with filewise/treewise tabs, checkboxes, bidirectional sync, and collapsible file lists)
  * Drop one or more files' changes from a commit (same multi-file UI as Move)
* **Hunk-Level Refinement**: Selectively manipulate individual hunks within a commit.
  * Keep only selected hunks
  * Drop selected hunks
  * Move selected hunks to a new commit
  * Edit hunks using a lightweight patch editor
  * Copy hunk patches to clipboard
* **Revert & Reset**: Revert individual commits, reset hard to any SHA, or **reset HEAD to a commit keeping changes as unstaged** (`git reset --mixed`).
* **Archive Safety**: Logs important commit SHAs (`START_TIME_HEAD`, `BEST_COMMITID`, `Undo`), so you can always recover an earlier state — with visible **failsafe reset** buttons.
* **Marking**: Mark/unmark commits for manual tracking (highlighted in the list).

### 🍒 Cherry-Pick

* **Single commit by SHA**: Cherry-pick one commit via the **Cherry-pick 1 Commit** button.
* **From the branch browser**: Select a commit (or check multiple commits in multi-select mode) in a read-only browse window and inject them into your current branch with **Cherry-pick selected commit(s)**.
* **Oldest-first ordering**: Multi-commit cherry-picks apply oldest to newest so the history stays linear.
* **Pre-flight confirmation**: Shows the exact order the selected commits will be applied in (numbered, with commit subjects and target branch).
* **Smart failure handling**: If a commit fails to apply, you are told *why* (conflict, already applied/no change, or other) with the conflicting files listed. You then choose:
  * **Undo entire cherry-pick** — reset back to the starting state
  * **Skip and continue** with the next commit
  * **Stop and handle manually**
* **Transparent results**: After the operation a summary shows how many commits were cherry-picked / skipped / not applied, with every SHA listed. Nothing is left in a half-finished cherry-pick state.

### 📦 Staged Changes Management

* **Handle Staged Changes dialog**: Repo menu → **Handle Staged Changes…** opens a persistent dialog with actions for staged files. The dialog stays open after each action and refreshes automatically.
* **Commit / Unstage Staged Changes Selectively**: Choose exactly which staged files to commit, amend, or unstage — with file checkboxes, tree view, and live diff preview.
  * **Commit Selected Files** — commit only the checked staged files
  * **Amend HEAD with Selected** — amend only the checked staged files into HEAD
  * **Unstage Selected** — unstage only the checked files (`git reset HEAD -- <files>`)
* **View Staged Diff**: 3-tab diff viewer (Plain, File-wise, Tree-wise) for all staged changes.
* **Unstage All**: Unstage all staged changes (`git reset HEAD`).
* **Discard Staged Changes**: Discard all staged changes with confirmation (`git reset HEAD`).
* **Amend HEAD Commit**: Amend staged changes into HEAD with the commit message pre-filled from HEAD (editable).
* **Stash Changes**: Stash all changes (staged and unstaged).
* **Staged changes warning**: If staged changes exist at startup, the Repo button is highlighted and an info dialog suggests using **Handle Staged Changes**.

### 🧩 Submodule Management

* **Submodules dialog**: Repo menu → **Submodules…** opens a manager listing every git submodule **and embedded gitlink** (a nested git repository added with plain `git add`, with no `.gitmodules` mapping) — with columns for **Path**, **Type** (submodule / embedded), **Status**, **Current SHA**, and **Recorded SHA**. All columns are user-resizable.
* **Status at a glance**: each row shows one of — *no change*, *pointer changed* (new commits in the submodule), *modified content* (uncommitted work inside the submodule), *not initialized*, or *conflict*.
* **Tickable rows**: submodules with changes are ticked by default and can be partially selected; unchanged rows are unticked and disabled. **Check All / Uncheck All** toggle only the modifiable rows.
* **Actions**: **Stage Pointer** (`git add -- <path>`), **Discard Pointer Change** (`git submodule update`, with per-path fallback for embedded repos), and **Commit Pointer…** (commits exactly the ticked pointer changes). History refreshes and undo state is saved automatically.
* **Submodule-aware commits**: **Bulk Commit** and **Amend** in the unstaged-changes dialog now commit exactly the files listed — a submodule pointer change is never silently swept into the commit; manage pointers deliberately via the Submodules dialog. Discard, stash, and the selective-commit flows were already pathspec-based and remain unaffected.

### 🔍 Discovery & Navigation

* **Live search & filter**: Instantly find commits while you type.
* **Advanced commit filtering**: Search by **SHA** (short, partial, or full 40-character), **commit message**, **filenames**, or **diff content** (with a per-keystroke debounce and a ≥3 character hint), plus **Match Case**, **Whole Word**, and **Display Only Matching** search options (matching commits are bolded). The **Whole Word** option always starts off on each app launch. Use the **`<` / `>`** buttons next to the search bar to jump to the previous / next matching commit (wraps around).
* **Search inside diffs**: Press **Ctrl+F** to search within the currently displayed diff, with match-case, whole-word, and next/previous navigation.
* **File-wise diff viewer**: Browse commit changes file by file for easier review (renames shown as one `old => new` row).
* **File-list hover toolbar**: Hovering any file list (File-wise, Tree-wise, and the equivalent lists in dialogs) reveals a floating toolbar: **Filter files** (live text filter with match counter and navigation), **Select all**, **Select none**, and a sticky **Show only selected** toggle that hides unchecked rows so you can review and untick exactly what is selected.
* **Consolidated Diff**: Set a start commit, then diff any range of history (or from HEAD down to any commit) in one combined view. The File-wise and Tree-wise tabs mark added files as `(Added new file)`, deleted files as `(Deleted)`, and renames as `old => new`.
* **View PR Diff**: Open a read-only **PR Preview** showing the combined branch diff vs its merge-base.
* **Browse Branch**: Open a separate read-only window for *any* other branch's history (with dimmed "viewer" styling so you always know it is read-only), then cherry-pick from it.
* **Checkout Branch**: Switch to another local branch, or create a local tracking branch from a branch on any configured remote (for example `origin/*` or `upstream/*`), via Repo menu → **Checkout Branch**. Requires a clean working tree; undo/redo, failsafe, and best-commit reset targets are re-based to the newly checked-out branch so they can never reset it to a commit from the previous branch. Short names resolve when they match exactly one remote branch; if several remotes have the name, `origin` is preferred.
* **Branch housekeeping**: Create a local branch at any commit via commit context menu → **Create Branch Here…** (at the bottom after the clipboard actions) without switching to it. Repo menu → **Branches…** opens a lightweight, non-modal window listing local branches plus remote-tracking branches from every configured remote, with their tip SHA and subject; local branch names use normal text while remote branch names are subtly color-coded. From there you can **Switch to** a branch (using the normal checkout safety checks; switching to a remote branch creates a local tracking branch), **Browse branch** in a read-only history window (the Branches window stays open so you can browse several branches), rename, or delete local branches. Remote rows are read-only for rename/delete but remain switchable/browsable; the current branch cannot be deleted, and deleting an unmerged branch requires an explicit force confirmation. Rename, delete, and switch are disabled in read-only/viewer mode and while a rebase is in progress; browsing remains available. The Branches window reuses an already-open window rather than stacking duplicates, and refreshes its list and permissions when it regains focus. See [Branches Window](docs/screenshots.md#61-branches-window).
* **Browse File Log**: Open a separate read-only window showing the history of a single file, via **Browse File Log…** in the Repo menu or **Browse file log** in the file-wise view's right-click menu. History follows renames (`git log --follow`), and the diff pane is scoped to that file.
* **Browse Log of a Commit**: Open a read-only history window for any commit (SHA or ref), prompted via **Browse Log of a Commit…** in the Repo menu with the number of commits to show.
* **Browse Reflog**: Open a read-only window of the repository's HEAD reflog, with **Copy SHA** and **Show log** actions and double-click to open a commit's history.
* **Browse Stashes**: Open a read-only window of the repository's stash list with an always-visible diff pane, plus **Apply + Keep**, **Apply + Drop**, and **Drop** actions (toolbar buttons and right-click menu) with confirmations and auto-refresh.
* **Find Merge-base**: Compute the merge-base between the current branch and any other branch, with one-click **Copy SHA to clipboard** (Repo menu → **Find Merge-base…**).
* **Rename/Move a File/Folder**: Rename or move any tracked (or untracked) path in the working tree via Repo menu → **Rename/Move a File/Folder…** — pick source and destination with file/folder browsers, then **Stage** it (for Repo → Handle Staged Changes), **Commit** it as a new commit, or **Amend** it into HEAD with an editable message. Guards prevent overwriting an existing destination, moving a folder into itself, or touching paths outside the repo / under `.git/`.
* **Remove a File from Repo**: Remove any tracked file or folder via Repo menu → **Remove a File from Repo…** — it is deleted from the working tree and staged as a deletion (`git rm`, folders recursively), then you choose **Stage** it (for Repo → Handle Staged Changes), **Commit** it as a new commit, or **Amend** it into HEAD with an editable message. A Yes/No confirmation always appears before anything is deleted (warning when uncommitted changes would be discarded via `git rm -f`); untracked paths are rejected because they have no history to restore from, and the path must be inside the repo but never the repo root or under `.git/`.
* **Apply Patch**: Apply a unified-diff/format-patch file via **Apply Patch…** in the Repo menu. Choose whether the changes are committed (using the patch's own commit message) or left unstaged in the working tree; failures are detected with a dry-run check so the repository is never left partially applied. The original patch file is not modified or deleted.
* **Create Patch**: Export any commit as a format-patch file via **Create Patch** in the commit right-click menu. The patch keeps the commit's own message, so it round-trips through Apply Patch.
* **Create patch(s) from selected commits**: In multi-select mode, the **Perform action on selected commits** menu offers **Consolidated single patch** (all changes combined into one unified-diff file) and **Multiple patches** (one format-patch per commit in a chosen folder).
* **Non-modal viewer windows**: The tabbed View Commit window, PR Diff, and consolidated-diff windows stay open while you keep using the main window — switch freely between them without closing the viewer.

### ⚡ Git Integration

* **Rebase onto**: One-click `git rebase main` / `git rebase master`, or rebase onto any branch/SHA you type.
* **Remote & upstream helpers**: `git fetch` / `git pull` / `git pull --rebase` via the **Pull** strategy dialog (with automatic conflict pre-check), dynamic `git reset --hard <resolved-upstream>`, and `git push` (`--force` / `--force-with-lease`) to a chosen remote — see [Remote and Upstream Operations](#-remote-and-upstream-operations) and the detailed [Multi-Remote Workflows guide](docs/remote-workflows.md).
* **Stash management**: Unstaged changes at startup can be **stashed**, **committed** (per file or all at once), **amended into HEAD**, or **discarded**. The app-created stash is tracked and offered for pop at exit, with conflict warnings before doing so.
* **Commit sign-off (`git commit -s`)**: Commit, amend, rephrase, and squash dialogs (including squash with above/below and multi-select squash) include a **Sign off** checkbox that adds a `Signed-off-by: Name <email>` trailer to the resulting commit using the repository's Git identity. The default is off unless enabled in **Configure → Preferences… → Commit**; a per-repository override can be set on the **Repository** page. If `user.name` / `user.email` is missing, the checkbox is disabled with a clear message. Existing trailers are preserved and Git avoids duplicating your own sign-off.
* **Commit Selectively**: Instead of committing everything at once, choose exactly what to commit from the unstaged-changes dialog:
  * Per-file **checkboxes** with `+N -M` stats; the bottom pane previews the **combined diff** of the checked files, with separator lines between files (like the main diff pane)
  * **Commit Selected Files** — a single commit containing only the checked files
  * **commit --amend selected files** — amend only the checked files into the HEAD commit, with the message pre-filled from HEAD (editable)
  * **git add -p** — interactive **hunk-by-hunk** selection: pick individual hunks of the checked files, grouped per file with `Select All / Deselect All` and a live counter, then finish with `git commit` or `git commit --amend`. Unchecked hunks stay untouched in the working tree (see the full walkthrough in [docs/screenshots.md](docs/screenshots.md#18-refine-changes-in-file))
  * Unchecked files stay completely untouched, and cancelling at any point leaves the repository unchanged

> **Note:** History-rewriting operations (rephrase, drop, squash, split, reorder, refine) require a **clean working tree and index** — no staged or unstaged changes. `git commit --amend` is different: staged changes can be intentionally included in the amended commit, so amend remains available when appropriate.

### 🌍 Remote and Upstream Operations


The **Remote / Upstream** group in the toolbar keeps your branch in sync with the right remote — which is not always `origin`. Pull, reset, and push resolve their target from your branch configuration first, so fork workflows (`origin` = your fork, `upstream` = canonical project) behave correctly. All operations run in the background with a progress dialog, are disabled in viewer mode, and refresh the commit list when done.

The dialog shows git's **real progress** — the current phase (Counting → Compressing → Receiving → Resolving deltas) with a live percentage — and fetch/pull/push add an **Abort** button: clicking it stops the transfer instantly, reports it as *aborted* (an info message, not an error), and refreshes nothing, since nothing changed. There is no overall time limit anymore, so a slow-but-healthy transfer is never cut off; instead, an operation whose remote goes completely silent for 2 minutes stops itself with a "no response" message. The `git pull --rebase` stage intentionally has no Abort — killing it mid-flight would leave the repository mid-rebase — but the fetch that runs right before it is abortable.

#### How the upstream is chosen (pull and reset)

1. **Configured upstream first** — if the branch tracks `upstream/main`, that exact ref is used. Example: `git branch --set-upstream-to=upstream/main main`.
2. **Safe fallback when no upstream is configured** — `origin/<branch>` if it exists; otherwise the only matching `<remote>/<branch>` when exactly one configured remote has that branch name.
3. **No guessing otherwise** — an ambiguous or missing target stops with a warning (*"No upstream branch found for '\<branch>'\."*). A missing configured upstream is **not** silently replaced with `origin`; fetch first so the configured ref exists.

| Actually configured | What the tool uses |
|---|---|
| `main` tracks `upstream/main` (fork scenario) | `upstream/main` for pull conflict preview/execution and reset |
| No upstream, `origin/feature` exists | `origin/feature` |
| No upstream, only `upstream/topic` exists | `upstream/topic` |
| No upstream, both `fork-a/topic` and `fork-b/topic` exist | none — warning (ambiguous) |

* **git fetch/pull** (the button opens the **Pull** dialog, which shows the resolved target, e.g. **Pull from upstream** / *"Fetch updates from `upstream/main`…"*):
  * **Fetch only** (`git fetch`) — updates remote-tracking refs only; never touches your branch or working tree, and needs no upstream. If an upstream was resolved only via fallback, the fetch explicitly names that remote.
  * **Fetch and merge** (default, `git pull --no-rebase`) — runs `git fetch`, then previews the merge with the read-only `git merge-tree` against the **same resolved upstream** that the pull will use. If any conflict is likely, the pull is **not run** and a warning names the resolved upstream and conflicting files so you can resolve them yourself; otherwise the merge runs.
  * **Fetch and rebase** (`git pull --rebase`) — same fetch + conflict pre-check, then rebases your local commits on top of the resolved upstream when safe.
  * The merge/rebase options require a resolved upstream and a clean working tree (no unstaged changes). In fork setups, pulling uses `upstream/main` while your local branch keeps tracking it; pushing can independently target your fork (see below).
* **git reset --hard \<upstream\>** — the button label updates dynamically to `git reset --hard upstream/main`, `git reset --hard origin/<branch>`, or `git reset --hard (no upstream)`. With a target, it asks for confirmation naming that exact ref, takes an undo snapshot first, and says **Nothing to do** if `HEAD` already equals it. With no safe target it refuses instead of guessing.
* **git push [--force]** — opens the push dialog with a **Remote** selector listing every configured remote. The default remote follows Git precedence: `branch.\<name\>.pushRemote` → `remote.pushDefault` → `branch.\<name\>.remote` → `origin` (or the first configured remote). The command includes the selected remote and current branch explicitly: `git push [--force|--force-with-lease] <remote> <branch>`. For a fork whose `main` tracks `upstream/main`, configure `git config branch.main.pushRemote origin` (or `remote.pushDefault origin`) so pushes default to your fork — or simply pick `origin` in the dialog. Detached-HEAD pushes are refused.
* **Remote branch discovery** — branch pickers, **Browse Branch**, checkout, and commit branch labels enumerate **all** `refs/remotes/*` from every configured remote (excluding `*/HEAD`), not only `origin/*`. Any `<remote>/<branch>` label is styled as remote (orange). Selecting a remote branch in **Checkout Branch** creates a local tracking branch (`git checkout -t <remote>/<branch>`) and refuses if the local branch already exists.
* **Branches window** — lists local branches first, then remote branches from all configured remotes. Remote rows can be **Switch to** (creates a local tracking branch) or **Browse branch**, but **Rename** and **Delete** are disabled for them.
* **Preferences** — the visibility option is now labelled **Show Remote Controls** (the saved key is unchanged, so existing settings carry over), and the group itself is titled **Remote / Upstream**.

For a complete fork walkthrough, troubleshooting notes, and safety details, see [docs/remote-workflows.md](docs/remote-workflows.md).

Screenshots: [docs/screenshots.md §22 Remote and Upstream Operations](docs/screenshots.md#22-remote-and-upstream-operations).

### 🎨 Premium User Experience

* **Adaptive Themes**: Toggle between a refined **Dark Theme** (VS Code-inspired charcoal palette) and a clean **Light Theme**.
* **Global consistency**: Every button, scrollbar, and dialog follows the chosen theme.
* **Persistent settings**: Theme, font family, font size, and UI preferences are saved across sessions.
* **Preferences window**: **Configure → Preferences…** collects six categories — **Appearance** (Theme, Font, Visibility, Reset Column Widths), **Commit** (sign-off default), **External Tools**, **Updates**, **Repository** (per-repository sign-off override), and **Advanced** (Reset Preferences) — in one dialog. Edits are staged in the dialog: **Cancel** leaves all settings unchanged, **Apply** saves without closing, and **OK** saves and closes. Repository-specific overrides resolve as repository override → global setting → built-in default. **Reset Preferences** clears all preferences, including repository-specific overrides, and restarts the app. See [Preferences Window](docs/screenshots.md#60-preferences-window).
* **Per-window font zoom**: Adjust the code font-size with the **+/- (zoom)** buttons in the status bar.
* **Visual feedback**: Instant "Copied" notifications for clipboard actions (SHA, message, or both).
* **Resizable dialogs**: Long result/confirmation dialogs can be resized to read all the details.
* **Crash report dialog**: If an unexpected error ever crashes the tool, a dialog shows the complete traceback (in your configured font) with **Copy to Clipboard** and **Open GitHub Issue** (issue title/body pre-filled), plus **Noted. Continue** to keep the app running or **Exit App** to quit cleanly.
* **Auto-background on launch**: When run from a terminal, the tool automatically detaches and runs in the background, returning the terminal immediately.
* **Tree view in file dialogs**: Stage files and commit staged changes dialogs include a Tree View tab with folder hierarchy, checkboxes, and stats.
* **Full Height Diff View**: Toggle button below the diff pane maximizes diff viewing area by collapsing commit details and hiding bottom controls — click again to restore. While active, **git fetch/pull** and **git push [--force]** buttons appear in the main control row (before Git Diff) so remote actions stay reachable.
* **Collapsible commit details**: Click the disclosure arrow (▼/▶) on the commit header to collapse/expand the message, giving more space to the diff.
* **Collapsible file lists**: Click File-wise Diff or Tree-wise Diff tab titles to toggle file list visibility. Switching to a tab auto-expands its file list; selecting a new commit resets both to collapsed.

## ⌨️ Keyboard Shortcuts

| Shortcut | Action |
|-----------|----------|
| `/` | Focus the search bar |
| `Esc` | Clear search, close dialog (commit-message prompts confirm before discarding; progress dialogs stay open), or exit multi-select mode |
| `Ctrl+F` | Focus the diff search bar (available in every diff view) |
| `Ctrl+Q` | Exit application |
| `Ctrl+Z` | Undo last operation (disabled while editing text) |
| `Ctrl+Y` | Redo last undone operation |
| `F5` | Refresh commit history |
| `Shift+F5` | Rescan repository (refreshes history first, then checks for unstaged changes) |
| `Ctrl+F9` | Restart with latest code (cloned repos only, when an update is detected) |

## 🖱️ Right-Click (Context) Menu

Right-clicking any commit gives you quick access to:

* Mark / unmark a commit, view the commit (opens the tabbed Plain / File-wise viewer)
* **Create Patch** — save the commit as a format-patch file (re-appliable via Repo → Apply Patch…)
* **Tag** — create a lightweight or annotated git tag on the commit
* Reset hard to a commit, reset HEAD to here (keep changes), set the BEST commit, revert
* Rephrase, drop
* **Squash commits** submenu — squash with above/below, or multi-select any range to squash (also via the **Perform action on selected commits** menu)
* **Move Commit** submenu — move up/down or drag to reorder (drag also works on a contiguous block of checked commits in multi-select mode)
* **Split Commit** submenu — split, per-file split, move file(s) out, drop file(s), refine hunks
* **Consolidated Diff** submenu — set start commit, diff to here, or diff HEAD to here
* Copy SHA / message / both to clipboard
* **Create Branch Here…** — create a local branch at the selected commit (after a separator)

---

## 📸 Screenshots

See the [Screenshots & Feature Guide](docs/screenshots.md) for visual documentation of all features.

All screenshots are captured and hosted in the separate [screenshots repository](https://github.com/shyjun/git-interactive-rebase-gui-tool-screenshots) (`screenshots/` folder, `.webp` format) and embedded into the guide via raw URLs.

---

## 🎥 Demo Video

[![Demo Video](https://img.youtube.com/vi/JlV4O1C3uPU/0.jpg)](https://www.youtube.com/watch?v=JlV4O1C3uPU)

---

## 🤔 Why this tool?

Interactive rebasing in Git is powerful, but repeatedly editing raw rebase todo files can become tedious during commit cleanup workflows.

This tool is designed as a lightweight visual helper around Git interactive rebase, especially useful while cleaning up a feature branch before raising a PR.

Useful when a commit accidentally contains mixed changes — for example:
feature work + debug code, code + documentation, or unrelated edits inside the same file.

### Why it is different

* **Uses native Git under the hood**

  All operations are executed using standard Git commands.
  No custom Git implementation or hidden logic.

  This also means that when Git itself improves or adds new capabilities, the tool automatically benefits from them.

* **Lightweight setup**

  No heavy installation or large Git client required.

* **Focused specifically on interactive rebase**

  Instead of being a full Git client, the tool focuses only on commit history cleanup workflows:

  * reorder/squash/split/rephrase/drop commits
  * cherry-pick commits between branches
  * refine file changes
  * move changes to new commits
  * clean up history before PR creation

**Key Strength:** Uses **native Git under the hood** — all operations are executed using standard Git commands.

---

## 🚀 Technical Details

* **Core**: Python 3.x
* **GUI Framework**: PySide6 (Qt)
* **Styling**: Global QSS with dynamic color mapping.
* **Git Integration**: Direct subprocess communication with the Git CLI.
* **Persistence**: `QSettings` for storing theme, font, UI visibility, sign-off defaults, external tool choice, update checks, and per-repository overrides across sessions.

---

## 🛠️ Requirements & Usage

### Prerequisites

* Python 3.10+
* Git CLI installed and available in PATH (`git --version` should work).
* `PySide6` installed (`pip install PySide6`).
* A graphical desktop session (X11/Wayland on Linux, console/RDP on Windows, logged-in GUI session on macOS). It cannot run over plain SSH or in a headless (`init 3`) session — the tool detects this at startup and exits with a clear error instead of crashing.

---

## 📦 Installation (Recommended)

```bash
pip install git+https://github.com/shyjun/git-interactive-rebase-gui-tool.git
```

Then run:

```bash
git_interactive_rebase
```

If the command is not found (common on Windows — the console-script `.exe` lives in a Python `Scripts` folder that may not be on your PATH), run the tool as a module instead. It works no matter where pip installed the launcher:

```bash
python -m git_interactive_rebase
```

All arguments work the same with either launch form.

---

## 🧪 Running Without Installation

If you prefer to run directly from source:

```bash
python3 git_interactive_rebase.py
```

---

## ⚙️ Command Line Arguments

The tool auto-detects the type of positional arguments (file, branch, tag, or commit ref):

```bash
python3 git_interactive_rebase.py                         # auto-detect base, show history
python3 git_interactive_rebase.py <branch>                # browse a branch (read-only)
python3 git_interactive_rebase.py <tag>                   # browse from a tag (read-only)
python3 git_interactive_rebase.py <file>                  # open file log (read-only)
python3 git_interactive_rebase.py <commit-ref>            # start from a specific commit
python3 git_interactive_rebase.py <branch> <file>         # browse branch, filtered to file
python3 git_interactive_rebase.py <tag> <file>            # browse tag, filtered to file
```

Other options:

```bash
python3 git_interactive_rebase.py --viewer-mode           # read-only viewer mode
python3 git_interactive_rebase.py -C /path/to/repo       # different repository location
python3 git_interactive_rebase.py --quiet                # suppress routine logs (errors/warnings only)
python3 git_interactive_rebase.py -q
python3 git_interactive_rebase.py --verbose              # verbose logs (perf, ctx, diff, stats, thread, rescan)
python3 git_interactive_rebase.py -v
python3 git_interactive_rebase.py --update                # update tool and exit
python3 git_interactive_rebase.py --version               # print version and exit
```

Notes: `--quiet`/`--verbose` do not change auto-background behavior; `--version` and `--update` still work with `-q`.

Detection priority for positional args: file → branch → tag → commit ref → error.

If no arguments are given, the tool automatically detects your branch base
and shows the commits since that point. If detection fails, it falls back to
the 200 most recent commits with a **Load 100 more** option to extend further.

---

## 🔄 Staying Updated

This project is actively under development, with new features and improvements added regularly.

### Update from inside the app

1. Click **Configure → Check for updates**.
2. If a newer version is available, click **Update Now** — a progress bar runs while the tool updates itself, then reports success or failure.
3. Restart the tool to apply the update.

The version shown in the status bar, Help dialog, and update checks is the **running version** loaded when the session started. If the source checkout or pip package is updated outside the app while it is running, **Check for updates** compares against that running version: when the on-disk copy already matches GitHub it reports **Update downloaded — restart to load `<sha>`** instead of claiming no update is available.

For a Git checkout, update checks also use commit ancestry: if your local checkout is ahead of GitHub (for example, while developing with unpushed commits), the older remote commit is already included in your history, so the check treats it as **No Updates / Up to date** instead of reporting a false update. The self-update path also refuses to reset a checkout that already contains the remote commit. Pip installs have no local Git history and continue to compare version SHAs.

#### Automatic startup check

The status bar always shows the running tool's version, for example **Version: c45afba**. By default, the tool checks for updates in the background when it starts, and the status indicator reflects each state:

- **Checking for updates…** — the startup check is in progress.
- **Up to date** — the running version matches the latest remote commit. This confirmation stays visible for 5 seconds, then hides so only the version remains.
- **Update available: \<remote-sha\>** — a newer version exists (orange, persistent). Use **Configure → Check for updates** to apply it.
- **Update check failed** — the remote could not be reached (persistent; hover for details).
- **Restart required** — an update completed or was already downloaded outside the app; restart to load the new version.

Running **Configure → Check for updates** manually updates the same indicator. To disable the automatic startup check, uncheck **Configure → Check for updates at startup** (also available in **Configure → Preferences… → Updates**). The preference is remembered across sessions.

#### Quick restart shortcut

When running from a cloned repository, press **Ctrl+F9** after updating to restart the tool with the latest code — no manual restart needed.

The update can run while the app is open; only the files on disk are changed, and the running session keeps working on the old version until you restart.

If you'd rather update later, the same dialog offers **Copy to clipboard** with the command to run manually. The app figures out how to update itself depending on how it was installed:

- **pip install** → `git_interactive_rebase --update`
- **cloned repository** → `python3 <tool-folder>/git_interactive_rebase.py --update`

For a cloned repository, the update refuses to run if your local clone has uncommitted changes — commit or stash them and try again.

### Update manually

#### If installed via pip

```bash
pip uninstall git-interactive-rebase-gui-tool
pip install git+https://github.com/shyjun/git-interactive-rebase-gui-tool.git
```

#### If installed by cloning repository

```bash
git pull
```

You can also use **Configure → Check for updates** in the app to compare the running version against the remote.

---

## GitHub Actions Notifications

The repository uses GitHub Actions for linting and import tests.

When the workflow fails, it can send notifications to a mobile device through:

- [Pushover](https://pushover.net/)
- [ntfy](https://ntfy.sh/)

### Forking and CI notifications

If you fork this repository:

- GitHub Actions workflows are copied to your fork.
- Repository secrets are **not copied**.
- CI checks will still run, but failure notifications will not work until you configure your own notification credentials.

To enable notifications in your fork, add these repository secrets under:

**Settings → Secrets and variables → Actions**

| Secret | Description |
|---|---|
| `APP_TOKEN` | Pushover application token |
| `PUSHOVER_USER_KEY` | Pushover user key |
| `TOPIC` | ntfy topic name |

Use your own Pushover account, application token, and ntfy topic. Do not commit notification credentials to the repository.

The notification step uses `curl` to call the Pushover and ntfy HTTP APIs. No Pushover or ntfy application needs to be installed on the GitHub Actions runner.

**Security note:** An ntfy topic can act like a password when anonymous publishing is enabled. Use a private, unpredictable topic and configure authentication if the topic must remain protected.

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).

---

⭐ If this tool helps you, consider starring the repository!