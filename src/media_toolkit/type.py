from pathlib import Path
from dataclasses import dataclass
from platform import system

import win32com.shell.shell as shell #type:ignore
import win32com.shell.shellcon as shellcon #type:ignore

import logging
LOGGER = logging.getLogger(__name__)

def get_downloads_folder() -> Path:
    """return absolue path of download folder"""

    match OS:
        case "Windows":
            downloads_dir = shell.SHGetKnownFolderPath(shellcon.FOLDERID_Downloads)
        case _:
            raise NotImplementedError(
                f'finding download folder on {OS} is not implemented'
            )

    return Path(downloads_dir)

def find_ffmpeg_dir(root: Path) -> Path:
    """
    returns absolute path of first found folder,
    that contains every ffmpeg tool.
    """

    for directory in (root / 'vendor' / 'ffmpeg').iterdir():
        bin = directory / 'bin'
        if bin.is_dir():
            tools = ('ffmpeg.exe', 'ffprobe.exe', 'ffplay.exe')
            if all((bin / tool).is_file() for tool in tools):
                return bin

    raise SystemError('ffmpeg dir with all tools not found')

def get_runtime_dir() -> Path:
    try:
        return Path(__compiled__.python_runtime_dir) #type:ignore
    except NameError:
        return Path(__file__).resolve().parents[2]

OS = system()

RUNTIME_DIR = get_runtime_dir()
DOWNLOAD_FOLDER = get_downloads_folder()

FFMPEG_DIR = str(find_ffmpeg_dir(RUNTIME_DIR))
DENO_EXE = str(RUNTIME_DIR / 'vendor' / 'deno' / 'bin' / 'deno.exe')

AUDIO_FORMATS = frozenset(('mp3', 'flac', 'opus', 'wav', 'm4a'))
VIDEO_FORMATS = frozenset(('mp4', 'mkv', 'webm', 'mov'))

@dataclass
class DownloadInfo:
    link: str
    widget_name: str
    format: str
    is_playlist: bool
    audio_quality: int
    video_quality: int
