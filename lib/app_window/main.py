from PySide6.QtWidgets import QMainWindow

from lib.app_window.init_mixin import InitMixin
from lib.app_window.ui_mixin import UIMixin
from lib.app_window.appearance_mixin import AppearanceMixin
from lib.app_window.preferences_mixin import PreferencesMixin
from lib.app_window.toolbar_mixin import ToolbarMixin
from lib.app_window.diff_mixin import DiffMixin
from lib.app_window.undo_mixin import UndoMixin
from lib.app_window.update_mixin import UpdateMixin
from lib.app_window.reset_mixin import ResetMixin
from lib.app_window.cherry_pick_mixin import CherryPickMixin
from lib.app_window.browse_mixin import BrowseMixin
from lib.app_window.branch_mixin import BranchMixin
from lib.app_window.commit_ops_mixin import CommitOpsMixin
from lib.app_window.squash_mixin import SquashMixin
from lib.app_window.split_mixin import SplitMixin
from lib.app_window.rebase_mixin import RebaseMixin
from lib.app_window.stash_mixin import StashMixin
from lib.app_window.rescan_mixin import RescanMixin
from lib.app_window.menus_mixin import MenusMixin
from lib.app_window.submodule_mixin import SubmoduleMixin
from lib.app_window.rename_move_mixin import RenameMoveMixin
from lib.app_window.remove_file_mixin import RemoveFileMixin


class GitInteractiveRebaseApp(
    InitMixin,
    UIMixin,
    AppearanceMixin,
    PreferencesMixin,
    ToolbarMixin,
    DiffMixin,
    UndoMixin,
    UpdateMixin,
    ResetMixin,
    CherryPickMixin,
    BrowseMixin,
    BranchMixin,
    CommitOpsMixin,
    SquashMixin,
    SplitMixin,
    RebaseMixin,
    StashMixin,
    RescanMixin,
    SubmoduleMixin,
    RenameMoveMixin,
    RemoveFileMixin,
    MenusMixin,
    QMainWindow,
):
    pass
