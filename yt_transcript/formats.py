"""Turn a Transcript into text: timecoded plain text, Markdown, SRT or WebVTT."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

from .core import Line, Transcript

_SENTENCE_END = re.compile(r"[.!?…][\"')\]]?$")
_UNSAFE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def timecode(seconds: float) -> str:
    """hh:mm:ss"""
    total = max(0, int(seconds))
    return f"{total // 3600:02d}:{total % 3600 // 60:02d}:{total % 60:02d}"


def _precise(seconds: float, separator: str) -> str:
    millis = max(0, round(seconds * 1000))
    return f"{timecode(millis // 1000)}{separator}{millis % 1000:03d}"


def merge_paragraphs(lines: list[Line], target_seconds: float = 30.0) -> list[Line]:
    """Join caption lines into paragraphs of roughly ``target_seconds``.

    A paragraph ends at the first sentence end after the target, or at twice the
    target when the captions have no punctuation (common for auto-generated ones).
    """
    paragraphs: list[Line] = []
    group: list[Line] = []
    for line in lines:
        group.append(line)
        elapsed = line.end - group[0].start
        if (elapsed >= target_seconds and _SENTENCE_END.search(line.text)) or (
            elapsed >= target_seconds * 2
        ):
            paragraphs.append(_join(group))
            group = []
    if group:
        paragraphs.append(_join(group))
    return paragraphs


def _join(group: list[Line]) -> Line:
    return Line(group[0].start, group[-1].end - group[0].start, " ".join(l.text for l in group))


def _body(transcript: Transcript, paragraphs: bool) -> list[Line]:
    return merge_paragraphs(transcript.lines) if paragraphs else transcript.lines


def to_text(transcript: Transcript, paragraphs: bool = False) -> str:
    head = []
    if transcript.title:
        head.append(transcript.title)
    head.append(transcript.url)
    separator = "\n\n" if paragraphs else "\n"
    body = separator.join(
        f"[{timecode(l.start)}] {l.text}" for l in _body(transcript, paragraphs)
    )
    return "\n".join(head) + "\n\n" + body + "\n"


def to_markdown(transcript: Transcript, paragraphs: bool = False) -> str:
    kind = "auto-generated" if transcript.is_generated else "captions"
    out = [
        f"# {transcript.title or 'YouTube transcript'}",
        "",
        f"Source: <{transcript.url}>  ",
        f"Language: {transcript.language} ({kind})",
        "",
    ]
    for line in _body(transcript, paragraphs):
        link = f"{transcript.url}&t={int(line.start)}s"
        out.append(f"**[{timecode(line.start)}]({link})** {line.text}")
        out.append("")
    return "\n".join(out).rstrip("\n") + "\n"


def _cue_ends(lines: list[Line]) -> list[float]:
    """Cue end times, trimmed so a cue never overlaps the next one."""
    ends = []
    for i, line in enumerate(lines):
        end = line.end
        if i + 1 < len(lines):
            end = min(end, lines[i + 1].start)
        ends.append(max(end, line.start + 0.001))
    return ends


def to_srt(transcript: Transcript, paragraphs: bool = False) -> str:
    lines = transcript.lines  # subtitle files always keep one caption per cue
    blocks = [
        f"{i}\n{_precise(l.start, ',')} --> {_precise(end, ',')}\n{l.text}\n"
        for i, (l, end) in enumerate(zip(lines, _cue_ends(lines)), start=1)
    ]
    return "\n".join(blocks)


def to_vtt(transcript: Transcript, paragraphs: bool = False) -> str:
    lines = transcript.lines
    blocks = [
        f"{_precise(l.start, '.')} --> {_precise(end, '.')}\n{l.text}\n"
        for l, end in zip(lines, _cue_ends(lines))
    ]
    return "WEBVTT\n\n" + "\n".join(blocks)


@dataclass(frozen=True)
class Format:
    key: str
    label: str
    extension: str
    render: Callable[[Transcript, bool], str]
    supports_paragraphs: bool


FORMATS: dict[str, Format] = {
    f.key: f
    for f in (
        Format("txt", "Plain text (.txt)", ".txt", to_text, True),
        Format("md", "Markdown (.md)", ".md", to_markdown, True),
        Format("srt", "SubRip subtitles (.srt)", ".srt", to_srt, False),
        Format("vtt", "WebVTT subtitles (.vtt)", ".vtt", to_vtt, False),
    )
}


def render(transcript: Transcript, format_key: str = "txt", paragraphs: bool = False) -> str:
    return FORMATS[format_key].render(transcript, paragraphs)


def suggested_filename(transcript: Transcript, format_key: str = "txt") -> str:
    """A filename that is safe on Windows, from the video title or id."""
    name = _UNSAFE.sub("", transcript.title).strip(" .")[:100].strip(" .")
    return (name or transcript.video_id) + FORMATS[format_key].extension
