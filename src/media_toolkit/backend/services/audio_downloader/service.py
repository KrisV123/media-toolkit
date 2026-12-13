import yt_dlp #type:ignore
from yt_dlp.postprocessor.ffmpeg import ( #type:ignore
    FFmpegExtractAudioPP, resolve_mapping, ACODECS
)
from yt_dlp.postprocessor.embedthumbnail import EmbedThumbnailPP #type:ignore
from yt_dlp.postprocessor.common import PostProcessor #type:ignore
from yt_dlp.utils import ( #type:ignore
    prepend_extension, replace_extension, float_or_none,
    PostProcessingError, DownloadError
)
from yt_dlp.networking.exceptions import HTTPError #type:ignore

import os
import time
import math
from typing import Any, cast
from collections.abc import Callable
from copy import deepcopy

from media_toolkit.type import DownloadInfo, FFMPEG_DIR, DENO_EXE
from media_toolkit.backend.services.yt_dlp_base import YtDlpBase
from media_toolkit.backend.services.type import ROUND_ABR_TOLERANCE, YT_DLP_TUMBNAIL_SUPPORT
from media_toolkit.backend.yt_dlp_patch import _CURRENT_DOWNLOAD

import logging
LOGGER = logging.getLogger(__name__)

_ACODECS = cast(dict[str, tuple[str, str | None, tuple[str, ...]]], ACODECS)
_RESTRICT_TO = cast(Callable, getattr(PostProcessor, '_restrict_to'))

