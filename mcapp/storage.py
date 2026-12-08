"""Dossiers mensuels automatiques, projets et mains courantes."""

import datetime as dt
import re
import unicodedata
from pathlib import Path

from . import config


class StorageError(Exception):
    pass


MONTHS = [
    "Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
    "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre",
]


def month_name(d=None):
    d = d or dt.date.today()
    return f"{MONTHS[d.month - 1]} {d.year}"


def slugify(text):
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text or "sans-nom"


def ensure_month(d=None):
    path = config.APP_DIR / month_name(d)
    path.mkdir(parents=True, exist_ok=True)
    return path


def list_months():
    if not config.APP_DIR.exists():
        return []
    return sorted(p for p in config.APP_DIR.iterdir() if p.is_dir())


def list_projects(month_dir):
    if not Path(month_dir).exists():
        return []
    return sorted(p for p in Path(month_dir).iterdir() if p.is_dir())


def list_main_courantes(project_dir):
    if not Path(project_dir).exists():
        return []
    return sorted(p for p in Path(project_dir).iterdir() if p.is_dir())


def write_infos(directory, fields):
    lines = [f"{key} : {value}" for key, value in fields.items() if str(value).strip()]
    (Path(directory) / config.INFOS_FILENAME).write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


def read_infos(directory):
    infos = Path(directory) / config.INFOS_FILENAME
    if not infos.exists():
        return ""
    return infos.read_text(encoding="utf-8", errors="replace")


def _unique_dir(parent, name):
    dest = Path(parent) / name
    i = 1
    while dest.exists():
        dest = Path(parent) / f"{name}_{i}"
        i += 1
    return dest


def create_project(month_dir, name, date_debut, description="", autres=""):
    month_dir = Path(month_dir)
    month_dir.mkdir(parents=True, exist_ok=True)
    project = _unique_dir(month_dir, slugify(name))
    project.mkdir()
    today = dt.date.today().isoformat()
    write_infos(project, {
        "Nom du projet": name,
        "Date de création": today,
        "Date de début": date_debut,
        "Description": description,
        "Autres infos": autres,
    })
    return project


def create_main_courante(project_dir, name, description="", autres=""):
    project_dir = Path(project_dir)
    if not (project_dir / config.INFOS_FILENAME).exists():
        raise StorageError(
            "infos.txt est obligatoire dans le projet : aucune main courante ne peut "
            "être créée sans ce fichier."
        )
    today = dt.date.today().isoformat()
    mc = _unique_dir(project_dir, f"{slugify(name)}-{today}")
    mc.mkdir()
    write_infos(mc, {
        "Nom de la main courante": name,
        "Projet": project_dir.name,
        "Date de création": today,
        "Description": description,
        "Autres infos": autres,
    })
    return mc
