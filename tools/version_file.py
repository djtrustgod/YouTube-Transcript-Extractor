"""Write the Windows version details that PyInstaller embeds in the .exe.

Usage: python tools/version_file.py build/version_info.txt
"""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from yt_transcript import __version__  # noqa: E402

TEMPLATE = """\
VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=0x3f, flags=0x0,
                    OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'djtrustgod'),
      StringStruct('FileDescription', 'YouTube Transcript Extractor'),
      StringStruct('FileVersion', '{version}'),
      StringStruct('InternalName', 'YouTubeTranscriptExtractor'),
      StringStruct('OriginalFilename', 'YouTubeTranscriptExtractor.exe'),
      StringStruct('ProductName', 'YouTube Transcript Extractor'),
      StringStruct('ProductVersion', '{version}'),
    ])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])]),
  ]
)
"""


def main() -> None:
    parts = [int(p) for p in __version__.split(".")]
    numbers = tuple((parts + [0, 0, 0, 0])[:4])
    target = pathlib.Path(sys.argv[1])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(TEMPLATE.format(numbers=numbers, version=__version__), encoding="utf-8")
    print(__version__)


if __name__ == "__main__":
    main()
