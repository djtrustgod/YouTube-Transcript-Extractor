"""YouTube Transcript Extractor: fetch a video's transcript and export it with timecodes."""

# The one place the version is set. The window title, the .exe details, the
# installer and the GitHub release tag all read it from here.
__version__ = "1.0.0"

from .core import (  # noqa: E402
    Line,
    Transcript,
    TranscriptError,
    LanguageOption,
    extract_video_id,
    fetch_transcript,
    list_languages,
)
from .formats import FORMATS, render

__all__ = [
    "__version__",
    "Line",
    "Transcript",
    "TranscriptError",
    "LanguageOption",
    "extract_video_id",
    "fetch_transcript",
    "list_languages",
    "FORMATS",
    "render",
]
