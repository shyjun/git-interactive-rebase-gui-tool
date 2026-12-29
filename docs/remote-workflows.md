# Remote & Upstream Workflows

This guide explains how the tool chooses a remote and upstream branch for **pull**, **reset**, **push**, and branch browsing/checkout. It is written for repositories with one remote as well as fork/multi-remote layouts such as:

```text
origin   → git@github.com:me/project.git          (your fork)
upstream → git@github.com:org/project.git         (canonical project)
```

The guiding rule is simple: **use Git's configured branch relationships first, and never silently guess a destructive target.**

---

## 1. Upstream resolution for pull and reset

Pull and reset-to-upstream share the same resolver:

1. **Configured upstream first.** If the current branch has an upstream configured (for example `main` tracks `upstream/main`), that exact ref is used.
2. **Safe fallback when no upstream is configured.**
   - If `<fallback>/<branch>` exists (normally `origin/<branch>`), it is used.
   - Otherwise, if **exactly one** configured remote has a branch named `<branch>`, that `<remote>/<branch>` is used.
3. **No target when it is missing or ambiguous.** The operation stops with a warning instead of picking a random remote.

The fallback is used only when the branch has **no** configured upstream. If a branch is configured to track `upstream/main` but `upstream/main` has not been fetched yet, the tool does **not** quietly fall back to `origin/main`; it tells you to fetch first (or choose **Fetch only**), then the resolved upstream becomes available.

### Resolution examples

| Branch configuration | Available tracking refs | Resolved target |
|---|---|---|
| `main` tracks `upstream/main` | `origin/main`, `upstream/main` | `upstream/main` |
| No upstream configured | `origin/feature` exists | `origin/feature` |
| No upstream configured | only `upstream/topic` exists | `upstream/topic` |
| No upstream configured | `fork-a/topic` and `fork-b/topic` exist, no `origin/topic` | none — warning (ambiguous) |
| Configured `upstream/main`, not fetched yet | `origin/main` exists | none — warning to fetch first |

---

## 2. Pull behavior

The toolbar button opens the **Pull** dialog. Its title and subtitle show the resolved upstream, for example **Pull from upstream** and **Fetch updates from upstream/main**.

The three choices are:

- **Fetch only** — runs `git fetch` and updates remote-tracking refs without touching the branch or working tree. It works even when no upstream is configured.
- **Fetch and merge** — fetches first, previews the merge with read-only `git merge-tree`, and only runs `git pull --no-rebase` if the preview is clean.
- **Fetch and rebase** — same fetch and conflict preview, then `git pull --rebase` when safe.

The fetch, conflict preview, and actual pull all use the **same resolved target**:

- When an upstream is configured, the fetch updates that branch's remote.
- When the target came from fallback resolution, the fetch names that remote explicitly.
- The final pull passes the resolved remote and branch explicitly (for example `git pull --no-rebase --progress upstream main`), so preview and execution cannot drift apart.

If the preview detects a conflict, the pull is **not** run. The warning names the resolved upstream (for example `upstream/main`) and lists the conflicting files so you can resolve them manually.

The merge/rebase options require a clean working tree and a resolved upstream. **Fetch only** never requires an upstream.

---

## 3. Reset to upstream

The toolbar button previously labelled `git reset --hard origin/<branch>` is now labelled dynamically with the branch's resolved upstream:

- `git reset --hard upstream/main` when `main` tracks `upstream/main`;
- `git reset --hard origin/feature` when there is no configured upstream but `origin/feature` exists;
- `git reset --hard (no upstream)` when no safe target can be resolved.

The button is disabled from performing a reset when there is no target. When there is a target, the confirmation dialog names the exact ref, for example **Confirm Reset to Upstream** with `reset --hard upstream/main`. An undo snapshot is still taken before the reset, and if `HEAD` already equals that upstream commit the app reports **Nothing to do** without touching the working tree.

This matters in a fork: if `origin/main` and `upstream/main` point to different commits, the destructive reset follows the branch's configured upstream rather than whichever branch happens to sit on `origin`.

---

## 4. Fork workflow: pull from upstream, push to your fork

A common fork setup is:

```bash
git clone git@github.com:me/project.git   # origin = your fork
cd project
git remote add upstream git@github.com:org/project.git
git fetch upstream
git branch --set-upstream-to=upstream/main main
```

In this layout:

- **Pull** resolves `upstream/main`, previews conflicts against `upstream/main`, and runs `git pull ... upstream main`.
- **Reset to upstream** resets `main` to `upstream/main`.
- **Push** defaults to the branch's configured push remote. Since `main` currently tracks `upstream/main`, plain Git precedence would target `upstream` unless a push remote is configured. For contributing to your fork, set one of:

```bash
# Preferred for this repository only:
git config branch.main.pushRemote origin

# Or repository-wide fallback:
git config remote.pushDefault origin
```

Once configured, the Push dialog opens with **origin** selected. You can also select **origin** manually in the dialog's **Remote** drop-down for a single push, even without changing Git config.

If you maintain the canonical repository itself and want pushes to go to `upstream`, leave push configuration alone or set `branch.main.pushRemote upstream`.

