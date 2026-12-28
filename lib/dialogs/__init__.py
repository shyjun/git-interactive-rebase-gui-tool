# Re-export all symbols so that ``from lib.dialogs import X`` continues to work unchanged.

from .diff_dialogs import (
    BranchDiffDialog,
    CommitDiffDialogBase,
    DiffViewerDialog,
    FileWiseViewDialog,
    SingleCommitViewDialog,
    StagedDiffDialog,
    UnstagedDiffDialog,
    ViewCommitDialog,
)

from .commit_action_dialogs import (
    AggressiveRemoveConfirmationDialog,
    CherryPickDialog,
    ConfirmDropFileDialog,
    ConfirmMoveFileDialog,
    ConfirmRemoveFileOnwardsDialog,
    ConfirmRenameFileOnwardsDialog,
    DropDialog,
    DropFileFromCommitDialog,
    MultiSquashDialog,
    NewCommitMessageDialog,
    ProgressDialog,
    RefineFileSelectDialog,
    RevertCommitDialog,
    SplitCommitDialog,
    SquashDialog,
)

from .history_branch_dialogs import (
    ApplyPatchDialog,
    BlameFileDialog,
    BranchesDialog,
    BrowseBranchDialog,
    BrowseCommitLogDialog,
    BrowseFileLogDialog,
    CheckoutBranchDialog,
    CreateBranchDialog,
    DiffFileAtRefDialog,
    MergeBaseDialog,
    MergeBaseResultDialog,
    OpenFileAtRefDialog,
    RefTargetDialog,
    StashNoticeDialog,
    TagCommitDialog,
)

from .hunk_file_dialogs import (
    BlameDialog,
    CommitSelectivelyDialog,
    DropHunkDialog,
    EditHunkDialog,
    ElidedLabel,
    HunkWidget,
    RefineChangesDialog,
    SelectiveHunkDialog,
    UnstagedChangesDialog,
    open_blame_window,
)

from .unstaged_dialogs import (
    StageFilesDialog,
    StagedChangesDialog,
)

from .rename_move_dialog import (
    RemoveFileDialog,
    RenameMoveDialog,
)

from .configure_dialogs import (
    ConfigureDiffToolDialog,
)

from .font_dialog import (
    FontDialog,
)

from .settings_dialog import (
    SettingsDialog,
)

from .push_dialog import (
    PushDialog,
)

from .pull_dialog import (
    PullDialog,
)

from .submodule_dialogs import (
    SubmodulesDialog,
)
