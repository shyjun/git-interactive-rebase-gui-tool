from lib.dialogs import BranchesDialog
from lib.git_helpers import rebase_in_progress
from lib.app_window.helpers import _log


class BranchMixin:
    """Open the modeless branch window (switch/browse, rename, delete)."""

    def _branches_can_modify(self):
        return (
            not getattr(self, "viewer_mode", False)
            and not rebase_in_progress(self.repo_path)
        )

    def _clear_branches_dialog(self, dialog):
        if getattr(self, "branches_dialog", None) is dialog:
            self.branches_dialog = None

    def handle_branches(self):
        # Reuse the open Branches window instead of stacking duplicates.
        existing = getattr(self, "branches_dialog", None)
        if existing is not None:
            try:
                existing.refresh_state()
                existing.show()
                existing.raise_()
                existing.activateWindow()
                return
            except RuntimeError:
                # The underlying C++ dialog was already destroyed.
                self.branches_dialog = None

        dialog = BranchesDialog(
            self.repo_path,
            font_size=self.current_font_size,
            font_family=self.current_font_family,
            can_modify=self._branches_can_modify(),
            parent=self,
            can_modify_provider=self._branches_can_modify,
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
            # Keep the Branches window open so several branches can be
            # browsed in read-only viewers without reopening this window.
            if not self.handle_browse_branch(branch_name=branch_name):
                try:
                    dialog.refresh_state()
                except RuntimeError:
                    pass

        dialog.changed.connect(_on_changed)
        dialog.switch_requested.connect(_on_switch_requested)
        dialog.browse_requested.connect(_on_browse_requested)
        dialog.finished.connect(
            lambda *_: self._clear_branches_dialog(dialog))
        self.branches_dialog = dialog
        dialog.setModal(False)
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()
