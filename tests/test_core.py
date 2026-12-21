from types import SimpleNamespace

import pytest

from yt_transcript import core
from yt_transcript.core import Line, TranscriptError, clean_lines, extract_video_id

VID = "dQw4w9WgXcQ"


@pytest.mark.parametrize(
    "url",
    [
        VID,
        f"https://www.youtube.com/watch?v={VID}",
        f"https://www.youtube.com/watch?feature=share&v={VID}&t=42s",
        f"http://youtube.com/watch?v={VID}&list=PL123",
        f"https://m.youtube.com/watch?v={VID}",
        f"https://music.youtube.com/watch?v={VID}",
        f"https://youtu.be/{VID}?si=abc",
        f"youtu.be/{VID}",
        f"https://www.youtube.com/shorts/{VID}",
        f"https://www.youtube.com/embed/{VID}?start=3",
        f"https://www.youtube.com/live/{VID}",
        f"https://www.youtube-nocookie.com/embed/{VID}",
        f"  https://www.youtube.com/watch?v={VID}  ",
    ],
)
def test_extract_video_id(url):
    assert extract_video_id(url) == VID


@pytest.mark.parametrize(
    "url",
    ["", "   ", "hello", "https://example.com/watch?v=" + VID,
     "https://www.youtube.com/playlist?list=PL123", "https://www.youtube.com/watch?v=short"],
)
def test_extract_video_id_rejects(url):
    with pytest.raises(TranscriptError):
        extract_video_id(url)


def test_clean_lines():
    raw = [
        Line(0, 2, "[Music]"),
        Line(2, 2, "hello &amp; welcome\nback"),
        Line(4, 2, "hello & welcome back"),
        Line(6, 2, "  (applause)  thanks ♪♪ "),
        Line(8, 2, "I said [quietly] no"),
    ]
    assert [l.text for l in clean_lines(raw)] == [
        "hello & welcome back", "thanks", "I said no",
    ]
    kept = clean_lines(raw, remove_sound_tags=False)
    assert kept[0].text == "[Music]"
    assert kept[1].start == 2


class FakeTrack:
    def __init__(self, code, name, generated, snippets=None):
        self.language_code, self.language, self.is_generated = code, name, generated
        self._snippets = snippets or [SimpleNamespace(start=1.5, duration=2.0, text=f"{code} text")]

    def fetch(self):
        return self._snippets


def fake_api(monkeypatch, tracks):
    monkeypatch.setattr(core, "_api", lambda: SimpleNamespace(list=lambda vid: tracks))


def test_fetch_prefers_manual_english(monkeypatch):
    fake_api(monkeypatch, [
        FakeTrack("de", "German", False),
        FakeTrack("en", "English", True),
        FakeTrack("en", "English", False),
    ])
    t = core.fetch_transcript(VID, with_title=False)
    assert (t.language_code, t.is_generated, t.video_id) == ("en", False, VID)
    assert t.lines == [Line(1.5, 2.0, "en text")]
    assert [o.code for o in t.languages] == ["de", "en", "en"]


def test_fetch_falls_back_and_honours_choice(monkeypatch):
    fake_api(monkeypatch, [FakeTrack("de", "German", False), FakeTrack("fr", "French", True)])
    assert core.fetch_transcript(VID, with_title=False).language_code == "de"
    assert core.fetch_transcript(VID, "fr", with_title=False).language_code == "fr"
    with pytest.raises(TranscriptError):
        core.fetch_transcript(VID, "ja", with_title=False)


def test_list_languages_manual_first(monkeypatch):
    fake_api(monkeypatch, [FakeTrack("en", "English", True), FakeTrack("es", "Spanish", False)])
    options = core.list_languages(VID)
    assert [o.code for o in options] == ["es", "en"]
    assert options[1].label == "English (auto-generated)"


def test_library_errors_become_readable(monkeypatch):
    import youtube_transcript_api as yta

    def boom(vid):
        raise yta.TranscriptsDisabled(vid)

    monkeypatch.setattr(core, "_api", lambda: SimpleNamespace(list=boom))
    with pytest.raises(TranscriptError, match="captions are turned off"):
        core.fetch_transcript(VID, with_title=False)

    def offline(vid):
        raise ConnectionError("no route")

    monkeypatch.setattr(core, "_api", lambda: SimpleNamespace(list=offline))
    with pytest.raises(TranscriptError, match="internet connection"):
        core.list_languages(VID)


def test_empty_after_cleaning(monkeypatch):
    fake_api(monkeypatch, [FakeTrack("en", "English", True,
                                     [SimpleNamespace(start=0, duration=1, text="[Music]")])])
    with pytest.raises(TranscriptError, match="empty"):
        core.fetch_transcript(VID, with_title=False)
