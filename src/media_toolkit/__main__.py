# nuitka-project: --mode=onefile
# nuitka-project: --output-dir={MAIN_DIRECTORY}/../../build
# nuitka-project: --output-filename=media-toolkit.exe
# nuitka-project: --windows-console-mode=force
# nuitka-project: --nofollow-import-to=yt_dlp.extractor.lazy_extractors
# nuitka-project: --include-data-dir={MAIN_DIRECTORY}/frontend/css=media_toolkit/frontend/css
# nuitka-project: --include-raw-dir={MAIN_DIRECTORY}/../../vendor=vendor

import os
os.environ["YTDLP_NO_LAZY_EXTRACTORS"] = "1"

from media_toolkit.main import main

if __name__ == '__main__':
    main()
