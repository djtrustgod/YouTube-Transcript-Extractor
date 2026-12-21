"""The desktop window: paste a link, preview the transcript, copy or save it."""

from __future__ import annotations

import dataclasses
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .core import Transcript, TranscriptError, clean_lines, fetch_transcript
from .formats import FORMATS, render, suggested_filename

AUTO = "Auto (English if available)"


class App(ttk.Frame):
    def __init__(self, root: tk.Tk, fetcher=fetch_transcript):
        super().__init__(root, padding=12)
        self.root = root
        self.fetcher = fetcher
        self.transcript: Transcript | None = None
        self.language_codes: dict[str, str | None] = {AUTO: None}
        self.results: queue.Queue = queue.Queue()
        self.request_id = 0
        self.busy = False

        root.title("YouTube Transcript Extractor")
        root.geometry("940x640")
        root.minsize(640, 420)
        self.pack(fill="both", expand=True)
        self._build()
        self.after(100, self._poll)

    # ---- layout -------------------------------------------------------------

    def _build(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        top = ttk.Frame(self)
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(1, weight=1)
        ttk.Label(top, text="YouTube link").grid(row=0, column=0, padx=(0, 8))
        self.url = tk.StringVar()
        self.url_entry = ttk.Entry(top, textvariable=self.url)
        self.url_entry.grid(row=0, column=1, sticky="ew")
        self.url_entry.bind("<Return>", lambda e: self.fetch())
        self.url_entry.focus_set()
        self.paste_button = ttk.Button(top, text="Paste", command=self.paste)
        self.paste_button.grid(row=0, column=2, padx=(8, 0))
        self.fetch_button = ttk.Button(top, text="Get transcript", command=self.fetch)
        self.fetch_button.grid(row=0, column=3, padx=(8, 0))

        options = ttk.Frame(self)
        options.grid(row=1, column=0, sticky="ew", pady=10)
        ttk.Label(options, text="Language").pack(side="left")
        self.language = tk.StringVar(value=AUTO)
        self.language_box = ttk.Combobox(
            options, textvariable=self.language, values=[AUTO], state="readonly", width=26
        )
        self.language_box.pack(side="left", padx=(6, 16))
        self.language_box.bind("<<ComboboxSelected>>", lambda e: self._language_changed())

        ttk.Label(options, text="Format").pack(side="left")
        self.format_labels = {f.label: f.key for f in FORMATS.values()}
        self.format = tk.StringVar(value=FORMATS["txt"].label)
        format_box = ttk.Combobox(
            options, textvariable=self.format, values=list(self.format_labels),
            state="readonly", width=22,
        )
        format_box.pack(side="left", padx=(6, 16))
        format_box.bind("<<ComboboxSelected>>", lambda e: self.refresh())

        self.paragraphs = tk.BooleanVar(value=False)
        self.paragraphs_check = ttk.Checkbutton(
            options, text="Paragraphs", variable=self.paragraphs, command=self.refresh
        )
        self.paragraphs_check.pack(side="left", padx=(0, 12))
        self.remove_tags = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            options, text="Remove [Music] tags", variable=self.remove_tags, command=self.refresh
        ).pack(side="left")

        middle = ttk.Frame(self)
        middle.grid(row=2, column=0, sticky="nsew")
        middle.columnconfigure(0, weight=1)
        middle.rowconfigure(0, weight=1)
        self.preview = tk.Text(middle, wrap="word", state="disabled", padx=8, pady=8,
                               font=("Consolas", 10), undo=False)
        scroll = ttk.Scrollbar(middle, command=self.preview.yview)
        self.preview.configure(yscrollcommand=scroll.set)
        self.preview.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")

        bottom = ttk.Frame(self)
        bottom.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        bottom.columnconfigure(0, weight=1)
        self.status = tk.StringVar(value="Paste a YouTube link and press Get transcript.")
        ttk.Label(bottom, textvariable=self.status, anchor="w").grid(row=0, column=0, sticky="ew")
        self.copy_button = ttk.Button(bottom, text="Copy", command=self.copy, state="disabled")
        self.copy_button.grid(row=0, column=1, padx=(8, 0))
        self.save_button = ttk.Button(bottom, text="Save as…", command=self.save, state="disabled")
        self.save_button.grid(row=0, column=2, padx=(8, 0))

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
            return
        self.transcript = result
        self.language_codes = {AUTO: None}
        current = AUTO
        for option in result.languages:
            self.language_codes.setdefault(option.label, option.code)
            if option.code == result.language_code and option.is_generated == result.is_generated:
                current = option.label
        self.language_box.configure(values=list(self.language_codes))
        self.language.set(current)
        self.refresh()

    def _language_changed(self) -> None:
        if self.transcript is None:
            return
        code = self.language_codes.get(self.language.get())
        if code != self.transcript.language_code:
            self.fetch(code)

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        state = "disabled" if busy else "normal"
        self.fetch_button.configure(state=state)
        self.language_box.configure(state="disabled" if busy else "readonly")
        self.root.configure(cursor="watch" if busy else "")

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


def main() -> None:
    root = tk.Tk()
    try:  # crisp text on high-DPI Windows screens
        from ctypes import windll

        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001 - not Windows, or an old Windows
        pass
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
