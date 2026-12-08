"""Interface graphique principale (Tkinter)."""

import datetime as dt
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import adminpanel, backup, config, sorter, storage
from .aiprovider import OllamaAI, AIError


def open_in_file_manager(path):
    subprocess.Popen(["xdg-open", str(path)])


def append_chat(path, role, text):
    who = "Utilisateur" if role == "user" else "IA"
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
        if line.startswith("## Utilisateur — "):
            flush()
            role = "user"
        elif line.startswith("## IA — "):
            flush()
            role = "assistant"
        elif role is not None:
            buffer.append(line)
    flush()
    return history


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Mains Courantes & Projets")
        self.geometry("920x640")
        self.var_month = tk.StringVar(value=storage.month_name())
        self.ai = None
        self.ai_history = []
        self._pending_index = None
        self._build_menu()
        self.show_home()

    # ---------- infrastructure ----------

    def _swap(self, builder):
        for child in self.winfo_children():
            if not isinstance(child, tk.Menu):
                child.destroy()
        frame = ttk.Frame(self, padding=16)
        frame.pack(fill="both", expand=True)
        builder(frame)

    def _build_menu(self):
        menu = tk.Menu(self)
        file_menu = tk.Menu(menu, tearoff=0)
        file_menu.add_command(label="Accueil", command=self.show_home)
        file_menu.add_command(label="Ouvrir le dossier des données", command=lambda: open_in_file_manager(config.APP_DIR))
        file_menu.add_separator()
        file_menu.add_command(label="Quitter", command=self.destroy)
        menu.add_cascade(label="Fichier", menu=file_menu)

        save_menu = tk.Menu(menu, tearoff=0)
        save_menu.add_command(label="Créer une sauvegarde chiffrée", command=self.do_backup)
        menu.add_cascade(label="Sauvegarde", menu=save_menu)

        admin_menu = tk.Menu(menu, tearoff=0)
        admin_menu.add_command(label="Panneau d'administration", command=lambda: adminpanel.AdminPanel(self))
        menu.add_cascade(label="Admin", menu=admin_menu)
        self.config(menu=menu)

    # ---------- accueil ----------

    def show_home(self):
        def build(frame):
            storage.ensure_month()
            months = [p.name for p in storage.list_months()]
            ttk.Label(frame, text="Mains Courantes & Projets", font=("", 16, "bold")).pack(pady=(0, 8))
            row = ttk.Frame(frame)
            row.pack(fill="x", pady=6)
            ttk.Label(row, text="Mois :").pack(side="left")
            combo = ttk.Combobox(row, textvariable=self.var_month, values=months, state="readonly")
            combo.pack(side="left", padx=8)
            ttk.Button(row, text="Actualiser", command=self.show_home).pack(side="left")

            buttons = ttk.Frame(frame)
            buttons.pack(pady=6)
            ttk.Button(buttons, text="Démarrer un projet", command=self.show_new_project).pack(side="left", padx=4)

            ttk.Label(frame, text=f"Projets du mois — {self.var_month.get()} :").pack(anchor="w", pady=(8, 2))
            listbox = tk.Listbox(frame)
            listbox.pack(fill="both", expand=True)
            for project in storage.list_projects(config.APP_DIR / self.var_month.get()):
                listbox.insert("end", project.name)
            ttk.Button(frame, text="Ouvrir le projet sélectionné", command=lambda: self._open_project(listbox)).pack(pady=8)

        self._swap(build)

    def _open_project(self, listbox):
        selection = listbox.curselection()
        if not selection:
            messagebox.showinfo("Projet", "Sélectionnez un projet dans la liste.")
            return
        name = listbox.get(selection[0])
        self.show_project(config.APP_DIR / self.var_month.get() / name)

    # ---------- projet ----------

    def show_new_project(self):
        def build(frame):
            ttk.Label(frame, text="Nouveau projet", font=("", 14, "bold")).pack(pady=(0, 10))
            variables = {
                "Nom du projet": tk.StringVar(),
                "Date de début": tk.StringVar(value=dt.date.today().isoformat()),
                "Description": tk.StringVar(),
                "Autres infos": tk.StringVar(),
            }
            for label, variable in variables.items():
                row = ttk.Frame(frame)
                row.pack(fill="x", pady=4)
                ttk.Label(row, text=label, width=16).pack(side="left")
                ttk.Entry(row, textvariable=variable).pack(side="left", fill="x", expand=True)

            def submit():
                name = variables["Nom du projet"].get().strip()
                if not name:
                    messagebox.showerror("Projet", "Le nom du projet est obligatoire.")
                    return
                month_dir = config.APP_DIR / self.var_month.get()
                project = storage.create_project(
                    month_dir, name,
                    variables["Date de début"].get().strip() or dt.date.today().isoformat(),
                    variables["Description"].get().strip(),
                    variables["Autres infos"].get().strip(),
                )
                self.show_project(project)

            ttk.Button(frame, text="Créer le projet", command=submit).pack(pady=12)

        self._swap(build)

    def show_project(self, project_dir):
        project_dir = Path(project_dir)

        def build(frame):
            ttk.Label(frame, text=f"Projet : {project_dir.name}", font=("", 14, "bold")).pack(anchor="w")
            ttk.Label(frame, text=f"infos.txt (obligatoire) — {project_dir / config.INFOS_FILENAME}").pack(anchor="w")
            infos = tk.Text(frame, height=7, wrap="word")
            infos.pack(fill="x", pady=6)
            infos.insert("1.0", storage.read_infos(project_dir))
            infos.config(state="disabled")

            ttk.Label(frame, text="Mains courantes :").pack(anchor="w", pady=(8, 2))
            listbox = tk.Listbox(frame)
            listbox.pack(fill="both", expand=True)
            for mc in storage.list_main_courantes(project_dir):
                listbox.insert("end", mc.name)

            buttons = ttk.Frame(frame)
            buttons.pack(pady=8)
            ttk.Button(buttons, text="Créer une main courante",
                       command=lambda: self.show_new_mc(project_dir)).pack(side="left", padx=4)

            def open_mc():
                selection = listbox.curselection()
                if not selection:
                    messagebox.showinfo("Main courante", "Sélectionnez une main courante.")
                    return
                self.show_mc(project_dir / listbox.get(selection[0]))

            ttk.Button(buttons, text="Ouvrir la main courante sélectionnée", command=open_mc).pack(side="left", padx=4)
            ttk.Button(buttons, text="Ouvrir le dossier", command=lambda: open_in_file_manager(project_dir)).pack(side="left", padx=4)

        self._swap(build)

    # ---------- main courante ----------

    def show_new_mc(self, project_dir):
        def build(frame):
            ttk.Label(frame, text="Nouvelle main courante", font=("", 14, "bold")).pack(pady=(0, 10))
            variables = {
                "Nom": tk.StringVar(),
                "Description": tk.StringVar(),
                "Autres infos": tk.StringVar(),
            }
            for label, variable in variables.items():
                row = ttk.Frame(frame)
                row.pack(fill="x", pady=4)
                ttk.Label(row, text=label, width=16).pack(side="left")
                ttk.Entry(row, textvariable=variable).pack(side="left", fill="x", expand=True)

            def submit():
                name = variables["Nom"].get().strip()
                if not name:
                    messagebox.showerror("Main courante", "Le nom est obligatoire.")
                    return
                try:
                    mc = storage.create_main_courante(
                        project_dir, name,
                        variables["Description"].get().strip(),
                        variables["Autres infos"].get().strip(),
                    )
                except storage.StorageError as exc:
                    messagebox.showerror("Main courante", str(exc))
                    return
                self.show_mc(mc)

            ttk.Button(frame, text="Créer", command=submit).pack(pady=12)

        self._swap(build)

    def show_mc(self, mc_dir):
        mc_dir = Path(mc_dir)
        self.ai = OllamaAI(mc_dir)
        self.ai_history = load_chat(mc_dir / config.CHAT_FILENAME)

        def build(frame):
            ttk.Label(frame, text=f"Main courante : {mc_dir.name}", font=("", 14, "bold")).pack(anchor="w")
            ttk.Label(frame, text=storage.read_infos(mc_dir), justify="left").pack(anchor="w", pady=(2, 6))

            body = ttk.Frame(frame)
            body.pack(fill="both", expand=True)

            left = ttk.LabelFrame(body, text="Fichiers de la main courante", padding=8)
            left.pack(side="left", fill="both", expand=True, padx=(0, 8))
            files_list = tk.Listbox(left)
            files_list.pack(fill="both", expand=True)

            def refresh_files():
                files_list.delete(0, "end")
                for path in sorted(mc_dir.rglob("*")):
                    if path.is_file():
                        files_list.insert("end", str(path.relative_to(mc_dir)))

            refresh_files()

            def attach():
                sources = filedialog.askopenfilenames(title="Ajouter des fichiers")
                added = []
                for source in sources:
                    try:
                        dest = sorter.attach_file(mc_dir, source)
                        added.append(str(dest.relative_to(mc_dir)))
                    except (OSError, ValueError) as exc:
                        messagebox.showerror("Pièce jointe", f"{source} : {exc}")
                refresh_files()
                if added:
                    messagebox.showinfo("Pièce jointe", "Tri automatique effectué :\n" + "\n".join(added))

            ttk.Button(left, text="Joindre des fichiers (tri automatique)", command=attach).pack(pady=6)
            ttk.Button(left, text="Ouvrir le dossier", command=lambda: open_in_file_manager(mc_dir)).pack()

            right = ttk.LabelFrame(body, text=f"IA locale ({self.ai.model}) — lecture seule", padding=8)
            right.pack(side="left", fill="both", expand=True)
            self.chat_text = tk.Text(right, wrap="word", state="disabled")
            self.chat_text.pack(fill="both", expand=True)
            entry_row = ttk.Frame(right)
            entry_row.pack(fill="x", pady=4)
            self.var_ai_entry = tk.StringVar()
            entry = ttk.Entry(entry_row, textvariable=self.var_ai_entry)
            entry.pack(side="left", fill="x", expand=True)
            entry.bind("<Return>", lambda _e: self._ai_send())
            ttk.Button(entry_row, text="Envoyer", command=self._ai_send).pack(side="left", padx=4)

            if not OllamaAI.available():
                self._chat_system(
                    f"Ollama est indisponible sur {config.OLLAMA_URL}.\n"
                    f"Lancez : ollama serve  puis  ollama pull {self.ai.model}"
                )
            for item in self.ai_history:
                self._chat_insert("Vous" if item["role"] == "user" else "IA", item["content"])

        self._swap(build)

    # ---------- chat IA ----------

    def _chat_insert(self, who, text):
        stamp = dt.datetime.now().strftime("%H:%M")
        self.chat_text.config(state="normal")
        self.chat_text.insert("end", f"\n— {who} ({stamp}) —\n{text}\n")
        self.chat_text.see("end")
        self.chat_text.config(state="disabled")

    def _chat_system(self, text):
        self.chat_text.config(state="normal")
        self.chat_text.insert("end", f"\n[info] {text}\n")
        self.chat_text.see("end")
        self.chat_text.config(state="disabled")

    def _ai_send(self):
        text = self.var_ai_entry.get().strip()
        if not text or self.ai is None:
            return
        self.var_ai_entry.set("")
        self._chat_insert("Vous", text)
        append_chat(self.ai.base_dir / config.CHAT_FILENAME, "user", text)
        self.ai_history.append({"role": "user", "content": text})
        self.chat_text.config(state="normal")
        self._pending_index = self.chat_text.index("end-1c")
        self.chat_text.insert("end", "\n— IA : …\n")
        self.chat_text.see("end")
        self.chat_text.config(state="disabled")
        threading.Thread(target=self._ai_worker, args=(text,), daemon=True).start()

    def _ai_worker(self, text):
        try:
            reply = self.ai.send(self.ai_history[:-1], text)
        except AIError as exc:
            reply = f"[erreur] {exc}"
        except Exception as exc:  # sécurité : ne jamais faire planter l'UI
            reply = f"[erreur] {type(exc).__name__} : {exc}"
        self.ai_history.append({"role": "assistant", "content": reply})
        self.after(0, lambda: self._ai_done(reply))

    def _ai_done(self, reply):
        stamp = dt.datetime.now().strftime("%H:%M")
        self.chat_text.config(state="normal")
        if self._pending_index:
            self.chat_text.delete(self._pending_index, "end")
        self.chat_text.insert("end", f"\n— IA ({stamp}) —\n{reply}\n")
        self.chat_text.see("end")
        self.chat_text.config(state="disabled")
        append_chat(self.ai.base_dir / config.CHAT_FILENAME, "assistant", reply)

    # ---------- sauvegarde ----------

    def do_backup(self):
        if not config.has_save_key():
            first = simpledialog.askstring(
                "Sauvegarde", "Première sauvegarde : choisissez une clé (phrase secrète) :",
                show="•")
            if not first:
                return
            confirm = simpledialog.askstring("Sauvegarde", "Confirmez la clé :", show="•")
            if first != confirm:
                messagebox.showerror("Sauvegarde", "Les clés diffèrent.")
                return
            key = config.set_save_key(first)
        else:
            passphrase = simpledialog.askstring("Sauvegarde", "Clé de sauvegarde :", show="•")
            if passphrase is None:
                return
            key = config.get_save_key(passphrase)
            if key is None:
                messagebox.showerror("Sauvegarde", "Clé incorrecte.")
                return
        try:
            dest, report = backup.create_backup(key)
        except backup.BackupError as exc:
            messagebox.showerror("Sauvegarde", str(exc))
            return
        messagebox.showinfo(
            "Sauvegarde",
            f"Sauvegarde chiffrée créée :\n{dest}\n\n"
            f"{report['total_files']} fichiers, vérification d'intégrité : {report['verify']}",
        )


def main():
    storage.ensure_month()
    config.BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    app = App()
    app.mainloop()
