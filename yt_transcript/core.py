"""Fetch and clean YouTube transcripts.

Transcripts come from the unofficial ``youtube-transcript-api`` library, which reads
the same caption tracks the YouTube player shows. No API key is needed.
"""

from __future__ import annotations

import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

_VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_PATH_PREFIXES = ("embed", "shorts", "live", "v", "e")
_SOUND_TAG = re.compile(r"\[[^\[\]]{1,40}\]|\([^()]{1,40}\)|♪+")
_SPACES = re.compile(r"\s+")


class TranscriptError(Exception):
    """A problem worth showing to the user as-is."""


@dataclass(frozen=True)
class Line:
    start: float  # seconds from the start of the video
    duration: float
    text: str

    @property
    def end(self) -> float:
        return self.start + self.duration


@dataclass(frozen=True)
class LanguageOption:
    code: str
    name: str
    is_generated: bool

    @property
    def label(self) -> str:
        return f"{self.name} (auto-generated)" if self.is_generated else self.name


@dataclass
class Transcript:
    video_id: str
    language: str
    language_code: str
    is_generated: bool
    lines: list[Line] = field(default_factory=list)
    title: str = ""
    raw_lines: list[Line] = field(default_factory=list)  # before clean-up
    languages: list[LanguageOption] = field(default_factory=list)  # all the video offers

    @property
    def url(self) -> str:
        return f"https://www.youtube.com/watch?v={self.video_id}"


def extract_video_id(url_or_id: str) -> str:
    """Return the 11-character video id from any common YouTube URL, or a bare id."""
    text = (url_or_id or "").strip()
    if not text:
        raise TranscriptError("Paste a YouTube link first.")
    if _VIDEO_ID.match(text):
        return text

    parsed = urllib.parse.urlparse(text if "://" in text else "https://" + text)
    host = (parsed.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    parts = [p for p in parsed.path.split("/") if p]

    candidate = None
    if host == "youtu.be":
        candidate = parts[0] if parts else None
    elif host in ("youtube.com", "m.youtube.com", "music.youtube.com", "youtube-nocookie.com"):
        query = urllib.parse.parse_qs(parsed.query)
        if "v" in query:
            candidate = query["v"][0]
        elif len(parts) >= 2 and parts[0] in _PATH_PREFIXES:
            candidate = parts[1]

    if candidate and _VIDEO_ID.match(candidate):
        return candidate
    raise TranscriptError("That doesn't look like a YouTube video link.")


def clean_lines(lines: list[Line], remove_sound_tags: bool = True) -> list[Line]:
    """Tidy caption text: decode entities, collapse whitespace, drop empty and repeated lines.

    With ``remove_sound_tags``, short bracketed cues such as ``[Music]`` or ``(applause)``
    are stripped.
    """
    cleaned: list[Line] = []
    for line in lines:
        text = html.unescape(line.text).replace("\u200b", "")
        if remove_sound_tags:
            text = _SOUND_TAG.sub(" ", text)
        text = _SPACES.sub(" ", text).strip()
        if not text:
            continue
        if cleaned and cleaned[-1].text == text:
            continue
        cleaned.append(Line(line.start, line.duration, text))
    return cleaned


def _api():
    from youtube_transcript_api import YouTubeTranscriptApi

    return YouTubeTranscriptApi()


def _friendly(exc: Exception) -> TranscriptError:
    import youtube_transcript_api as yta

    messages = [
        (yta.TranscriptsDisabled, "This video has no transcript (captions are turned off)."),
        (yta.NoTranscriptFound, "No transcript was found in that language."),
        (yta.AgeRestricted, "This video is age-restricted, so its transcript can't be fetched."),
        (yta.VideoUnavailable, "This video is unavailable (private, deleted, or the link is wrong)."),
        (yta.VideoUnplayable, "YouTube won't play this video here, so no transcript is available."),
        (yta.InvalidVideoId, "That doesn't look like a YouTube video link."),
        (yta.RequestBlocked, "YouTube is blocking requests from this network right now. "
                             "Wait a while and try again."),
        (yta.PoTokenRequired, "YouTube asked for extra verification for this video. Try again later."),
        (yta.YouTubeRequestFailed, "YouTube didn't answer properly. Check your connection and try again."),
    ]
    for kind, message in messages:  # IpBlocked is a RequestBlocked
        if isinstance(exc, kind):
            return TranscriptError(message)
    if isinstance(exc, yta.YouTubeTranscriptApiException):
        return TranscriptError("Couldn't get the transcript: " + (str(exc).strip().splitlines() or ["unknown error"])[0])
    if isinstance(exc, OSError) or type(exc).__module__.startswith(("requests", "urllib3")):
        return TranscriptError("Couldn't reach YouTube. Check your internet connection.")
    return TranscriptError(f"Something went wrong: {exc}")


def list_languages(url_or_id: str) -> list[LanguageOption]:
    """Languages a video has transcripts in. Human-written ones come first."""
    video_id = extract_video_id(url_or_id)
    try:
        options = [
            LanguageOption(t.language_code, t.language, bool(t.is_generated))
            for t in _api().list(video_id)
        ]
    except TranscriptError:
        raise
    except Exception as exc:  # noqa: BLE001 - every failure becomes a readable message
        raise _friendly(exc) from exc
    return sorted(options, key=lambda o: o.is_generated)


def fetch_title(video_id: str, timeout: float = 8.0) -> str:
    """Best-effort video title via YouTube's public oEmbed endpoint. Empty on failure."""
    query = urllib.parse.urlencode(
        {"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"}
    )
    try:
        with urllib.request.urlopen(
            "https://www.youtube.com/oembed?" + query, timeout=timeout
        ) as response:
            return str(json.load(response).get("title", "")).strip()
    except (OSError, ValueError):
        return ""


def fetch_transcript(
    url_or_id: str,
    language_code: str | None = None,
    remove_sound_tags: bool = True,
    with_title: bool = True,
) -> Transcript:
    """Fetch one video's transcript.

    Without ``language_code`` the choice is: English written by a person, then
    auto-generated English, then whatever the video offers first.
    """
    video_id = extract_video_id(url_or_id)
    try:
        available = list(_api().list(video_id))
        if not available:
            raise TranscriptError("This video has no transcript.")
        if language_code:
            matches = [t for t in available if t.language_code == language_code]
            if not matches:
                raise TranscriptError("No transcript was found in that language.")
            # a person's transcript beats an auto-generated one in the same language
            chosen = sorted(matches, key=lambda t: bool(t.is_generated))[0]
        else:
            chosen = min(
                available,
                key=lambda t: (not t.language_code.startswith("en"), bool(t.is_generated)),
            )
        fetched = chosen.fetch()
    except TranscriptError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise _friendly(exc) from exc

    raw_lines = [Line(float(s.start), float(s.duration), s.text) for s in fetched]
    lines = clean_lines(raw_lines, remove_sound_tags=remove_sound_tags)
    if not lines:
        raise TranscriptError("The transcript for this video is empty.")
    return Transcript(
        video_id=video_id,
        language=chosen.language,
        language_code=chosen.language_code,
        is_generated=bool(chosen.is_generated),
        lines=lines,
        title=fetch_title(video_id) if with_title else "",
        raw_lines=raw_lines,
        languages=sorted(
            (LanguageOption(t.language_code, t.language, bool(t.is_generated)) for t in available),
            key=lambda o: o.is_generated,
        ),
    )
