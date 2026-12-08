"""Admin panel: authentication, temporary decryption, restore."""

import subprocess
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

from . import backup, config, theme


class AdminPanel(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Admin panel — Logbooks & Projects")
        self.geometry("800x560")
        self.minsize(680, 480)
        self.transient(master)
        theme.apply_theme(self)
        self.var_user = tk.StringVar()
        self.var_pwd = tk.StringVar()
        self.var_code = tk.StringVar()
        self.var_key = tk.StringVar()
        self._build_auth()

    def _build_auth(self):
        card = ttk.Frame(self, style="Card.TFrame", padding=28)
        card.place(relx=0.5, rely=0.5, anchor="center")
        ttk.Label(card, text="Administrator sign-in", style="CardTitle.TLabel",
                  font=(theme.SANS_FAMILY, 13, "bold")).pack(pady=(0, 16))
        for label, variable, secret in (
            ("User", self.var_user, False),
            ("Root password", self.var_pwd, True),
            ("6-digit code", self.var_code, True),
        ):
            self._field(card, label, variable, secret)
        ttk.Button(card, text="Sign in", style="Accent.TButton",
                   command=self._authenticate).pack(pady=(18, 0), fill="x")

    def _field(self, card, label, variable, secret):
        row = ttk.Frame(card, style="Card.TFrame")
        row.pack(fill="x", pady=5)
        ttk.Label(row, text=label, style="CardMuted.TLabel", width=18,
                  anchor="w").pack(side="left")
        entry = ttk.Entry(row, textvariable=variable, show="•" if secret else "")
        entry.pack(side="left", fill="x", expand=True)

    def _check_root_password(self, password):
        try:
            proc = subprocess.run(
                ["sudo", "-S", "-k", "whoami"],
                input=password + "\n",
                capture_output=True,
                text=True,
                timeout=10,
            )
        except (OSError, subprocess.SubprocessError):
            return False
        return proc.returncode == 0 and proc.stdout.strip() == "root"

    def _authenticate(self):
        code = self.var_code.get().strip()
        if not (code.isdigit() and len(code) == 6):
            messagebox.showerror("Admin", "The code must contain exactly 6 digits.",
                                 parent=self)
            return
        if not config.load_config().get("code_hash"):
            first = simpledialog.askstring(
                "Initial code", "No code defined yet. Choose a 6-digit code:",
                show="•", parent=self,
            )
            if not (first and first.isdigit() and len(first) == 6):
                return
            confirm = simpledialog.askstring("Initial code", "Confirm the code:",
                                             show="•", parent=self)
            if first != confirm:
                messagebox.showerror("Admin", "The codes do not match.", parent=self)
                return
            config.set_code(first)
        if not config.check_code(code):
            messagebox.showerror("Admin", "Invalid code.", parent=self)
            return
        if not self._check_root_password(self.var_pwd.get()):
            messagebox.showerror("Admin", "Invalid root password.", parent=self)
            return
        self._build_panel()

    def _clear(self):
        for child in self.winfo_children():
            child.destroy()

    def _build_panel(self):
        self._clear()
        body = ttk.Frame(self, padding=20)
        body.pack(fill="both", expand=True)

        card = ttk.Frame(body, style="Card.TFrame", padding=16)
        card.pack(fill="both", expand=True)
        ttk.Label(card, text="Admin panel", style="CardTitle.TLabel",
                  font=(theme.SANS_FAMILY, 13, "bold")).pack(anchor="w", pady=(0, 12))

        key_row = ttk.Frame(card, style="Card.TFrame")
        key_row.pack(fill="x", pady=(0, 10))
        ttk.Label(key_row, text="Backup key:", style="CardMuted.TLabel").pack(side="left")
        ttk.Entry(key_row, textvariable=self.var_key, show="•").pack(
            side="left", fill="x", expand=True, padx=(10, 0))

        ttk.Label(card, text="Available backups:", style="CardMuted.TLabel").pack(
            anchor="w", pady=(6, 2))
        tree_wrap = ttk.Frame(card, style="Card.TFrame")
        tree_wrap.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(tree_wrap, columns=("backup",), show="headings", height=10)
        self.tree.heading("backup", text="Backup")
        self.tree.column("backup", anchor="w")
        self.tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.tree.yview)
        sb.pack(side="left", fill="y")
        self.tree.configure(yscrollcommand=sb.set)
        for item in backup.list_backups():
            self.tree.insert("", "end", values=(item.name,))

        buttons = ttk.Frame(card, style="Card.TFrame")
        buttons.pack(fill="x", pady=(14, 0))
        ttk.Button(buttons, text="Decrypt temporarily",
                   command=self._decrypt_temp).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Randomize code",
                   command=self._randomize_code).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Restore (replace Important)",
                   style="Danger.TButton", command=self._restore).pack(side="right")

    def _selected_backup(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("Admin", "Select a backup in the list.", parent=self)
            return None
        return backup.list_backups()[self.tree.index(selection[0])]

    def _get_key(self):
        key = config.get_save_key(self.var_key.get())
        if key is None:
            messagebox.showerror("Admin", "Wrong backup key.", parent=self)
        return key

    def _decrypt_temp(self):
        item = self._selected_backup()
        if not item:
            return
        key = self._get_key()
        if key is None:
            return
        dest = Path(tempfile.mkdtemp(prefix="mcapp_view_")) / "Important"
        try:
            manifest = backup.decrypt_backup(item, key, dest)
        except backup.BackupError as exc:
            messagebox.showerror("Admin", str(exc), parent=self)
            return
        messagebox.showinfo(
            "Admin",
            f"Decrypted in a temporary environment:\n{dest}\n"
            f"{manifest['total_files']} files verified (read-only).",
            parent=self,
        )
        self._open_viewer(dest)

    def _open_viewer(self, root_dir):
        viewer = tk.Toplevel(self)
        viewer.title(f"Read-only view — {root_dir}")
        viewer.geometry("720x480")
        theme.apply_theme(viewer)
        body = ttk.Frame(viewer, padding=12)
        body.pack(fill="both", expand=True)
        pane = ttk.PanedWindow(body, orient="horizontal")
        pane.pack(fill="both", expand=True)

        left = ttk.Frame(pane, style="Card.TFrame", padding=8)
        pane.add(left, weight=1)
        tree_wrap = ttk.Frame(left, style="Card.TFrame")
        tree_wrap.pack(fill="both", expand=True)
        tree = ttk.Treeview(tree_wrap, columns=("path",), show="headings", height=14)
        tree.heading("path", text="File")
        tree.column("path", anchor="w")
        tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(tree_wrap, orient="vertical", command=tree.yview)
        sb.pack(side="left", fill="y")
        tree.configure(yscrollcommand=sb.set)
        for path in sorted(Path(root_dir).rglob("*")):
            if path.is_file():
                tree.insert("", "end", values=(str(path.relative_to(root_dir)),))

        right = ttk.Frame(pane, style="Card.TFrame", padding=8)
        pane.add(right, weight=2)
        text = tk.Text(right, state="disabled", wrap="none", bg=theme.SURFACE,
                       fg=theme.TEXT, relief="flat", padx=10, pady=8,
                       insertbackground=theme.TEXT, highlightthickness=0,
                       font=(theme.MONO_FAMILY, 9))
        text.pack(fill="both", expand=True)

        def show(_event=None):
            selection = tree.selection()
            if not selection:
                return
            path = Path(root_dir) / tree.item(selection[0], "values")[0]
            text.config(state="normal")
            text.delete("1.0", "end")
            try:
                if path.stat().st_size <= 200_000:
                    text.insert("1.0", path.read_text(encoding="utf-8", errors="replace"))
                else:
                    text.insert("1.0", "(file too large for preview)")
            except OSError as exc:
                text.insert("1.0", f"Cannot read file: {exc}")
            text.config(state="disabled")

        tree.bind("<<TreeviewSelect>>", show)

    def _restore(self):
        item = self._selected_backup()
        if not item:
            return
        if not messagebox.askyesno(
            "Admin",
            "Replace the whole Important folder with this backup?\n"
            "The old folder is kept as Important.old-<date>.",
            parent=self,
        ):
            return
        key = self._get_key()
        if key is None:
            return
        try:
            result = backup.restore(key, item)
        except backup.BackupError as exc:
            messagebox.showerror("Admin", str(exc), parent=self)
            return
        messagebox.showinfo(
            "Admin",
            f"Restore completed: {result['files']} files verified.\n"
            f"Old folder kept: {result['old']}",
            parent=self,
        )

    def _randomize_code(self):
        if not messagebox.askyesno("Admin", "Generate a new 6-digit code?", parent=self):
            return
        code = config.randomize_code()
        messagebox.showinfo(
            "Admin",
            f"New code (write it down, it will not be shown again):\n\n{code}",
            parent=self,
        )
