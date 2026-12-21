from yt_transcript.core import Line, Transcript
from yt_transcript.formats import (
    FORMATS, merge_paragraphs, render, suggested_filename, timecode,
)


def sample(title="My Video"):
    return Transcript(
        "dQw4w9WgXcQ", "English", "en", False,
        [Line(0.0, 2.5, "Hello there."), Line(2.0, 3.0, "Second line"), Line(3725.4, 2.0, "Late one.")],
        title,
    )


def test_timecode():
    assert timecode(0) == "00:00:00"
    assert timecode(59.9) == "00:00:59"
    assert timecode(3725.4) == "01:02:05"
    assert timecode(36000) == "10:00:00"


def test_text():
    assert render(sample(), "txt") == (
        "My Video\nhttps://www.youtube.com/watch?v=dQw4w9WgXcQ\n\n"
        "[00:00:00] Hello there.\n[00:00:02] Second line\n[01:02:05] Late one.\n"
    )


def test_markdown():
    out = render(sample(), "md")
    assert out.startswith("# My Video\n")
    assert "**[01:02:05](https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=3725s)** Late one." in out


def test_srt_no_overlap():
    out = render(sample(), "srt")
    assert out.startswith("1\n00:00:00,000 --> 00:00:02,000\nHello there.\n\n2\n")
    assert "3\n01:02:05,400 --> 01:02:07,400\nLate one.\n" in out


def test_vtt():
    out = render(sample(), "vtt")
    assert out.startswith("WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nHello there.\n")


def test_merge_paragraphs():
    lines = [Line(i * 5.0, 5.0, f"word{i}" + ("." if i % 4 == 3 else "")) for i in range(16)]
    paras = merge_paragraphs(lines, target_seconds=30)
    assert [p.start for p in paras] == [0.0, 40.0]
    assert paras[0].text.endswith("word7.")
    # no punctuation at all: break at twice the target
    plain = [Line(i * 5.0, 5.0, "um") for i in range(30)]
    assert [p.start for p in merge_paragraphs(plain, 30)] == [0.0, 60.0, 120.0]
    assert " ".join(p.text for p in merge_paragraphs(plain, 30)).count("um") == 30


def test_paragraph_text_has_blank_lines():
    assert "\n\n[" not in render(sample(), "txt").split("\n\n", 1)[1]
    out = render(sample(), "txt", paragraphs=True)
    assert "[00:00:00] Hello there. Second line Late one." in out


def test_suggested_filename():
    assert suggested_filename(sample('What? A "Test": 1/2 ...'), "srt") == "What A Test 12.srt"
    assert suggested_filename(sample(""), "md") == "dQw4w9WgXcQ.md"
    assert set(FORMATS) == {"txt", "md", "srt", "vtt"}


def test_version_is_semver():
    import re

    import yt_transcript

    assert re.fullmatch(r"\d+\.\d+\.\d+", yt_transcript.__version__)
