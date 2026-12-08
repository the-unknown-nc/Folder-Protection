"""Main graphical interface (Tkinter)."""

import datetime as dt
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import adminpanel, backup, config, sorter, storage, theme
from .aiprovider import OllamaAI, AIError


def open_in_file_manager(path):
    subprocess.Popen(["xdg-open", str(path)])


def append_chat(path, role, text):
    who = "You" if role == "user" else "AI"
    stamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(f"\n## {who} — {stamp}\n{text}\n")


def load_chat(path):
    path = Path(path)
    history = []
    if not path.exists():
        return history
    role, buffer = None, []

    def flush():
        nonlocal role, buffer
        if role:
            content = "\n".join(buffer).strip()
            if content:
                history.append({"role": role, "content": content})
        role, buffer = None, []

    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## You — "):
            flush()
            role = "user"
        elif line.startswith("## AI — "):
            flush()
            role = "assistant"
        elif role is not None:
            buffer.append(line)
    flush()
    return history


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Logbooks & Projects")
        self.geometry("1000x680")
        self.minsize(880, 580)
        self.var_month = tk.StringVar(value=storage.month_name())
        self.ai = None
        self.ai_history = []
        self._pending_index = None
        theme.apply_theme(self)
        self._build_menu()
        self.show_home()

    # ---------- infrastructure ----------

    def _build_menu(self):
        menu = tk.Menu(self, bg=theme.CARD, fg=theme.TEXT, bd=0, relief="flat",
                       activebackground=theme.ACCENT, activeforeground="#ffffff")
        file_menu = tk.Menu(menu, tearoff=0, bg=theme.CARD, fg=theme.TEXT, bd=0,
                            activebackground=theme.ACCENT, activeforeground="#ffffff")
        file_menu.add_command(label="Home", command=self.show_home)
        file_menu.add_command(label="Open data folder",
                              command=lambda: open_in_file_manager(config.APP_DIR))
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.destroy)
        menu.add_cascade(label="File", menu=file_menu)

        save_menu = tk.Menu(menu, tearoff=0, bg=theme.CARD, fg=theme.TEXT, bd=0,
                            activebackground=theme.ACCENT, activeforeground="#ffffff")
        save_menu.add_command(label="Create encrypted backup", command=self.do_backup)
        menu.add_cascade(label="Backup", menu=save_menu)

        admin_menu = tk.Menu(menu, tearoff=0, bg=theme.CARD, fg=theme.TEXT, bd=0,
                             activebackground=theme.ACCENT, activeforeground="#ffffff")
        admin_menu.add_command(label="Admin panel",
                               command=lambda: adminpanel.AdminPanel(self))
        menu.add_cascade(label="Admin", menu=admin_menu)
        self.config(menu=menu)

    def _swap(self, builder):
        for child in self.winfo_children():
            if not isinstance(child, tk.Menu):
                child.destroy()
        container = ttk.Frame(self)
        container.pack(fill="both", expand=True)
        builder(container)

    def _header(self, parent, title, subtitle=None, back_command=None):
        bar = ttk.Frame(parent, style="Header.TFrame", padding=(20, 14))
        bar.pack(fill="x")
        box = ttk.Frame(bar, style="Header.TFrame")
        box.pack(side="left")
        ttk.Label(box, text=title, style="Header.TLabel").pack(anchor="w")
        if subtitle:
            ttk.Label(box, text=subtitle, style="HeaderMuted.TLabel").pack(anchor="w")
        if back_command:
            ttk.Button(bar, text="← Back", command=back_command).pack(side="right")
        return bar

    def _body(self, container, padding=20):
        body = ttk.Frame(container, padding=padding)
        body.pack(fill="both", expand=True)
        return body

    def _form_card(self, body, title):
        card = ttk.Frame(body, style="Card.TFrame", padding=24)
        card.pack(fill="both", expand=True)
        ttk.Label(card, text=title, style="CardTitle.TLabel").pack(anchor="w", pady=(0, 14))
        return card

    def _add_field(self, card, label, variable, secret=False):
        row = ttk.Frame(card, style="Card.TFrame")
        row.pack(fill="x", pady=5)
        ttk.Label(row, text=label, style="CardMuted.TLabel", width=18,
                  anchor="w").pack(side="left")
        entry = ttk.Entry(row, textvariable=variable, show="•" if secret else "")
        entry.pack(side="left", fill="x", expand=True)
        return entry

    # ---------- home ----------

    def show_home(self):
        def build(container):
            storage.ensure_month()
            self._header(container, "Logbooks & Projects",
                         f"Workspace: {config.APP_DIR}")
            body = self._body(container)

            top = ttk.Frame(body)
            top.pack(fill="x", pady=(0, 14))
            ttk.Label(top, text="Month:", style="Muted.TLabel").pack(side="left")
            months = [p.name for p in storage.list_months()]
            combo = ttk.Combobox(top, textvariable=self.var_month, values=months,
                                 state="readonly", width=18)
            combo.pack(side="left", padx=(8, 12))
            ttk.Button(top, text="Refresh", command=self.show_home).pack(side="left")
            ttk.Button(top, text="＋ New project", style="Accent.TButton",
                       command=self.show_new_project).pack(side="right")

            card = ttk.Frame(body, style="Card.TFrame", padding=14)
            card.pack(fill="both", expand=True)
            ttk.Label(card, text=f"Projects — {self.var_month.get()}",
                      style="CardTitle.TLabel").pack(anchor="w", pady=(0, 8))
            tree_wrap = ttk.Frame(card, style="Card.TFrame")
            tree_wrap.pack(fill="both", expand=True)
            tree = ttk.Treeview(tree_wrap, columns=("name",), show="headings", height=12)
            tree.heading("name", text="Project")
            tree.column("name", anchor="w")
            tree.pack(side="left", fill="both", expand=True)
            sb = ttk.Scrollbar(tree_wrap, orient="vertical", command=tree.yview)
            sb.pack(side="left", fill="y")
            tree.configure(yscrollcommand=sb.set)

            def refresh_tree(_event=None):
                tree.delete(*tree.get_children())
                for project in storage.list_projects(config.APP_DIR / self.var_month.get()):
                    tree.insert("", "end", values=(project.name,))

            combo.bind("<<ComboboxSelected>>", refresh_tree)
            refresh_tree()
            tree.bind("<Double-1>", lambda _e: self._open_project_tree(tree))

            actions = ttk.Frame(body)
            actions.pack(fill="x", pady=(14, 0))
            ttk.Button(actions, text="Open selected project", style="Accent.TButton",
                       command=lambda: self._open_project_tree(tree)).pack(side="right")

        self._swap(build)

    def _open_project_tree(self, tree):
        selection = tree.selection()
        if not selection:
            messagebox.showinfo("Project", "Select a project in the list.")
            return
        name = tree.item(selection[0], "values")[0]
        self.show_project(config.APP_DIR / self.var_month.get() / name)

    # ---------- project ----------

    def show_new_project(self):
        def build(container):
            self._header(container, "New project",
                         f"Will be created in {self.var_month.get()}",
                         back_command=self.show_home)
            body = self._body(container)
            card = self._form_card(body, "Project information")
            variables = {
                "Project name": tk.StringVar(),
                "Start date": tk.StringVar(value=dt.date.today().isoformat()),
                "Description": tk.StringVar(),
                "Other info": tk.StringVar(),
            }
            for label, variable in variables.items():
                self._add_field(card, label, variable)

            def submit():
                name = variables["Project name"].get().strip()
                if not name:
                    messagebox.showerror("Project", "The project name is required.")
                    return
                month_dir = config.APP_DIR / self.var_month.get()
                project = storage.create_project(
                    month_dir, name,
                    variables["Start date"].get().strip() or dt.date.today().isoformat(),
                    variables["Description"].get().strip(),
                    variables["Other info"].get().strip(),
                )
                self.show_project(project)

            ttk.Button(card, text="Create project", style="Accent.TButton",
                       command=submit).pack(anchor="e", pady=(16, 0))

        self._swap(build)

    def show_project(self, project_dir):
        project_dir = Path(project_dir)

        def build(container):
            self._header(container, project_dir.name,
                         f"Project — {self.var_month.get()}",
                         back_command=self.show_home)
            body = self._body(container)

            info_card = ttk.Frame(body, style="Card.TFrame", padding=14)
            info_card.pack(fill="x")
            ttk.Label(info_card, text=f"{config.INFOS_FILENAME} (required)",
                      style="CardTitle.TLabel").pack(anchor="w", pady=(0, 8))
            infos = tk.Text(info_card, height=6, wrap="word", bg=theme.CARD,
                            fg=theme.TEXT, relief="flat", padx=12, pady=10,
                            insertbackground=theme.TEXT, highlightthickness=0,
                            font=(theme.MONO_FAMILY, 9))
            infos.pack(fill="x")
            infos.insert("1.0", storage.read_infos(project_dir))
            infos.config(state="disabled")

            card = ttk.Frame(body, style="Card.TFrame", padding=14)
            card.pack(fill="both", expand=True, pady=(14, 0))
            head = ttk.Frame(card, style="Card.TFrame")
            head.pack(fill="x", pady=(0, 8))
            ttk.Label(head, text="Logbooks", style="CardTitle.TLabel").pack(side="left")
            ttk.Button(head, text="＋ New logbook", style="Accent.TButton",
                       command=lambda: self.show_new_logbook(project_dir)).pack(side="right")

            tree_wrap = ttk.Frame(card, style="Card.TFrame")
            tree_wrap.pack(fill="both", expand=True)
            tree = ttk.Treeview(tree_wrap, columns=("name",), show="headings", height=8)
            tree.heading("name", text="Logbook")
            tree.column("name", anchor="w")
            tree.pack(side="left", fill="both", expand=True)
            sb = ttk.Scrollbar(tree_wrap, orient="vertical", command=tree.yview)
            sb.pack(side="left", fill="y")
            tree.configure(yscrollcommand=sb.set)
            for logbook in storage.list_logbooks(project_dir):
                tree.insert("", "end", values=(logbook.name,))
            tree.bind("<Double-1>", lambda _e: self._open_logbook_tree(project_dir, tree))

            actions = ttk.Frame(body)
            actions.pack(fill="x", pady=(14, 0))

            def open_selected():
                selection = tree.selection()
                if not selection:
                    messagebox.showinfo("Logbook", "Select a logbook in the list.")
                    return
                self.show_mc(project_dir / tree.item(selection[0], "values")[0])

            ttk.Button(actions, text="Open selected logbook", style="Accent.TButton",
                       command=open_selected).pack(side="right")
            ttk.Button(actions, text="Open folder",
                       command=lambda: open_in_file_manager(project_dir)).pack(side="right", padx=(0, 8))

        self._swap(build)

    def _open_logbook_tree(self, project_dir, tree):
        selection = tree.selection()
        if not selection:
            messagebox.showinfo("Logbook", "Select a logbook in the list.")
            return
        self.show_mc(project_dir / tree.item(selection[0], "values")[0])

    # ---------- logbook ----------

    def show_new_logbook(self, project_dir):
        def build(container):
            self._header(container, "New logbook", f"Project: {project_dir.name}",
                         back_command=lambda: self.show_project(project_dir))
            body = self._body(container)
            card = self._form_card(body, "Logbook information")
            variables = {
                "Name": tk.StringVar(),
                "Description": tk.StringVar(),
                "Other info": tk.StringVar(),
            }
            for label, variable in variables.items():
                self._add_field(card, label, variable)

            def submit():
                name = variables["Name"].get().strip()
                if not name:
                    messagebox.showerror("Logbook", "The name is required.")
                    return
                try:
                    logbook = storage.create_logbook(
                        project_dir, name,
                        variables["Description"].get().strip(),
                        variables["Other info"].get().strip(),
                    )
                except storage.StorageError as exc:
                    messagebox.showerror("Logbook", str(exc))
                    return
                self.show_mc(logbook)

            ttk.Button(card, text="Create logbook", style="Accent.TButton",
                       command=submit).pack(anchor="e", pady=(16, 0))

        self._swap(build)

    def show_mc(self, logbook_dir):
        logbook_dir = Path(logbook_dir)
        self.ai = OllamaAI(logbook_dir)
        self.ai_history = load_chat(logbook_dir / config.CHAT_FILENAME)
        self._pending_index = None

        def build(container):
            self._header(container, logbook_dir.name,
                         f"Logbook — {logbook_dir.parent.name}",
                         back_command=lambda: self.show_project(logbook_dir.parent))
            body = self._body(container, padding=(20, 12))
            pane = ttk.PanedWindow(body, orient="horizontal")
            pane.pack(fill="both", expand=True)

            left = ttk.Frame(pane, style="Card.TFrame", padding=12)
            pane.add(left, weight=1)
            ttk.Label(left, text="Files", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 8))
            tree_wrap = ttk.Frame(left, style="Card.TFrame")
            tree_wrap.pack(fill="both", expand=True)
            files_tree = ttk.Treeview(tree_wrap, columns=("path",), show="headings", height=12)
            files_tree.heading("path", text="File")
            files_tree.column("path", anchor="w")
            files_tree.pack(side="left", fill="both", expand=True)
            sb = ttk.Scrollbar(tree_wrap, orient="vertical", command=files_tree.yview)
            sb.pack(side="left", fill="y")
            files_tree.configure(yscrollcommand=sb.set)

            def refresh_files():
                files_tree.delete(*files_tree.get_children())
                for path in sorted(logbook_dir.rglob("*")):
                    if path.is_file():
                        files_tree.insert("", "end", values=(str(path.relative_to(logbook_dir)),))

            refresh_files()

            def attach():
                sources = filedialog.askopenfilenames(title="Add files")
                added = []
                for source in sources:
                    try:
                        dest = sorter.attach_file(logbook_dir, source)
                        added.append(str(dest.relative_to(logbook_dir)))
                    except (OSError, ValueError) as exc:
                        messagebox.showerror("Attachment", f"{source}: {exc}")
                refresh_files()
                if added:
                    messagebox.showinfo("Attachment",
                                        "Automatic sorting done:\n" + "\n".join(added))

            ttk.Button(left, text="＋ Attach files (auto-sort)", style="Accent.TButton",
                       command=attach).pack(fill="x", pady=(10, 4))
            ttk.Button(left, text="Open folder",
                       command=lambda: open_in_file_manager(logbook_dir)).pack(fill="x")

            right = ttk.Frame(pane, style="Card.TFrame", padding=12)
            pane.add(right, weight=2)
            ttk.Label(right, text=f"AI assistant — {self.ai.model} (read-only)",
                      style="CardTitle.TLabel").pack(anchor="w", pady=(0, 8))
            chat_wrap = ttk.Frame(right, style="Card.TFrame")
            chat_wrap.pack(fill="both", expand=True)
            self.chat_text = tk.Text(chat_wrap, wrap="word", state="disabled",
                                     bg=theme.SURFACE, fg=theme.TEXT, relief="flat",
                                     padx=14, pady=12, insertbackground=theme.TEXT,
                                     highlightthickness=0,
                                     font=(theme.SANS_FAMILY, 10))
            chat_sb = ttk.Scrollbar(chat_wrap, orient="vertical", command=self.chat_text.yview)
            self.chat_text.pack(side="left", fill="both", expand=True)
            chat_sb.pack(side="left", fill="y")
            self.chat_text.configure(yscrollcommand=chat_sb.set)
            self.chat_text.tag_configure("who", foreground=theme.MUTED,
                                         font=(theme.SANS_FAMILY, 9, "bold"))
            self.chat_text.tag_configure("err", foreground=theme.DANGER)
            self.chat_text.tag_configure("muted", foreground=theme.MUTED)

            entry_row = ttk.Frame(right, style="Card.TFrame")
            entry_row.pack(fill="x", pady=(10, 0))
            self.var_ai_entry = tk.StringVar()
            entry = ttk.Entry(entry_row, textvariable=self.var_ai_entry)
            entry.pack(side="left", fill="x", expand=True)
            entry.bind("<Return>", lambda _e: self._ai_send())
            ttk.Button(entry_row, text="Send", style="Accent.TButton",
                       command=self._ai_send).pack(side="left", padx=(8, 0))

            if not OllamaAI.available():
                self._chat_system(
                    f"Ollama is not reachable on {config.OLLAMA_URL}.\n"
                    f"Start it with: ollama serve   then: ollama pull {self.ai.model}"
                )
            for item in self.ai_history:
                self._chat_insert("You" if item["role"] == "user" else "AI",
                                  item["content"])

        self._swap(build)

    # ---------- AI chat ----------

    def _chat_insert(self, who, text, tags=()):
        stamp = dt.datetime.now().strftime("%H:%M")
        self.chat_text.config(state="normal")
        self.chat_text.insert("end", f"{who}  ·  {stamp}\n", "who")
        self.chat_text.insert("end", f"{text}\n\n", tags)
        self.chat_text.see("end")
        self.chat_text.config(state="disabled")

    def _chat_system(self, text):
        self.chat_text.config(state="normal")
        self.chat_text.insert("end", f"{text}\n\n", "muted")
        self.chat_text.see("end")
        self.chat_text.config(state="disabled")

    def _ai_send(self):
        text = self.var_ai_entry.get().strip()
        if not text or self.ai is None:
            return
        self.var_ai_entry.set("")
        self._chat_insert("You", text)
        append_chat(self.ai.base_dir / config.CHAT_FILENAME, "user", text)
        self.ai_history.append({"role": "user", "content": text})
        self.chat_text.config(state="normal")
        self._pending_index = self.chat_text.index("end-1c")
        self.chat_text.insert("end", "AI is thinking…\n\n", "muted")
        self.chat_text.see("end")
        self.chat_text.config(state="disabled")
        threading.Thread(target=self._ai_worker, args=(text,), daemon=True).start()

    def _ai_worker(self, text):
        try:
            reply = self.ai.send(self.ai_history[:-1], text)
            tags = ()
        except AIError as exc:
            reply, tags = f"[error] {exc}", ("err",)
        except Exception as exc:  # safety net: never crash the UI
            reply, tags = f"[error] {type(exc).__name__}: {exc}", ("err",)
        self.ai_history.append({"role": "assistant", "content": reply})
        self.after(0, lambda: self._ai_done(reply, tags))

    def _ai_done(self, reply, tags):
        stamp = dt.datetime.now().strftime("%H:%M")
        self.chat_text.config(state="normal")
        if self._pending_index:
            self.chat_text.delete(self._pending_index, "end")
        self.chat_text.insert("end", f"AI  ·  {stamp}\n", "who")
        self.chat_text.insert("end", f"{reply}\n\n", tags)
        self.chat_text.see("end")
        self.chat_text.config(state="disabled")
        append_chat(self.ai.base_dir / config.CHAT_FILENAME, "assistant", reply)

    # ---------- backup ----------

    def do_backup(self):
        if not config.has_save_key():
            first = simpledialog.askstring(
                "Backup", "First backup: choose a key (passphrase):", show="•")
            if not first:
                return
            confirm = simpledialog.askstring("Backup", "Confirm the key:", show="•")
            if first != confirm:
                messagebox.showerror("Backup", "The keys do not match.")
                return
            key = config.set_save_key(first)
        else:
            passphrase = simpledialog.askstring("Backup", "Backup key:", show="•")
            if passphrase is None:
                return
            key = config.get_save_key(passphrase)
            if key is None:
                messagebox.showerror("Backup", "Wrong key.")
                return
        try:
            dest, report = backup.create_backup(key)
        except backup.BackupError as exc:
            messagebox.showerror("Backup", str(exc))
            return
        messagebox.showinfo(
            "Backup",
            f"Encrypted backup created:\n{dest}\n\n"
            f"{report['total_files']} files, integrity check: {report['verify']}",
        )


def main():
    storage.ensure_month()
    config.BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    app = App()
    app.mainloop()
