"""Launchable helper files created inside the Important folder.

Four executable launchers are kept at the top of Important:

- ALONE.sh   standalone AI assistant (read-only, no chat saved)
- Create.sh  create a new project or logbook
- Select.sh  select the month and the logbook to work on
- Backup.sh  create an encrypted backup of Important
"""

import stat
from pathlib import Path

from . import config

SHEBANG = "#!/usr/bin/env bash\n"


def _launcher_scripts():
    repo = Path(__file__).resolve().parent.parent
    python = "python3"
    return {
        "ALONE.sh": (
            SHEBANG
            + f'cd "{repo}"\n'
            + f"exec {python} alone.py \"$@\"\n"
        ),
        "Create.sh": (
            SHEBANG
            + f'cd "{repo}"\n'
            + f"exec {python} main.py create \"$@\"\n"
        ),
        "Select.sh": (
            SHEBANG
            + f'cd "{repo}"\n'
            + f"exec {python} main.py select \"$@\"\n"
        ),
        "Backup.sh": (
            SHEBANG
            + f'cd "{repo}"\n'
            + 'if command -v x-terminal-emulator >/dev/null 2>&1; then\n'
            + f"    exec x-terminal-emulator -e {python} -m mcapp.save_cli\n"
            + 'elif command -v konsole >/dev/null 2>&1; then\n'
            + f"    exec konsole -e {python} -m mcapp.save_cli\n"
            + 'elif command -v gnome-terminal >/dev/null 2>&1; then\n'
            + f"    exec gnome-terminal -- {python} -m mcapp.save_cli\n"
            + "else\n"
            + f"    exec {python} -m mcapp.save_cli\n"
            + "fi\n"
        ),
    }


def ensure_launchers(app_dir=None):
    """Create or refresh the launchable files in the Important folder.

    Returns the list of launcher paths (existing or created).
    """
    app_dir = Path(app_dir or config.APP_DIR)
    app_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, content in _launcher_scripts().items():
        path = app_dir / name
        try:
            current = path.read_text(encoding="utf-8") if path.exists() else None
        except OSError:
            current = None
        if current != content:
            path.write_text(content, encoding="utf-8")
        path.chmod(
            path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
        )
        paths.append(path)
    return paths


def launcher_names():
    return sorted(_launcher_scripts())
