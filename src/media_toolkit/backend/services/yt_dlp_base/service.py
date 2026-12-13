import yt_dlp #type:ignore
from yt_dlp.utils import Popen as YtPopen #type:ignore

import weakref
import threading
from typing import Any, cast
from urllib.parse import urlparse, parse_qs
from abc import ABC, abstractmethod
from dataclasses import dataclass

from media_toolkit.backend.event_bus import EventBus, Events
from media_toolkit.backend.services.type import StoppedService, ServiceError
from media_toolkit.type import DownloadInfo, DOWNLOAD_FOLDER

import logging
LOGGER = logging.getLogger(__name__)

@dataclass(slots=True)
class DownloadParams:
    abr: float | None = None
    height: int | None = None


class YtDlpBase(ABC):
    def __init__(self, download_info: DownloadInfo, id: int):
        self.url = download_info.link
        self.id = id
        self.format = download_info.format
        self.is_playlist = download_info.is_playlist
        self.progress_dict: dict[str, Any] = {}
        self.stop_event = False
        self.output_folder = DOWNLOAD_FOLDER / f'media_toolkit_{self.id}'
        self.options: dict[str, Any] = {}

        self.lock = threading.Lock()
        self.ffmpeg_processes: weakref.WeakSet[YtPopen] = weakref.WeakSet()

        self.event_bus = EventBus()
        self.params_by_pos: dict[int | None, DownloadParams] = {}
        "None for single video"

    def _create_download_path(self) -> str:
        """add download path based on playlist param"""

        if self.is_playlist:
            return str(
                self.output_folder / "%(playlist_title)s" / "%(title)s.%(ext)s"
            )
        else:
            return str(self.output_folder / "%(title)s.%(ext)s")

    def validate(self):
        """validate, if downloading object is in consistant state"""

        format_url = self.url.lower()
        query = parse_qs(urlparse(self.url).query)

        if "youtube" in format_url:
            has_list = 'list' in query
            has_video = 'v' in query or urlparse(self.url).netloc.endswith('youtu.be')
            is_short = 'shorts' in self.url

            if is_short:
                if self.is_playlist:
                    raise ServiceError("shorts can't be be downloaded in playlist group")
                else:
                    return
            if not self.is_playlist and not has_video:
                raise ServiceError('user wants single video but url is only playlist')
            if self.is_playlist and not has_list:
                raise ServiceError('want playlist but url is single video')

    def fetch_data(self) -> dict[str, Any]:
        options = self.options.copy()
        if self.is_playlist:
            options['extract_flat'] = 'in_playlist'
        with yt_dlp.YoutubeDL(options) as ytd: #type:ignore
            info = ytd.extract_info(self.url, download=False)
        return cast(dict[str, Any], info)

    def _collect_video_params(self, info: dict[str, Any]) -> None:
        """
        hook method to yt_dlp downloading,
        that takes update dict and setup current video metadata
        """

        abr, height = info.get('abr'), info.get('height')
        pos = info.get('playlist_autonumber') or None
        pos = pos - 1 if pos is not None else None
        params = self.params_by_pos.setdefault(pos, DownloadParams())
        if abr:
            params.abr = abr
        if height:
            params.height = height

    def _progress_hook(self, d: dict[str, Any]) -> None:
        self.progress_dict = d
        info = d.get('info_dict') or {}
        self._collect_video_params(info)
        self.event_bus.publish(Events.UPDATED_PROGRESS)

    def _postprocessor_hook(self, d: dict[str, Any]) -> None:
        """
        currently not used, only alternate to _progress_hook,
        if it needs to be used in postprocessor
        """

        self.progress_dict = d
        self.event_bus.publish(Events.UPDATED_PROGRESS)

    def _stop_hook(self, d: dict[str, Any]) -> Any:
        if self.stop_event:
            raise StoppedService()

    @abstractmethod
    def download(self, info: dict[str, Any]) -> None:
        """download audio from url with current settings"""

    def kill_postprocess(self) -> None:
        """kill postprocessing, if it is running"""

        with self.lock:
            processes = tuple(self.ffmpeg_processes)
        for proc in processes:
            if proc.poll() is None:
                proc.kill()
