# YouTube Transcript Extractor

A small desktop app: paste a YouTube link, get the video's transcript with
`hh:mm:ss` timecodes, then copy it or save it as a file.

- Works with captions written by the uploader and with YouTube's auto-generated ones.
- Exports plain text, Markdown (each timecode links to that moment in the video),
  SRT and WebVTT.
- Optional paragraph mode joins the short caption lines into readable paragraphs.
- Optional removal of sound cues such as `[Music]` and `(applause)`.
- Follows your system's light or dark theme, and the `A−` / `A+` buttons (or
  Ctrl and +/−) change the transcript text size.
- No API key and no account. One video at a time.

Example of the plain text output:

```
Video title
https://www.youtube.com/watch?v=VIDEO_ID

[00:00:03] first caption line
[00:00:07] second caption line
```

## Install

Download `YouTubeTranscriptExtractor-Setup-<version>.exe` from the latest entry on the
[Releases page](https://github.com/djtrustgod/YouTube-Transcript-Extractor/releases)
and run it. It installs for your Windows account (no administrator prompt), adds a
Start menu shortcut, and can be removed from **Settings > Apps**.

To upgrade, run a newer installer. It replaces the existing install in place.

Windows SmartScreen may warn about the installer because it isn't code-signed.
Choose **More info**, then **Run anyway**.

## Run it from source

You need [Python 3.10 or newer](https://www.python.org/downloads/) (the Windows
installer includes Tkinter, which the window is built on, through
[CustomTkinter](https://github.com/TomSchimansky/CustomTkinter)).

```
python -m pip install -r requirements.txt
python app.py
```

## Build the Windows installer

Run `build.bat` on Windows with [Inno Setup 6](https://jrsoftware.org/isdl.php)
installed. It creates `dist\YouTubeTranscriptExtractor-Setup-<version>.exe`.

GitHub builds the same installer for every pull request and merge. Each build
installs it, starts the app, then installs again over the top to check the upgrade.

## Versions and releases

The version is set in one place, `__version__` in `yt_transcript/__init__.py`. The
window title, the .exe details, the installer and the release tag all come from it.

To ship a new version, change that number and merge to `main`. GitHub then
publishes the installer as release `v<version>`. Merging without changing the
number publishes nothing.

## Good to know

- Transcripts come from the open-source
  [youtube-transcript-api](https://github.com/jdepoix/youtube-transcript-api)
  library, which reads the caption tracks the YouTube player uses. It is not an
  official API, so a change on YouTube's side can break it until the library is
  updated: `python -m pip install -U youtube-transcript-api`.
- A video with captions turned off has no transcript to fetch.
- YouTube sometimes blocks many requests from one network. The app tells you when
  that happens; waiting usually fixes it.

## Develop

```
python -m pip install -r requirements-dev.txt
python -m pytest
```

The code is in `yt_transcript/`: `core.py` fetches and cleans, `formats.py` renders
the export formats, `gui.py` is the window.
