"""ALONE - standalone local AI assistant.

Independent launchable file (also reachable through ALONE.sh in the Important
folder). Read-only: it can never create, modify or delete files. It can list,
read and search the whole Important tree and browse the web on demand.

No chat is ever saved: history lives only in the open session.
"""

import threading
import tkinter as tk
from tkinter import ttk

from mcapp import config, theme
from mcapp.aiprovider import AIError, OllamaAI


class AloneApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ALONE - AI Assistant")
        self.geometry("820x560")
        self.minsize(640, 420)
        theme.apply_theme(self)
        self.ai = OllamaAI(config.APP_DIR)
        self.history = []
        self._build()
        if config.get_pref("ui_animations"):
            theme.fade_in(self)
        if not OllamaAI.available():
            self._system(
                f"Ollama is not reachable on {config.OLLAMA_URL}.\n"
                f"Start it with: ollama serve   then: ollama pull {self.ai.model}"
            )
        else:
            self._system(
                "Read-only assistant for the Important folder.\n"
                "Commands understood by the AI: [LIST:path] [READ:path] "
                "[FIND:query] [DATE:YYYY-MM-DD] [WEB:url]\n"
                "No chat is saved: closing this window erases the conversation."
            )

    def _build(self):
        head = tk.Frame(self, bg=theme.SURFACE)
        head.pack(fill="x")
        inner = tk.Frame(head, bg=theme.SURFACE)
        inner.pack(fill="x", padx=18, pady=12)
        tk.Label(inner, text="ALONE", font=(theme.SANS_FAMILY, 14, "bold"),
                 bg=theme.SURFACE, fg=theme.ACCENT).pack(side="left")
        tk.Label(inner, text=f"{self.ai.model}  -  READ-ONLY  -  NO HISTORY",
                 font=(theme.SANS_FAMILY, 8),
                 bg=theme.SURFACE, fg=theme.MUTED).pack(side="right")
        tk.Frame(self, bg=theme.BORDER, height=1).pack(fill="x")

        wrap = tk.Frame(self, bg=theme.BG)
        wrap.pack(fill="both", expand=True, padx=14, pady=(10, 0))
        self.chat_text = tk.Text(wrap, wrap="word", state="disabled",
                                 bg=theme.SURFACE, fg=theme.TEXT, relief="flat",
                                 padx=14, pady=12, insertbackground=theme.ACCENT,
                                 highlightthickness=1,
                                 highlightbackground=theme.BORDER,
                                 font=(theme.SANS_FAMILY, 10))
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.chat_text.yview)
        self.chat_text.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.chat_text.configure(yscrollcommand=sb.set)
        self.chat_text.tag_configure("who", foreground=theme.ACCENT,
                                     font=(theme.SANS_FAMILY, 8, "bold"))
        self.chat_text.tag_configure("err", foreground=theme.DANGER)
        self.chat_text.tag_configure("muted", foreground=theme.MUTED)

        row = tk.Frame(self, bg=theme.BG)
        row.pack(fill="x", padx=14, pady=10)
        self.var_entry = tk.StringVar()
        entry = ttk.Entry(row, textvariable=self.var_entry)
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<Return>", lambda _e: self._send())
        entry.focus_set()
        ttk.Button(row, text="Send  \u23ce", style="Accent.TButton",
                   command=self._send).pack(side="left", padx=(8, 0))

        self.status_var = tk.StringVar(value="Ready")
        tk.Label(self, textvariable=self.status_var, anchor="w",
                 font=(theme.SANS_FAMILY, 8), bg=theme.BG, fg=theme.MUTED).pack(
            fill="x", padx=16, pady=(0, 8))

    def _insert(self, who, text, tags=()):
        self.chat_text.config(state="normal")
        self.chat_text.insert("end", f"{who}\n", "who")
        self.chat_text.insert("end", f"{text}\n\n", tags)
        self.chat_text.see("end")
        self.chat_text.config(state="disabled")

    def _system(self, text):
        self.chat_text.config(state="normal")
        self.chat_text.insert("end", f"{text}\n\n", "muted")
        self.chat_text.see("end")
        self.chat_text.config(state="disabled")

    def _send(self):
        text = self.var_entry.get().strip()
        if not text:
            return
        self.var_entry.set("")
        self._insert("You", text)
        self.history.append({"role": "user", "content": text})
        self.status_var.set("AI is thinking\u2026")
        threading.Thread(target=self._worker, args=(text,), daemon=True).start()

    def _worker(self, text):
        try:
            reply = self.ai.send(self.history[:-1], text)
            tags = ()
        except AIError as exc:
            reply, tags = f"[error] {exc}", ("err",)
        except Exception as exc:  # safety net: never crash the UI
            reply, tags = f"[error] {type(exc).__name__}: {exc}", ("err",)
        self.history.append({"role": "assistant", "content": reply})
        self.after(0, lambda: self._done(reply, tags))

    def _done(self, reply, tags):
        self.status_var.set("Ready")
        self._insert("AI", reply, tags)


def main():
    config.APP_DIR.mkdir(parents=True, exist_ok=True)
    from mcapp.launchers import ensure_launchers
    ensure_launchers()
    app = AloneApp()
    app.mainloop()


if __name__ == "__main__":
    main()