class CappedExtractAudioPP(FFmpegExtractAudioPP):
    """
    Audio extractor with a bitrate cap.

    The output bitrate is limited to min(requested ABR, source ABR).

    If source ABR is unavailable, re-encoding is forced to avoid
    silently preserving audio that may exceed the requested limit.
    """

    _ABR_ENCODERS = frozenset({
        'aac',
        'libfdk_aac',
        'libmp3lame',
        'libopus',
        'libvorbis',
    })

    def __init__(self,
                 downloader: Any = None,
                 preferredcodec: str | None = None,
                 preferredquality: str | None = None,
                 nopostoverwrites: bool = False):
        super().__init__(
            downloader, preferredcodec, preferredquality, nopostoverwrites
        )

        self._requested_abr: float | None = self._preferredquality

        if self._requested_abr is not None and self._requested_abr <= 10:
            raise ValueError(
                'CappedExtractAudioPP requires preferredquality '
                'to be a bitrate in kb/s greater than 10.'
            )

        self._abr_cap: float | None = self._requested_abr
        self._lower_audio: bool = False

    def _update_quality(self, information: dict[str, Any]) -> None:
        abr = float_or_none(information.get('abr'))

        if abr is not None and (not math.isfinite(abr) or abr <= 0):
            abr = None

        self._abr_cap = (
            min(self._requested_abr, round(abr, 1))
            if self._requested_abr is not None and abr is not None
            else self._requested_abr
        )

        self._preferredquality = self._abr_cap

        self._lower_audio = (
            self._requested_abr is not None
            and (
                abr is None
                or round(abr, 1) > self._requested_abr + ROUND_ABR_TOLERANCE
            )
        )

    def _encoder_for_cap(self,
                         filecodec: str,
                         target_format: str) -> tuple[str, str]:
        if target_format == 'best':
            format_key = filecodec

            try:
                _, encoder, _ = _ACODECS[format_key]
            except KeyError:
                format_key = 'mp3'
            else:
                if encoder not in self._ABR_ENCODERS:
                    format_key = 'mp3'
        else:
            format_key = target_format

        try:
            extension, encoder, _ = _ACODECS[format_key]
        except KeyError as err:
            raise PostProcessingError(
                f'No encoder mapping for target format {format_key!r}'
            ) from err

        if encoder not in self._ABR_ENCODERS:
            raise PostProcessingError(
                f'Cannot enforce audio bitrate cap with target format '
                f'{target_format!r} (encoder {encoder!r} does not '
                f'support the required bitrate control)'
            )

        return extension, encoder

    @_RESTRICT_TO(images=False)
    def run(
        self,
        information: dict[str, Any],
    ) -> tuple[list[str], dict[str, Any]]:

        self._update_quality(information)

        orig_path = path = information['filepath']

        target_format, skip_msg = resolve_mapping(
            information['ext'],
            self.mapping,
        )

        if target_format is None and self._lower_audio:
            target_format, skip_msg = 'best', None
        if (target_format == 'best'
            and information['ext'] in self.COMMON_AUDIO_EXTS
            and not self._lower_audio):
            target_format, skip_msg = (
                None,
                'the file is already in a common audio format',
            )
        if not target_format:
            self.to_screen(
                f'Not converting audio {orig_path}; {skip_msg}'
            )
            return [], information

        filecodec = self.get_audio_codec(path)
        if filecodec is None:
            raise PostProcessingError(
                'WARNING: unable to obtain file audio codec with ffprobe'
            )

        acodec: str | None
        more_opts: tuple[str, ...] | list[str]

        if filecodec == 'aac' and target_format in ('m4a', 'best'):
            extension, _, more_opts = _ACODECS['m4a']
            acodec = 'copy'
        elif target_format == 'best' or target_format == filecodec:
            try:
                extension, _, more_opts = _ACODECS[cast(str, filecodec)]
                acodec = 'copy'
            except KeyError:
                extension, acodec, more_opts = _ACODECS['mp3']
        else:
            extension, acodec, more_opts = _ACODECS[target_format]

        # modification
        if self._lower_audio and acodec == 'copy':
            extension, acodec = self._encoder_for_cap(
                cast(str, filecodec),
                target_format,
            )
            more_opts = []
        if acodec == 'aac' and cast(dict, self._features).get('fdk'):
            acodec, more_opts = 'libfdk_aac', []

        more_opts = list(more_opts)

        if acodec != 'copy':
            more_opts = self._quality_args(acodec)

        temp_path = new_path = replace_extension(
            path,
            extension,
            information['ext'],
        )

        if new_path == path:
            if acodec == 'copy':
                self.to_screen(
                    f'Not converting audio {orig_path}; '
                    f'file is already in target format {target_format}'
                )
                return [], information

            orig_path = prepend_extension(path, 'orig')
            temp_path = prepend_extension(path, 'temp')

        if (self._nopostoverwrites
            and os.path.exists(new_path)
            and os.path.exists(orig_path)):
            self.to_screen(f'Post-process file {new_path} exists, skipping')
            return [], information

        self.to_screen(f'Destination: {new_path}')
        self.run_ffmpeg(
            path,
            temp_path,
            acodec,
            more_opts,
        )

        os.replace(path, orig_path)
        os.replace(temp_path, new_path)

        information['filepath'], information['ext'] = new_path, extension

        if information.get('filetime') is not None:
            self.try_utime(
                new_path,
                time.time(),
                information['filetime'],
                errnote='Cannot update utime of audio file',
            )

        return [orig_path], information


class AudioDownloader(YtDlpBase):
    def __init__(self, download_info: DownloadInfo, id: int):
        super().__init__(download_info, id)
        self.audio_quality = download_info.audio_quality

        self.options: dict[str, Any] = {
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

    def _create_format(self) -> str:
        """create format param to options"""

        return f'ba[abr<={self.audio_quality + ROUND_ABR_TOLERANCE}]/ba/best'

    def download(self, info: dict[str, Any]) -> None:
        """download audio from url with current settings"""

        tok = _CURRENT_DOWNLOAD.set(self)
        try:
            with yt_dlp.YoutubeDL(self.options) as ytd: #type:ignore
                ytd.add_post_processor(
                    cast(
                        PostProcessor,
                        CappedExtractAudioPP(
                            ytd,
                            preferredcodec=self.format,
                            preferredquality=str(self.audio_quality),
                        )
                    ),
                    when='post_process',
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
                    ytd.download([self.url]) #type:ignore
        finally:
            _CURRENT_DOWNLOAD.reset(tok)
