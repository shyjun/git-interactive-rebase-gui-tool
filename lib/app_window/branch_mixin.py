from lib.dialogs import BranchesDialog
from lib.git_helpers import rebase_in_progress
from lib.app_window.helpers import _log


class BranchMixin:
    """Open the local-branch window (switch/browse, rename, delete)."""

    def handle_branches(self):
        can_modify = (
            not getattr(self, "viewer_mode", False)
            and not rebase_in_progress(self.repo_path)
        )
        dialog = BranchesDialog(
            self.repo_path,
            font_size=self.current_font_size,
            font_family=self.current_font_family,
            can_modify=can_modify,
            parent=self,
        )

        def _on_changed():
            _log("[branches] Branch ref changed; refreshing history/markers.")
            self.load_history()
            self.update_window_title()

        def _on_switch_requested(branch_name):
            _log(f"[branches] Switching to branch '{branch_name}'")
            if self.handle_checkout_branch(branch_name=branch_name):
                dialog.accept()

        def _on_browse_requested(branch_name):
            _log(f"[branches] Browsing branch '{branch_name}'")
            # Close the modal Branches window first so the read-only viewer
            # opens unblocked and can actually be interacted with.
            dialog.accept()
            self.handle_browse_branch(branch_name=branch_name)

        dialog.changed.connect(_on_changed)
        dialog.switch_requested.connect(_on_switch_requested)
        dialog.browse_requested.connect(_on_browse_requested)
        dialog.exec()
