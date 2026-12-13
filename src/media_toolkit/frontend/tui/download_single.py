from media_toolkit.task_types import TaskState
from media_toolkit.protocols import TaskSupportBasics

from .download_helpers import DownloadLabels, DownloadItem

class DownloadSingleWidget(DownloadItem[TaskSupportBasics]):
    def sync_state(self) -> None:
        super().sync_state()
        if self.backend_task.status in (TaskState.FINISHED, TaskState.FAIL, TaskState.CANCELLED):
            self.query_one(DownloadLabels).update_fallback()
