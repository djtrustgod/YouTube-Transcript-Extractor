"""The desktop window: paste a link, preview the transcript, copy or save it.

Built with CustomTkinter, so it follows the operating system's light or dark theme.
"""

from __future__ import annotations

import dataclasses
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk

from . import __version__
from .core import Transcript, TranscriptError, clean_lines, fetch_transcript
from .formats import FORMATS, render, suggested_filename

APP_NAME = "YouTube Transcript Extractor"
AUTO = "Auto (English if available)"
UI_SIZE = 15
TEXT_SIZE = 15
TEXT_SIZES = (11, 28)  # smallest and largest preview text
PAD = 16


def _mono_family(root: tk.Misc) -> str:
    import tkinter.font as tkfont

    installed = set(tkfont.families(root))
    for family in ("Cascadia Mono", "Consolas", "Menlo", "DejaVu Sans Mono"):
        if family in installed:
            return family
    return "Courier"


class App(ctk.CTkFrame):
    def __init__(self, root: ctk.CTk, fetcher=fetch_transcript):
        super().__init__(root, fg_color="transparent")
        self.root = root
        self.fetcher = fetcher
        self.transcript: Transcript | None = None
        self.language_codes: dict[str, str | None] = {AUTO: None}
        self.results: queue.Queue = queue.Queue()
        self.request_id = 0
        self.busy = False

        self.ui_font = ctk.CTkFont(size=UI_SIZE)
        self.bold_font = ctk.CTkFont(size=UI_SIZE, weight="bold")
        self.text_font = ctk.CTkFont(family=_mono_family(root), size=TEXT_SIZE)

        root.title(f"{APP_NAME} v{__version__}")
        root.geometry("1040x720")
        root.minsize(820, 480)
        self.pack(fill="both", expand=True, padx=PAD, pady=PAD)
        self._build()
        self.after(100, self._poll)

    # ---- layout -------------------------------------------------------------

    def _build(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        font = self.ui_font

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(0, weight=1)
        self.url = tk.StringVar()
        self.url_entry = ctk.CTkEntry(
            top, textvariable=self.url, font=font, height=38,
            placeholder_text="Paste a YouTube link",
        )
        self.url_entry.grid(row=0, column=0, sticky="ew")
        self.url_entry.bind("<Return>", lambda e: self.fetch())
        self.url_entry.focus_set()
        self.paste_button = ctk.CTkButton(
            top, text="Paste", command=self.paste, font=font, height=38, width=80,
            fg_color="transparent", border_width=1, text_color=("gray10", "gray90"),
            hover_color=("gray85", "gray25"),
        )
        self.paste_button.grid(row=0, column=1, padx=(8, 0))
        self.fetch_button = ctk.CTkButton(
            top, text="Get transcript", command=self.fetch, font=self.bold_font,
            height=38, width=150,
        )
        self.fetch_button.grid(row=0, column=2, padx=(8, 0))

        options = ctk.CTkFrame(self, fg_color="transparent")
        options.grid(row=1, column=0, sticky="ew", pady=12)
        ctk.CTkLabel(options, text="Language", font=font).pack(side="left")
        self.language = tk.StringVar(value=AUTO)
        self.language_box = ctk.CTkOptionMenu(
            options, variable=self.language, values=[AUTO], font=font, dropdown_font=font,
            width=250, height=34, dynamic_resizing=False,
            command=lambda _value: self._language_changed(),
        )
        self.language_box.pack(side="left", padx=(8, 20))

        ctk.CTkLabel(options, text="Format", font=font).pack(side="left")
        self.format_labels = {f.label: f.key for f in FORMATS.values()}
        self.format = tk.StringVar(value=FORMATS["txt"].label)
        self.format_box = ctk.CTkOptionMenu(
            options, variable=self.format, values=list(self.format_labels), font=font,
            dropdown_font=font, width=220, height=34, dynamic_resizing=False,
            command=lambda _value: self.refresh(),
        )
        self.format_box.pack(side="left", padx=(8, 20))

        self.paragraphs = tk.BooleanVar(value=False)
        self.paragraphs_check = ctk.CTkCheckBox(
            options, text="Paragraphs", variable=self.paragraphs, command=self.refresh,
            font=font, width=0,
        )
        self.paragraphs_check.pack(side="left", padx=(0, 16))
        self.remove_tags = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            options, text="Remove [Music] tags", variable=self.remove_tags,
            command=self.refresh, font=font, width=0,
        ).pack(side="left")

        self.preview = ctk.CTkTextbox(
            self, wrap="word", font=self.text_font, state="disabled",
            border_width=1, corner_radius=8,
        )
        self.preview.grid(row=2, column=0, sticky="nsew")

        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        bottom.columnconfigure(0, weight=1)
        self.status = tk.StringVar(value="Paste a YouTube link and press Get transcript.")
        self.status_label = ctk.CTkLabel(bottom, textvariable=self.status, anchor="w", font=font)
        self.status_label.grid(row=0, column=0, sticky="ew")
        self.status_label.bind(
            "<Configure>",
            lambda e: self.status_label.configure(wraplength=max(200, e.width - 8)),
        )

        quiet = dict(
            font=font, height=36, fg_color="transparent", border_width=1,
            text_color=("gray10", "gray90"), hover_color=("gray85", "gray25"),
        )
        self.smaller_button = ctk.CTkButton(
            bottom, text="A−", width=44, command=lambda: self.resize_text(-1), **quiet
        )
        self.smaller_button.grid(row=0, column=1, padx=(8, 0))
        self.larger_button = ctk.CTkButton(
            bottom, text="A+", width=44, command=lambda: self.resize_text(1), **quiet
        )
        self.larger_button.grid(row=0, column=2, padx=(4, 12))
        self.copy_button = ctk.CTkButton(
            bottom, text="Copy", command=self.copy, state="disabled", width=100, **quiet
        )
        self.copy_button.grid(row=0, column=3)
        self.save_button = ctk.CTkButton(
            bottom, text="Save as…", command=self.save, state="disabled",
            font=self.bold_font, height=36, width=120,
        )
        self.save_button.grid(row=0, column=4, padx=(8, 0))

        self.root.bind("<Control-plus>", lambda e: self.resize_text(1))
        self.root.bind("<Control-equal>", lambda e: self.resize_text(1))
        self.root.bind("<Control-minus>", lambda e: self.resize_text(-1))

    def resize_text(self, step: int) -> None:
        low, high = TEXT_SIZES
        size = min(high, max(low, int(self.text_font.cget("size")) + step))
        self.text_font.configure(size=size)

    # ---- fetching -----------------------------------------------------------

    def paste(self) -> None:
        try:
            self.url.set(self.root.clipboard_get().strip())
        except tk.TclError:
            self.status.set("The clipboard has no text in it.")

    def fetch(self, language_code: str | None = None) -> None:
        if self.busy:
            return
        url = self.url.get().strip()
        self.request_id += 1
        self._set_busy(True)
        self.status.set("Getting transcript…")
        threading.Thread(
            target=self._work, args=(self.request_id, url, language_code), daemon=True
        ).start()

    def _work(self, request_id: int, url: str, language_code: str | None) -> None:
        try:
            result = self.fetcher(url, language_code, remove_sound_tags=False)
        except TranscriptError as exc:
            result = exc
        except Exception as exc:  # noqa: BLE001 - never let the worker die silently
            result = TranscriptError(f"Something went wrong: {exc}")
        self.results.put((request_id, result))

    def _poll(self) -> None:
        try:
            while True:
                request_id, result = self.results.get_nowait()
                if request_id == self.request_id:
                    self._finished(result)
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _finished(self, result) -> None:
        self._set_busy(False)
        if isinstance(result, TranscriptError):
            self.status.set(str(result))
            if self.transcript is not None:  # keep the language picker honest
                self.language.set(self._label_for(self.transcript))
            return
        self.transcript = result
        self.language_codes = {AUTO: None}
        for option in result.languages:
            self.language_codes.setdefault(option.label, option.code)
        self.language_box.configure(values=list(self.language_codes))
        self.language.set(self._label_for(result))
        self.refresh()

    @staticmethod
    def _label_for(transcript: Transcript) -> str:
        for option in transcript.languages:
            if (option.code, option.is_generated) == (
                transcript.language_code, transcript.is_generated
            ):
                return option.label
        return AUTO

    def _language_changed(self) -> None:
        if self.transcript is None:
            return
        code = self.language_codes.get(self.language.get())
        if code != self.transcript.language_code:
            self.fetch(code)

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        state = "disabled" if busy else "normal"
        self.fetch_button.configure(state=state, text="Working…" if busy else "Get transcript")
        self.language_box.configure(state=state)

    # ---- output -------------------------------------------------------------

    def format_key(self) -> str:
        return self.format_labels[self.format.get()]

    def shown(self) -> Transcript:
        """The fetched transcript with the current clean-up choice applied."""
        lines = clean_lines(self.transcript.raw_lines, remove_sound_tags=self.remove_tags.get())
        return dataclasses.replace(self.transcript, lines=lines)

    def output(self) -> str:
        if self.transcript is None:
            return ""
        return render(self.shown(), self.format_key(), self.paragraphs.get())

    def refresh(self) -> None:
        fmt = FORMATS[self.format_key()]
        self.paragraphs_check.configure(state="normal" if fmt.supports_paragraphs else "disabled")
        if self.transcript is None:
            return
        text = self.output()
        self.preview.configure(state="normal")
        self.preview.delete("1.0", "end")
        self.preview.insert("1.0", text)
        self.preview.configure(state="disabled")
        for button in (self.copy_button, self.save_button):
            button.configure(state="normal")
        t = self.shown()
        kind = "auto-generated" if t.is_generated else "captions"
        name = t.title or t.video_id
        self.status.set(f"{name} · {t.language} ({kind}) · {len(t.lines)} lines")

    def copy(self) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(self.output())
        self.status.set("Copied to the clipboard.")

    def save(self) -> None:
        if self.transcript is None:
            return
        fmt = FORMATS[self.format_key()]
        path = filedialog.asksaveasfilename(
            parent=self.root,
            defaultextension=fmt.extension,
            initialfile=suggested_filename(self.transcript, fmt.key),
            filetypes=[(fmt.label, "*" + fmt.extension), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(self.output())
        except OSError as exc:
            messagebox.showerror("Couldn't save the file", str(exc), parent=self.root)
            return
        self.status.set(f"Saved to {path}")


def main(argv: list[str] | None = None) -> int:
    """Open the window. ``--self-test`` builds it, draws it once and exits (for CI)."""
    import sys

    args = sys.argv[1:] if argv is None else argv
    ctk.set_appearance_mode("system")  # follow the OS light or dark theme
    ctk.set_default_color_theme("blue")
    root = ctk.CTk()
    App(root)
    if "--self-test" in args:
        root.update()
        root.destroy()
        return 0
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
