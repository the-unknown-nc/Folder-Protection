"""Panneau d'administration : authentification, décryptage temporaire, restauration."""

import subprocess
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

from . import backup, config


class AdminPanel(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Admin panel — Mains Courantes")
        self.geometry("760x520")
        self.transient(master)
        self.var_user = tk.StringVar()
        self.var_pwd = tk.StringVar()
        self.var_code = tk.StringVar()
        self.var_key = tk.StringVar()
        self._build_auth()

    def _build_auth(self):
        frame = ttk.Frame(self, padding=24)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Connexion administrateur", font=("", 14, "bold")).pack(pady=(0, 16))
        rows = [
            ("Utilisateur", self.var_user, False),
            ("Mot de passe root", self.var_pwd, True),
            ("Code à 6 chiffres", self.var_code, True),
        ]
        for label, variable, secret in rows:
            row = ttk.Frame(frame)
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=label, width=20).pack(side="left")
            entry = ttk.Entry(row, textvariable=variable, show="•" if secret else "")
            entry.pack(side="left", fill="x", expand=True)
        ttk.Button(frame, text="Se connecter", command=self._authenticate).pack(pady=16)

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
            messagebox.showerror("Admin", "Le code doit contenir exactement 6 chiffres.", parent=self)
            return
        if not config.load_config().get("code_hash"):
            first = simpledialog.askstring(
                "Code initial", "Aucun code défini. Choisissez un code à 6 chiffres :",
                show="•", parent=self,
            )
            if not (first and first.isdigit() and len(first) == 6):
                return
            confirm = simpledialog.askstring("Code initial", "Confirmez le code :", show="•", parent=self)
            if first != confirm:
                messagebox.showerror("Admin", "Les codes diffèrent.", parent=self)
                return
            config.set_code(first)
        if not config.check_code(code):
            messagebox.showerror("Admin", "Code invalide.", parent=self)
            return
        if not self._check_root_password(self.var_pwd.get()):
            messagebox.showerror("Admin", "Mot de passe root invalide.", parent=self)
            return
        self._build_panel()

    def _clear(self):
        for child in self.winfo_children():
            child.destroy()

    def _build_panel(self):
        self._clear()
        frame = ttk.Frame(self, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Panneau d'administration", font=("", 14, "bold")).pack(pady=(0, 8))

        key_row = ttk.Frame(frame)
        key_row.pack(fill="x", pady=4)
        ttk.Label(key_row, text="Clé de sauvegarde :").pack(side="left")
        ttk.Entry(key_row, textvariable=self.var_key, show="•").pack(side="left", fill="x", expand=True, padx=8)

        ttk.Label(frame, text="Sauvegardes disponibles :").pack(anchor="w", pady=(8, 2))
        self.listbox = tk.Listbox(frame, height=10)
        self.listbox.pack(fill="both", expand=True)
        for item in backup.list_backups():
            self.listbox.insert("end", item.name)

        buttons = ttk.Frame(frame)
        buttons.pack(pady=10)
        ttk.Button(buttons, text="Décrypter temporairement", command=self._decrypt_temp).pack(side="left", padx=4)
        ttk.Button(buttons, text="Restaurer (remplacer Important)", command=self._restore).pack(side="left", padx=4)
        ttk.Button(buttons, text="Randomiser le code", command=self._randomize_code).pack(side="left", padx=4)

    def _selected_backup(self):
        selection = self.listbox.curselection()
        if not selection:
            messagebox.showinfo("Admin", "Sélectionnez une sauvegarde.", parent=self)
            return None
        return backup.list_backups()[selection[0]]

    def _get_key(self):
        key = config.get_save_key(self.var_key.get())
        if key is None:
            messagebox.showerror("Admin", "Clé de sauvegarde incorrecte.", parent=self)
        return key

    def _decrypt_temp(self):
        item = self._selected_backup()
        if not item:
            return
        key = self._get_key()
        if key is None:
            return
        dest = Path(tempfile.mkdtemp(prefix="mcapp_vue_")) / "Important"
        try:
            manifest = backup.decrypt_backup(item, key, dest)
        except backup.BackupError as exc:
            messagebox.showerror("Admin", str(exc), parent=self)
            return
        messagebox.showinfo(
            "Admin",
            f"Décrypté dans un environnement temporaire :\n{dest}\n"
            f"{manifest['total_files']} fichiers vérifiés (lecture seule).",
            parent=self,
        )
        self._open_viewer(dest)

    def _open_viewer(self, root_dir):
        viewer = tk.Toplevel(self)
        viewer.title(f"Lecture seule — {root_dir}")
        viewer.geometry("640x420")
        listbox = tk.Listbox(viewer)
        listbox.pack(side="left", fill="both", expand=True)
        text = tk.Text(viewer, state="disabled", wrap="none")
        text.pack(side="left", fill="both", expand=True)
        for path in sorted(Path(root_dir).rglob("*")):
            if path.is_file():
                listbox.insert("end", str(path.relative_to(root_dir)))

        def show(_event=None):
            selection = listbox.curselection()
            if not selection:
                return
            path = Path(root_dir) / listbox.get(selection[0])
            text.config(state="normal")
            text.delete("1.0", "end")
            try:
                if path.stat().st_size <= 200_000:
                    text.insert("1.0", path.read_text(encoding="utf-8", errors="replace"))
                else:
                    text.insert("1.0", "(fichier trop volumineux pour l'aperçu)")
            except OSError as exc:
                text.insert("1.0", f"Lecture impossible : {exc}")
            text.config(state="disabled")

        listbox.bind("<<ListboxSelect>>", show)

    def _restore(self):
        item = self._selected_backup()
        if not item:
            return
        if not messagebox.askyesno(
            "Admin",
            "Remplacer tout le dossier Important par cette sauvegarde ?\n"
            "L'ancien dossier sera conservé sous Important.ancien-<date>.",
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
            f"Restauration terminée : {result['files']} fichiers vérifiés.\n"
            f"Ancien dossier conservé : {result['ancien']}",
            parent=self,
        )

    def _randomize_code(self):
        if not messagebox.askyesno("Admin", "Générer un nouveau code à 6 chiffres ?", parent=self):
            return
        code = config.randomize_code()
        messagebox.showinfo("Admin", f"Nouveau code (notez-le, il ne sera plus affiché) :\n\n{code}", parent=self)
