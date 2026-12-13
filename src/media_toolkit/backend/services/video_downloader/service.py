import yt_dlp #type:ignore
from yt_dlp.postprocessor.embedthumbnail import EmbedThumbnailPP #type:ignore
from yt_dlp.postprocessor.common import PostProcessor #type:ignore
from yt_dlp.postprocessor.ffmpeg import FFmpegVideoConvertorPP, FFmpegPostProcessor, resolve_mapping #type:ignore
from yt_dlp.utils import DownloadError, prepend_extension, replace_extension #type:ignore
from yt_dlp.networking.exceptions import HTTPError #type:ignore

import os
from typing import Any, cast
from collections.abc import Generator
from copy import deepcopy

from media_toolkit.type import DownloadInfo, FFMPEG_DIR, DENO_EXE
from media_toolkit.backend.services.yt_dlp_base import YtDlpBase
from media_toolkit.backend.services.type import ROUND_ABR_TOLERANCE, YT_DLP_TUMBNAIL_SUPPORT
from media_toolkit.backend.yt_dlp_patch import _CURRENT_DOWNLOAD

import logging
LOGGER = logging.getLogger(__name__)

class CappedVideoConvertorPP(FFmpegVideoConvertorPP):
    """
    Postprocessor, that that will be used everytime,
    when requested audio kbps is lower then current kbps.
    Also will be used, when containers does not match
    """

    def __init__(self,
                 downloader=None,
                 preferedformat=None,
                 requested_abr: float | None = None):
        super().__init__(downloader, preferedformat)
        self._requested_abr = requested_abr
        self._abr_cap: float | None = requested_abr
        self._lower_audio: bool = False

    def run(self, info: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
        abr = info.get('abr')
        self._lower_audio = bool(
            self._requested_abr is not None and abr and
            self._requested_abr + ROUND_ABR_TOLERANCE < abr
        )
        self._abr_cap = (
            min(self._requested_abr, round(abr, 1))
            if self._requested_abr is not None and abr
            else self._requested_abr
        )

        filename, source_ext = info['filepath'], info['ext'].lower()
        target_ext, skip_msg = resolve_mapping(source_ext, self.mapping)
        same = target_ext == source_ext

        if target_ext is None or (same and not self._lower_audio):
            self.to_screen(f'Not converting media file "{filename}"; {skip_msg}')
            return [], info

        outpath = (
            prepend_extension(filename, 'temp')
            if same
            else replace_extension(filename, target_ext, source_ext)
        )
        self.run_ffmpeg(filename, outpath, self._options(target_ext))

        if same:
            os.replace(outpath, filename)
            return [], info

        info['filepath'] = outpath
        info['format'] = info['ext'] = target_ext
        return [filename], info

    def _options(self, target_ext: str) -> Generator: #type:ignore
        yield from FFmpegPostProcessor.stream_copy_opts(False, ext=target_ext)
        if self._abr_cap is not None:
            yield from ('-b:a', f'{self._abr_cap}k')


class VideoDownloader(YtDlpBase):
    def __init__(self, download_info: DownloadInfo, id: int):
        super().__init__(download_info, id)
        self.audio_quality = download_info.audio_quality
        self.video_quality = download_info.video_quality
        self.options = {
            'format': self._create_format(),
            'ffmpeg_location': str(FFMPEG_DIR),
            'js_runtimes': {'deno': {'path': DENO_EXE}},
            'verbose': False,
            'writethumbnail': True,
            'noplaylist': not download_info.is_playlist,
            'outtmpl': self._create_download_path(),
            'progress_hooks': [self._progress_hook, self._stop_hook],
            'postprocessor_hooks': [self._stop_hook],
        }

    def _create_format(self):
        return f'bv[height<={self.video_quality}]+ba[abr<={self.audio_quality + ROUND_ABR_TOLERANCE}]/best'

    def download(self, info: dict[str, Any]) -> None:
        tok = _CURRENT_DOWNLOAD.set(self)
        try:
            with yt_dlp.YoutubeDL(self.options) as ytd: #type:ignore
                ytd.add_post_processor(
                    cast(PostProcessor, CappedVideoConvertorPP(ytd, self.format, self.audio_quality)),
                    when='post_process'
                )
                if self.format in YT_DLP_TUMBNAIL_SUPPORT:
                    ytd.add_post_processor(cast(PostProcessor, EmbedThumbnailPP(ytd)), when='post_process')

                try:
                    ytd.process_ie_result(deepcopy(info), download=True) #type:ignore
                except DownloadError as e:
                    original = e.exc_info[1] if e.exc_info else None
                    is_403 = isinstance(original, HTTPError) and original.status == 403

                    if self.is_playlist or not is_403:
                        raise
                    
                    LOGGER.warning('Task {self.id} got HTTP 403, retrying with fresh metadata')
                    ytd.download(self.url) #type:ignore
        finally:
            _CURRENT_DOWNLOAD.reset(tok)
