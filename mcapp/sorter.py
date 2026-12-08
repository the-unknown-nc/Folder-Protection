"""Automatic sorting of attachments inside a logbook."""

import datetime as dt
import shutil
from pathlib import Path

from . import config

CATEGORIES = {
    "images": {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg", ".tiff", ".ico"},
    "audio": {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac", ".wma", ".opus", ".mid", ".midi"},
    "video": {".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv", ".wmv", ".m4v"},
    "scripts": {".py", ".sh", ".bash", ".js", ".ts", ".pl", ".rb", ".ps1", ".lua", ".php"},
    "commandes": {".txt", ".log"},
}


def classify(path):
    ext = Path(path).suffix.lower()
    for category, exts in CATEGORIES.items():
        if ext in exts:
            return category
    return "others"


def _unique_dest(folder, name):
    dest = folder / name
    stem, suffix = dest.stem, dest.suffix
    i = 1
    while dest.exists():
        dest = folder / f"{stem}_{i}{suffix}"
        i += 1
    return dest


def attach_file(logbook_dir, src):
    """Copy an attachment to its sorted destination. Returns the created path."""
    logbook_dir = Path(logbook_dir)
    src = Path(src)
    if not src.is_file():
        raise FileNotFoundError(f"File not found: {src}")
    category = classify(src)
    if category == "commandes":
        dest = logbook_dir / config.COMMANDS_FILENAME
        content = src.read_text(encoding="utf-8", errors="replace")
        stamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
        with open(dest, "a", encoding="utf-8") as handle:
            handle.write(f"\n\n===== {src.name} ({stamp}) =====\n{content}\n")
        return dest
    folder = logbook_dir / category
    folder.mkdir(exist_ok=True)
    dest = _unique_dest(folder, src.name)
    shutil.copy2(src, dest)
    return dest
