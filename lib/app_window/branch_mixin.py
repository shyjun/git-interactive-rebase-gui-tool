from lib.dialogs import BranchesDialog
from lib.git_helpers import rebase_in_progress
from lib.app_window.helpers import _log


class BranchMixin:
    """Open the lightweight local-branch housekeeping window."""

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

        dialog.changed.connect(_on_changed)
        dialog.exec()
