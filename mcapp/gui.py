"""Main graphical interface (Tkinter) — futuristic dark layout with animations."""

import datetime as dt
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import adminpanel, backup, commands, config, sorter, storage, theme, widgets
from .aiprovider import OllamaAI, AIError
from .commands import COMMAND_SUGGESTIONS, command_suggestion


def open_in_file_manager(path):
    subprocess.Popen(["xdg-open", str(path)])


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Logbooks & Projects")
        self.geometry("1060x700")
        self.minsize(920, 600)
        self.var_month = tk.StringVar(value=storage.month_name())
        self.ai = None
        self.ai_history = []
        self._pending_index = None
        self._thinking = False
        self._thinking_job = None
        theme.apply_theme(self)
        self._build_sidebar()
        self.content = tk.Frame(self, bg=theme.BG, highlightthickness=0)
        self.content.pack(side="left", fill="both", expand=True)
        if config.get_pref("ui_animations"):
            theme.fade_in(self)
        self.show_home()

    # ---------- sidebar ----------

    def _build_sidebar(self):
        bar = tk.Frame(self, bg=theme.SURFACE, width=214, highlightthickness=0)
        bar.pack(side="right", fill="y")
        bar.pack_propagate(False)

        logo = tk.Frame(bar, bg=theme.SURFACE)
        logo.pack(fill="x", pady=(24, 22), padx=20)
        tk.Label(logo, text="◈", font=(theme.SANS_FAMILY, 22),
                 bg=theme.SURFACE, fg=theme.ACCENT).pack(side="left")
        titles = tk.Frame(logo, bg=theme.SURFACE)
        titles.pack(side="left", padx=(12, 0))
        tk.Label(titles, text="LOGBOOKS", font=(theme.SANS_FAMILY, 13, "bold"),
                 bg=theme.SURFACE, fg=theme.TEXT).pack(anchor="w")
        tk.Label(titles, text="&  P R O J E C T S", font=(theme.SANS_FAMILY, 7),
                 bg=theme.SURFACE, fg=theme.MUTED).pack(anchor="w")

        tk.Frame(bar, bg=theme.BORDER, height=1).pack(fill="x", padx=16)

        self.nav_buttons = {}
        nav = [
            ("home", "⌂   Home", self.show_home),
            ("new_project", "＋   New project", self.show_new_project),
            ("data", "⇄   Data folder",
             lambda: open_in_file_manager(config.APP_DIR)),
            ("backup", "⛁   Backup", self.do_backup),
            ("admin", "⚿   Admin panel", lambda: adminpanel.AdminPanel(self)),
        ]
        for key, label, command in nav:
            btn = tk.Label(bar, text=label, font=(theme.SANS_FAMILY, 11),
                           bg=theme.SURFACE, fg=theme.MUTED, anchor="w",
                           padx=26, pady=12, cursor="hand2")
            btn.pack(fill="x")
            btn.bind("<Button-1>", lambda _e, c=command: c())
            btn.bind("<Enter>", lambda _e, b=btn: self._nav_hover(b))
            btn.bind("<Leave>", lambda _e, b=btn: self._nav_restore(b))
            self.nav_buttons[key] = btn

        bottom = tk.Frame(bar, bg=theme.SURFACE)
        bottom.pack(side="bottom", fill="x", pady=(0, 14))
        tk.Frame(bottom, bg=theme.BORDER, height=1).pack(fill="x", padx=16, pady=(0, 12))
        self.status_var = tk.StringVar(value="Ready")
        self.status_label = tk.Label(bottom, textvariable=self.status_var,
                                     font=(theme.SANS_FAMILY, 8),
                                     bg=theme.SURFACE, fg=theme.MUTED, anchor="w",
                                     padx=22)
        self.status_label.pack(fill="x")
        self.progress = ttk.Progressbar(bottom, mode="indeterminate", length=170,
                                        style="Indeterminate.Horizontal.TProgressbar")
        tk.Label(bottom, text="v1.1  ·  Kali Linux", font=(theme.SANS_FAMILY, 8),
                 bg=theme.SURFACE, fg=theme.MUTED, anchor="w", padx=22).pack(
            fill="x", pady=(10, 0))

        exit_btn = tk.Label(bar, text="⏻   Exit", font=(theme.SANS_FAMILY, 11),
                            bg=theme.SURFACE, fg=theme.MUTED, anchor="w",
                            padx=26, pady=12, cursor="hand2")
        exit_btn.pack(side="bottom", fill="x")
        exit_btn.bind("<Button-1>", lambda _e: self.destroy())
        exit_btn.bind("<Enter>", lambda _e: exit_btn.configure(fg=theme.DANGER))
        exit_btn.bind("<Leave>", lambda _e: exit_btn.configure(fg=theme.MUTED))
        self.exit_btn = exit_btn

    def _nav_default(self, btn):
        btn.configure(bg=theme.SURFACE, fg=theme.MUTED)

    def _nav_hover(self, btn):
        if btn["bg"] == theme.NAV_ACTIVE:
            return
        btn.configure(bg=theme.CARD_HOVER, fg=theme.TEXT)

    def _nav_restore(self, btn):
        if btn["bg"] == theme.NAV_ACTIVE:
            btn.configure(fg=theme.ACCENT)
        else:
            self._nav_default(btn)

    def _set_nav(self, key):
        for name, btn in self.nav_buttons.items():
            if name == key:
                btn.configure(bg=theme.NAV_ACTIVE, fg=theme.ACCENT)
            else:
                self._nav_default(btn)

    # ---------- status / progress ----------

    def _set_status(self, text, busy=False):
        self.status_var.set(text)
        if busy:
            self.progress.pack(fill="x", padx=20, pady=(6, 0))
            self.progress.start(14)
        else:
            self.progress.stop()
            self.progress.pack_forget()

    # ---------- screen switching ----------

    def _swap(self, builder, nav_key=None):
        if nav_key:
            self._set_nav(nav_key)
        for child in self.content.winfo_children():
            child.destroy()
        container = tk.Frame(self.content, bg=theme.BG, highlightthickness=0)
        container.place(relx=0, rely=0, relwidth=1, relheight=1)
        builder(container)
        if config.get_pref("ui_animations"):
            theme.slide_in(container)

    def _header(self, parent, title, subtitle=None, back_command=None):
        bar = tk.Frame(parent, bg=theme.SURFACE, highlightthickness=0)
        bar.pack(fill="x")
        inner = tk.Frame(bar, bg=theme.SURFACE)
        inner.pack(fill="x", padx=20, pady=13)
        box = tk.Frame(inner, bg=theme.SURFACE)
        box.pack(side="left")
        tk.Label(box, text=title, font=(theme.SANS_FAMILY, 13, "bold"),
                 bg=theme.SURFACE, fg=theme.TEXT).pack(anchor="w")
        if subtitle:
            tk.Label(box, text=subtitle, font=(theme.SANS_FAMILY, 8),
                     bg=theme.SURFACE, fg=theme.MUTED).pack(anchor="w")
        if back_command:
            back = tk.Label(inner, text="←  Back", font=(theme.SANS_FAMILY, 10),
                            bg=theme.SURFACE, fg=theme.ACCENT, cursor="hand2")
            back.pack(side="right")
            back.bind("<Button-1>", lambda _e: back_command())
            back.bind("<Enter>", lambda _e: back.configure(fg=theme.ACCENT_HOVER))
            back.bind("<Leave>", lambda _e: back.configure(fg=theme.ACCENT))
        tk.Frame(parent, bg=theme.BORDER, height=1).pack(fill="x")
        return bar

    def _body(self, container, padding=22):
        body = ttk.Frame(container, padding=padding)
        body.pack(fill="both", expand=True)
        return body

    def _form_card(self, body, title):
        card = tk.Frame(body, bg=theme.CARD, highlightthickness=1,
                        highlightbackground=theme.BORDER)
        card.pack(fill="both", expand=True)
        inner = tk.Frame(card, bg=theme.CARD)
        inner.pack(fill="both", expand=True, padx=26, pady=22)
        tk.Label(inner, text=title, font=(theme.SANS_FAMILY, 11, "bold"),
                 bg=theme.CARD, fg=theme.ACCENT).pack(anchor="w", pady=(0, 14))
        return inner

    def _add_field(self, card, label, variable, secret=False):
        row = tk.Frame(card, bg=theme.CARD)
        row.pack(fill="x", pady=5)
        tk.Label(row, text=label, font=(theme.SANS_FAMILY, 9),
                 bg=theme.CARD, fg=theme.MUTED, width=18,
                 anchor="w").pack(side="left")
        entry = ttk.Entry(row, textvariable=variable, show="•" if secret else "")
        entry.pack(side="left", fill="x", expand=True)
        return entry

    def _card_list(self, parent, title, heading, button_label=None,
                   button_command=None):
        card = tk.Frame(parent, bg=theme.CARD, highlightthickness=1,
                        highlightbackground=theme.BORDER)
        card.pack(fill="both", expand=True)
        inner = tk.Frame(card, bg=theme.CARD)
        inner.pack(fill="both", expand=True, padx=14, pady=12)
        head = tk.Frame(inner, bg=theme.CARD)
        head.pack(fill="x", pady=(0, 8))
        tk.Label(head, text=title, font=(theme.SANS_FAMILY, 9, "bold"),
                 bg=theme.CARD, fg=theme.TEXT).pack(side="left")
        if button_label:
            ttk.Button(head, text=button_label, style="Accent.TButton",
                       command=button_command).pack(side="right")
        wrap = tk.Frame(inner, bg=theme.CARD)
        wrap.pack(fill="both", expand=True)
        tree = ttk.Treeview(wrap, columns=("name",), show="headings", height=11)
        tree.heading("name", text=heading)
        tree.column("name", anchor="w")
        tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
        sb.pack(side="left", fill="y")
        tree.configure(yscrollcommand=sb.set)
        return inner, tree

    # ---------- home ----------

    def show_home(self):
        def build(container):
            storage.ensure_month()
            self._header(container, "Home", f"Workspace: {config.APP_DIR}")

            hero = theme.gradient_banner(container, painter=self._paint_hero)
            hero.pack(fill="x")

            body = self._body(container)

            last = config.get_last_logbook()
            if last:
                rec = tk.Frame(body, bg=theme.CARD_HOVER, highlightthickness=1,
                               highlightbackground=theme.ACCENT, cursor="hand2")
                rec.pack(fill="x", pady=(0, 14))
                rec_inner = tk.Frame(rec, bg=theme.CARD_HOVER)
                rec_inner.pack(fill="x", padx=16, pady=10)
                tk.Label(rec_inner, text="RECOMMENDED — LAST TOUCHED",
                         font=(theme.SANS_FAMILY, 7, "bold"),
                         bg=theme.CARD_HOVER, fg=theme.MUTED).pack(anchor="w")
                tk.Label(rec_inner,
                         text=f"{last.name}   —   {last.parent.name} / {last.parent.parent.name}",
                         font=(theme.SANS_FAMILY, 11, "bold"),
                         bg=theme.CARD_HOVER, fg=theme.ACCENT).pack(anchor="w")
                for widget in (rec, rec_inner):
                    widget.bind("<Button-1>", lambda _e: self.show_mc(last))

            month_projects = list(
                storage.list_projects(config.APP_DIR / self.var_month.get()))
            logbook_count = sum(len(storage.list_logbooks(p)) for p in month_projects)
            chips = tk.Frame(body, bg=theme.BG)
            chips.pack(fill="x", pady=(0, 16))
            for value, label, color in (
                (self.var_month.get().split()[0], "Current month", theme.ACCENT),
                (len(month_projects), "Projects this month", theme.ACCENT2),
                (logbook_count, "Logbooks this month", theme.SUCCESS),
            ):
                chip = tk.Frame(chips, bg=theme.CARD, highlightthickness=1,
                                highlightbackground=theme.BORDER)
                chip.pack(side="left", padx=(0, 12))
                tk.Label(chip, text=str(value), font=(theme.SANS_FAMILY, 15, "bold"),
                         bg=theme.CARD, fg=color).pack(padx=20, pady=(10, 0))
                tk.Label(chip, text=label.upper(), font=(theme.SANS_FAMILY, 7),
                         bg=theme.CARD, fg=theme.MUTED).pack(padx=20, pady=(0, 10))

            stats = tk.Frame(body, bg=theme.BG)
            stats.pack(fill="x", pady=(0, 14))
            months_all = storage.list_months()[-6:]
            chart_data = [
                (m.name.split()[0][:3], len(storage.list_projects(m)), theme.ACCENT)
                for m in months_all
            ]
            chart_card = tk.Frame(stats, bg=theme.CARD, highlightthickness=1,
                                  highlightbackground=theme.BORDER)
            chart_card.pack(side="left", fill="both", expand=True, padx=(0, 12))
            tk.Label(chart_card, text="PROJECTS PER MONTH",
                     font=(theme.SANS_FAMILY, 7, "bold"),
                     bg=theme.CARD, fg=theme.MUTED, anchor="w").pack(
                fill="x", padx=14, pady=(10, 0))
            widgets.BarChart(chart_card, chart_data, height=110).pack(
                fill="both", expand=True, padx=10, pady=(0, 6))

            projects_with_lb = sum(
                1 for p in month_projects if storage.list_logbooks(p))
            ring_card = tk.Frame(stats, bg=theme.CARD, highlightthickness=1,
                                 highlightbackground=theme.BORDER)
            ring_card.pack(side="left", fill="y")
            tk.Label(ring_card, text="ACTIVE PROJECTS",
                     font=(theme.SANS_FAMILY, 7, "bold"),
                     bg=theme.CARD, fg=theme.MUTED).pack(padx=18, pady=(10, 2))
            widgets.CircularProgress(
                ring_card,
                value=(projects_with_lb / len(month_projects)) if month_projects else 0.0,
                label="with logbooks", size=96).pack(padx=18, pady=(2, 12))

            prefs_card = tk.Frame(body, bg=theme.CARD, highlightthickness=1,
                                  highlightbackground=theme.BORDER)
            prefs_card.pack(fill="x", pady=(0, 14))
            prefs_inner = tk.Frame(prefs_card, bg=theme.CARD)
            prefs_inner.pack(fill="x", padx=14, pady=10)
            tk.Label(prefs_inner, text="PREFERENCES",
                     font=(theme.SANS_FAMILY, 7, "bold"),
                     bg=theme.CARD, fg=theme.MUTED, anchor="w").pack(
                fill="x", pady=(0, 6))
            for key, label in (("ui_completion", "Command completion (dark overlay while typing)"),
                               ("ui_animations", "UI animations (fades, slides, thinking dots)")):
                row = tk.Frame(prefs_inner, bg=theme.CARD)
                row.pack(fill="x", pady=3)
                tk.Label(row, text=label, font=(theme.SANS_FAMILY, 9),
                         bg=theme.CARD, fg=theme.TEXT, anchor="w").pack(
                    side="left", fill="x", expand=True)
                toggle = widgets.Toggle(row, initial=config.get_pref(key))
                toggle.pack(side="right")
                toggle.command = lambda k=key, t=toggle: config.set_pref(k, t.get())

            top = ttk.Frame(body)
            top.pack(fill="x", pady=(0, 12))
            ttk.Label(top, text="Month:", style="Muted.TLabel").pack(side="left")
            months = [p.name for p in storage.list_months()]
            combo = ttk.Combobox(top, textvariable=self.var_month, values=months,
                                 state="readonly", width=18)
            combo.pack(side="left", padx=(8, 12))
            ttk.Button(top, text="Refresh", command=self.show_home).pack(side="left")

            inner, tree = self._card_list(body, f"Projects — {self.var_month.get()}",
                                          "Project")

            def refresh_tree(_event=None):
                tree.delete(*tree.get_children())
                current = storage.list_projects(config.APP_DIR / self.var_month.get())
                for project in current:
                    tree.insert("", "end", values=(project.name,))

            combo.bind("<<ComboboxSelected>>", refresh_tree)
            refresh_tree()
            tree.bind("<Double-1>", lambda _e: self._open_project_tree(tree))

            actions = ttk.Frame(body)
            actions.pack(fill="x", pady=(14, 0))
            ttk.Button(actions, text="Open selected project", style="Accent.TButton",
                       command=lambda: self._open_project_tree(tree)).pack(side="right")

        self._swap(build, nav_key="home")

    def _paint_hero(self, canvas, width, height):
        canvas.create_text(24, int(height * 0.38), anchor="w", fill=theme.TEXT,
                           font=(theme.SANS_FAMILY, 15, "bold"),
                           text="Welcome to your workspace")
        canvas.create_text(24, int(height * 0.72), anchor="w", fill="#c9d4ea",
                           font=(theme.SANS_FAMILY, 9),
                           text="Projects, logbooks and attachments — organized by month, saved encrypted")
        canvas.create_text(width - 26, int(height / 2), anchor="e", fill="#ffffff",
                           font=(theme.SANS_FAMILY, 17), text="◈")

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
            card = self._form_card(body, "PROJECT INFORMATION")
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
                       command=submit).pack(anchor="e", pady=(18, 0))

        self._swap(build, nav_key="new_project")

    def show_project(self, project_dir):
        project_dir = Path(project_dir)

        def build(container):
            self._header(container, project_dir.name,
                         f"Project — {self.var_month.get()}",
                         back_command=self.show_home)
            body = self._body(container)

            info_card = tk.Frame(body, bg=theme.CARD, highlightthickness=1,
                                 highlightbackground=theme.BORDER)
            info_card.pack(fill="x")
            info_inner = tk.Frame(info_card, bg=theme.CARD)
            info_inner.pack(fill="x", padx=14, pady=12)
            tk.Label(info_inner, text=f"{config.INFOS_FILENAME.upper()}  (REQUIRED)",
                     font=(theme.SANS_FAMILY, 9, "bold"), bg=theme.CARD,
                     fg=theme.ACCENT).pack(anchor="w", pady=(0, 8))
            infos = tk.Text(info_inner, height=6, wrap="word", bg=theme.CARD,
                            fg=theme.TEXT, relief="flat", padx=10, pady=8,
                            insertbackground=theme.TEXT, highlightthickness=0,
                            font=(theme.MONO_FAMILY, 9))
            infos.pack(fill="x")
            infos.insert("1.0", storage.read_infos(project_dir))
            infos.config(state="disabled")

            inner, tree = self._card_list(body, "LOGBOOKS", "Logbook",
                                          button_label="＋ New logbook",
                                          button_command=lambda: self.show_new_logbook(project_dir))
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

        self._swap(build, nav_key="home")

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
            card = self._form_card(body, "LOGBOOK INFORMATION")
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
                       command=submit).pack(anchor="e", pady=(18, 0))

        self._swap(build, nav_key="home")

    def show_mc(self, logbook_dir):
        logbook_dir = Path(logbook_dir)
        self.ai = OllamaAI(logbook_dir)
        config.set_last_logbook(logbook_dir)
        self.ai_history = []  # in-session only: no chat is ever saved
        self._pending_index = None

        def build(container):
            self._header(container, logbook_dir.name,
                         f"Logbook — {logbook_dir.parent.name}",
                         back_command=lambda: self.show_project(logbook_dir.parent))
            body = self._body(container, padding=(20, 14))
            pane = ttk.PanedWindow(body, orient="horizontal")
            pane.pack(fill="both", expand=True)

            left = tk.Frame(pane, bg=theme.CARD, highlightthickness=1,
                            highlightbackground=theme.BORDER)
            pane.add(left, weight=1)
            left_inner = tk.Frame(left, bg=theme.CARD)
            left_inner.pack(fill="both", expand=True, padx=12, pady=12)
            tk.Label(left_inner, text="FILES", font=(theme.SANS_FAMILY, 9, "bold"),
                     bg=theme.CARD, fg=theme.ACCENT).pack(anchor="w", pady=(0, 8))
            tree_wrap = tk.Frame(left_inner, bg=theme.CARD)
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
                        files_tree.insert("", "end",
                                          values=(str(path.relative_to(logbook_dir)),))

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

            ttk.Button(left_inner, text="＋ Attach files (auto-sort)",
                       style="Accent.TButton", command=attach).pack(fill="x", pady=(10, 4))
            ttk.Button(left_inner, text="Open folder",
                       command=lambda: open_in_file_manager(logbook_dir)).pack(fill="x")

            tk.Label(left_inner, text="COMMANDS", font=(theme.SANS_FAMILY, 9, "bold"),
                     bg=theme.CARD, fg=theme.ACCENT).pack(anchor="w", pady=(14, 8))
            self.var_cmd = tk.StringVar()
            cmd_entry = ttk.Entry(left_inner, textvariable=self.var_cmd)
            cmd_entry.pack(fill="x")
            cmd_suggest = tk.Label(left_inner, text="", anchor="w", padx=10, pady=6,
                                   bg=theme.CARD_HOVER, fg=theme.TEXT,
                                   font=(theme.MONO_FAMILY, 9))

            def cmd_update(_event=None):
                suggestion = (command_suggestion(self.var_cmd.get())
                              if config.get_pref("ui_completion") else None)
                if suggestion:
                    cmd_suggest.config(text=f"→ {suggestion}   (Tab: accept)")
                    cmd_suggest.pack(fill="x", pady=(2, 0))
                else:
                    cmd_suggest.pack_forget()

            def cmd_accept(_event=None):
                suggestion = command_suggestion(self.var_cmd.get())
                if suggestion:
                    self.var_cmd.set(suggestion)
                cmd_update()
                return "break"

            def cmd_add(_event=None):
                command = self.var_cmd.get().strip()
                if not command:
                    return "break"
                stamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
                with open(logbook_dir / config.COMMANDS_FILENAME, "a",
                          encoding="utf-8") as handle:
                    handle.write(f"\n[{stamp}] {command}\n")
                self.var_cmd.set("")
                cmd_update()
                refresh_files()
                self._set_status("Command added to commandes.txt")
                self.after(2500, lambda: self._set_status("Ready"))
                return "break"

            cmd_entry.bind("<KeyRelease>", cmd_update)
            cmd_entry.bind("<Tab>", cmd_accept)
            cmd_entry.bind("<Return>", cmd_add)
            ttk.Button(left_inner, text="Add to commandes.txt",
                       style="Accent.TButton", command=cmd_add).pack(fill="x", pady=(6, 0))

            right = tk.Frame(pane, bg=theme.CARD, highlightthickness=1,
                             highlightbackground=theme.BORDER)
            pane.add(right, weight=2)
            right_inner = tk.Frame(right, bg=theme.CARD)
            right_inner.pack(fill="both", expand=True, padx=12, pady=12)
            head = tk.Frame(right_inner, bg=theme.CARD)
            head.pack(fill="x", pady=(0, 8))
            tk.Label(head, text=f"AI ASSISTANT — {self.ai.model}",
                     font=(theme.SANS_FAMILY, 9, "bold"),
                     bg=theme.CARD, fg=theme.ACCENT).pack(side="left")
            tk.Label(head, text="READ-ONLY", font=(theme.SANS_FAMILY, 7, "bold"),
                     bg=theme.CARD, fg=theme.MUTED).pack(side="right")
            chat_wrap = tk.Frame(right_inner, bg=theme.CARD)
            chat_wrap.pack(fill="both", expand=True)
            self.chat_text = tk.Text(chat_wrap, wrap="word", state="disabled",
                                     bg=theme.SURFACE, fg=theme.TEXT, relief="flat",
                                     padx=14, pady=12, insertbackground=theme.ACCENT,
                                     highlightthickness=1,
                                     highlightbackground=theme.BORDER,
                                     font=(theme.SANS_FAMILY, 10))
            chat_sb = ttk.Scrollbar(chat_wrap, orient="vertical",
                                    command=self.chat_text.yview)
            self.chat_text.pack(side="left", fill="both", expand=True)
            chat_sb.pack(side="left", fill="y")
            self.chat_text.configure(yscrollcommand=chat_sb.set)
            self.chat_text.tag_configure("who", foreground=theme.ACCENT,
                                         font=(theme.SANS_FAMILY, 8, "bold"))
            self.chat_text.tag_configure("err", foreground=theme.DANGER)
            self.chat_text.tag_configure("muted", foreground=theme.MUTED)

            entry_row = tk.Frame(right_inner, bg=theme.CARD)
            entry_row.pack(fill="x", pady=(10, 0))
            self.var_ai_entry = tk.StringVar()
            entry = ttk.Entry(entry_row, textvariable=self.var_ai_entry)
            entry.pack(side="left", fill="x", expand=True)
            entry.bind("<Return>", lambda _e: self._ai_send())
            ttk.Button(entry_row, text="Send  ⏎", style="Accent.TButton",
                       command=self._ai_send).pack(side="left", padx=(8, 0))

            if not OllamaAI.available():
                self._chat_system(
                    f"Ollama is not reachable on {config.OLLAMA_URL}.\n"
                    f"Start it with: ollama serve   then: ollama pull {self.ai.model}"
                )

        self._swap(build, nav_key="home")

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
        self.ai_history.append({"role": "user", "content": text})
        self.chat_text.config(state="normal")
        self._pending_index = self.chat_text.index("end-1c")
        self.chat_text.insert("end", "AI is thinking\n\n", "muted")
        self.chat_text.see("end")
        self.chat_text.config(state="disabled")
        self._set_status("AI working…", busy=True)
        self._start_thinking()
        threading.Thread(target=self._ai_worker, args=(text,), daemon=True).start()

    def _start_thinking(self):
        self._thinking = True
        self._thinking_dots = 0
        self._thinking_loop()

    def _thinking_loop(self):
        if not self._thinking:
            return
        self._thinking_dots = ((self._thinking_dots + 1) % 4
                               if config.get_pref("ui_animations") else 0)
        dots = "." * self._thinking_dots
        try:
            self.chat_text.config(state="normal")
            if self._pending_index:
                self.chat_text.delete(self._pending_index, "end")
            self.chat_text.insert("end", f"AI is thinking{dots}\n\n", "muted")
            self.chat_text.see("end")
            self.chat_text.config(state="disabled")
        except tk.TclError:
            self._thinking = False
            return
        self._thinking_job = self.after(380, self._thinking_loop)

    def _stop_thinking(self):
        self._thinking = False
        if self._thinking_job:
            try:
                self.after_cancel(self._thinking_job)
            except tk.TclError:
                pass
            self._thinking_job = None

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
        self._stop_thinking()
        self._set_status("Ready")
        stamp = dt.datetime.now().strftime("%H:%M")
        self.chat_text.config(state="normal")
        if self._pending_index:
            self.chat_text.delete(self._pending_index, "end")
        self.chat_text.insert("end", f"AI  ·  {stamp}\n", "who")
        self.chat_text.insert("end", f"{reply}\n\n", tags)
        self.chat_text.see("end")
        self.chat_text.config(state="disabled")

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
        self._set_status("Backing up…", busy=True)

        def worker():
            try:
                dest, report = backup.create_backup(key)
                message = (
                    f"Encrypted backup created:\n{dest}\n\n"
                    f"{report['total_files']} files, integrity check: {report['verify']}"
                )

                def done():
                    self._set_status("Backup done")
                    self.after(2500, lambda: self._set_status("Ready"))
                    messagebox.showinfo("Backup", message)

                self.after(0, done)
            except backup.BackupError as exc:
                def failed():
                    self._set_status("Backup failed")
                    self.after(2500, lambda: self._set_status("Ready"))
                    messagebox.showerror("Backup", str(exc))

                self.after(0, failed)

        threading.Thread(target=worker, daemon=True).start()


def main(mode=None):
    storage.ensure_month()
    config.BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    from .launchers import ensure_launchers
    ensure_launchers()
    app = App()
    if mode == "create":
        app.show_new_project()
    elif mode == "select":
        app.show_home()
    app.mainloop()