---

## 5. Push target and the Remote selector

The Push dialog shows all configured remotes in a **Remote** selector and updates its subtitle to the selected target.

The default selection follows this precedence:

1. `branch.<name>.pushRemote`
2. `remote.pushDefault`
3. `branch.<name>.remote` (the branch's configured remote/upstream)
4. `origin` if it exists, otherwise the first configured remote (with `origin` as the final fallback label when no remote is configured)

The selected remote is written explicitly into the command, together with the current branch:

```text
git push origin main
git push --force origin main
git push --force-with-lease origin main
```

Other options in the dialog, progress reporting, abort handling, timeouts, and reaction messages are unchanged. Pushing a detached HEAD is refused with a warning because there is no current branch to name in the command.

---

## 6. Remote branch discovery, browsing, and checkout

Previously branch discovery assumed `refs/remotes/origin/*`. It now enumerates **all configured remotes** under `refs/remotes/` (skipping symbolic `*/HEAD` entries).

This affects:

- **Checkout Branch** and other branch selectors — lists local branches plus remote branches from every remote, such as `origin/main`, `upstream/main`, `upstream/release`, etc.
- **Browse Branch** — accepts qualified remote branches from any remote, and resolves a short name to the unique matching remote branch.
- **Remote marker colouring** — any `<remote>/<branch>` matching a configured remote prefix is styled as remote (orange), not only `origin/*`.
- **Commit branch labels** — branch map loading includes master/main/current-branch refs on every remote and the current branch's configured upstream, plus any extra remote branch being browsed.

### Short-name resolution

When you type a short branch name that is not a local branch:

- If exactly one remote has `<name>`, it resolves to `<remote>/<name>`.
- If several remotes have it, `origin/<name>` is preferred when present; otherwise a deterministic match is chosen.
- Local branches always win over remote branches with the same short name.

### Checkout from a remote branch

Entering or selecting a qualified remote branch such as `upstream/topic`:

1. Creates a local branch named `topic`.
2. Sets it to track `upstream/topic` (`git checkout -t upstream/topic`).
3. Refuses if local `topic` already exists, telling you to select the existing local branch instead.

The same flow works for a uniquely matching short name. Checkout still requires a clean working tree and follows the normal safety/undo handling.

---

## 7. Branches window

**Repo → Branches…** now lists both local and remote-tracking branches:

- Local branches appear first, with the current branch at the top, then alphabetically. They support **Switch to**, **Browse branch**, **Rename…**, and **Delete Branch** as before.
- Remote branches from every configured remote appear after local branches, alphabetically. Their branch names are subtly tinted with the remote color (local names stay normal), while selected rows keep the standard selection text color. Remote entries are read-only:
  - **Switch to** is enabled and creates a local tracking branch through the normal checkout flow.
  - **Browse branch** is enabled and opens a read-only history window for that remote branch.
  - **Rename…** and **Delete Branch** are disabled.
- In read-only/viewer mode and during a rebase, the existing guards still apply: switching/renaming/deleting are disabled, while browsing remains available.
- The window is non-modal: **Browse branch** opens a read-only history viewer while keeping the Branches window open, and the list and modify permissions refresh whenever the Branches window is activated again. Opening **Repo → Branches…** while it is already open raises the existing window instead of creating another one.

---

## 8. UI labels and preferences

To match the broader remote support:

- The toolbar group is titled **Remote / Upstream** instead of **Origin**.
- The visibility preference is labelled **Show Remote Controls** instead of **Show Origin**.
- The underlying preference key (`show_origin_options`) is unchanged, so existing saved visibility choices continue to work when upgrading.

---

## 9. Safety and troubleshooting

### "No upstream branch found for '<branch>'"

Fix by one of:

```bash
# Configure tracking explicitly:
git branch --set-upstream-to=origin/<branch> <branch>

# Or fetch a remote branch so fallback resolution can find it:
git fetch origin
```

For a fork whose canonical branch is on `upstream`:

```bash
git fetch upstream
git branch --set-upstream-to=upstream/main main
```

### Configured upstream is not fetched yet

Run **Fetch only** in the Pull dialog (or `git fetch <remote>`). The tool intentionally will not fall back to another remote when a configured upstream is missing.

### Push targets the wrong remote in a fork

Check the **Remote** drop-down in the Push dialog, or configure the default:

```bash
git config branch.main.pushRemote origin
# or
git config remote.pushDefault origin
```

### Branch name matches several remotes

Use the qualified name in the selector, for example `upstream/release` or `origin/release`, instead of the short name. Branch pickers list qualified names from every remote, so selecting from the list is unambiguous.

---

## Related documentation

- [README — Remote and Upstream Operations](../README.md#-remote-and-upstream-operations)
- [Screenshots & Feature Guide §22 — Remote and Upstream Operations](screenshots.md#22-remote-and-upstream-operations)
- [Screenshots & Feature Guide §38 — Show Local Branches](screenshots.md#38-show-local-branches)
- [Screenshots & Feature Guide §61 — Branches Window](screenshots.md#61-branches-window)
