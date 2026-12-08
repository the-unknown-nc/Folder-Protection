"""Non-GUI tests for the spec-gaps fixes.

Run:  python3 test/test_spec.py
"""
import datetime as dt
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="mcapp-test-"))
os.environ["MCAPP_DESKTOP"] = str(TMP / "Desktop")
os.environ["MCAPP_CONFIG_DIR"] = str(TMP / "config")
os.environ["MCAPP_BACKUP_DIR"] = str(TMP / "Backsave")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcapp import config, sorter, storage  # noqa: E402
from mcapp.launchers import ensure_launchers, launcher_names  # noqa: E402
from mcapp.aiprovider import OllamaAI, AIError, strip_think, TOOL_RE  # noqa: E402
from mcapp.commands import command_suggestion  # noqa: E402

# --- default model per the specification ---
assert config.DEFAULT_MODEL == "huihui_ai/qwen3-abliterated:4b"

# --- audio category ---
assert sorter.classify("song.mp3") == "audio"
assert sorter.classify("capture.wav") == "audio"
assert sorter.classify("voice.flac") == "audio"
assert sorter.classify("photo.png") == "images"
assert sorter.classify("clip.mp4") == "video"
assert sorter.classify("tool.py") == "scripts"
assert sorter.classify("notes.txt") == "commandes"

logbook = TMP / "Desktop" / "Important" / "December 2026" / "proj" / "lb-1"
logbook.mkdir(parents=True)
audio_src = TMP / "song.mp3"
audio_src.write_bytes(b"ID3")
dest = sorter.attach_file(logbook, audio_src)
assert dest.parent == logbook / "audio" and dest.exists()
dest2 = sorter.attach_file(logbook, audio_src)
assert dest2.name == "song_1.mp3", dest2.name

# --- launchers in Important ---
paths = ensure_launchers()
app_dir = TMP / "Desktop" / "Important"
assert [p.name for p in sorted(paths)] == ["ALONE.sh", "Backup.sh", "Create.sh", "Select.sh"]
alone = app_dir / "ALONE.sh"
content = alone.read_text()
assert "alone.py" in content and content.startswith("#!/usr/bin/env bash")
assert os.access(alone, os.X_OK), "launcher must be executable"
assert (app_dir / "Create.sh").read_text().count("main.py create") == 1
assert (app_dir / "Select.sh").read_text().count("main.py select") == 1
assert "save_cli" in (app_dir / "Backup.sh").read_text()
# idempotent
ensure_launchers()
assert len(list(app_dir.glob("*.sh"))) == 4

# --- last logbook tracking ---
last = logbook
config.set_last_logbook(last)
assert config.get_last_logbook() == last
os.remove(last / "x") if False else None
assert config.get_last_logbook() is not None
config.set_last_logbook(TMP / "Desktop" / "Important" / "ghost")
assert config.get_last_logbook() is None, "missing folder must not be recommended"

# --- AI tools: FIND and DATE (read-only) ---
month = config.APP_DIR / "December 2026"
project = month / "SI" / "Server infiltration"
(project / "video").mkdir(parents=True)
(project / "infos.txt").write_text("Project name : Server infiltration\n")
(project / "video" / "clip.mp4").write_bytes(b"x")
ai = OllamaAI(config.APP_DIR)
out = ai._tool_find("server infiltration")
assert "December 2026/SI/Server infiltration" in out, out
assert "[D]" in out
assert ai._tool_find("zzz-nothing") == "No file or folder matching 'zzz-nothing' found."

today = dt.date.today()
out = ai._tool_date(today.isoformat())
assert "infos.txt" in out and "clip.mp4" in out, out
assert ai._tool_date("16-12-2026") == "Invalid date format: use YYYY-MM-DD."
assert ai._tool_date("1999-01-01") == "No file dated 1999-01-01 found."

# path confinement still enforced
try:
    ai._tool_read("../../etc/passwd")
    raise SystemExit("path escape not blocked")
except AIError:
    pass

# --- tool regex ---
assert [m[0] for m in TOOL_RE.findall("[FIND:infiltration] [DATE:2026-12-16]")] == ["FIND", "DATE"]

# --- strip_think ---
assert strip_think("<thinkReasoning</thinkAnswer") == "Answer"
assert strip_think("ok<thinkabc") == "ok"
assert strip_think("clean") == "clean"

# --- command completion ---
assert command_suggestion("nm") == "nmap -p- "
assert command_suggestion("NM") == "nmap -p- "
assert command_suggestion("nmap") == "nmap -sV -p- "
assert command_suggestion("sql") == "sqlmap -u http://target/page --forms --batch"
assert command_suggestion("nmap -sV") is None
assert command_suggestion("") is None
assert command_suggestion("zzz") is None

# --- storage still enforces mandatory infos.txt ---
project_ok = month / "SI" / "with-infos"
project_ok.mkdir(parents=True)
storage.write_infos(project_ok, {"Project name": "x"})
lb = storage.create_logbook(project_ok, "day one")
assert (lb / "infos.txt").exists()
project_no_infos = month / "SI" / "no-infos"
project_no_infos.mkdir(parents=True, exist_ok=True)
try:
    storage.create_logbook(project_no_infos, "x")
    raise SystemExit("infos.txt guard failed")
except storage.StorageError:
    pass

print("OK: all spec tests pass")
