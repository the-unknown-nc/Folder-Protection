# Logbooks & Projects

Desktop application for **Kali Linux**: logbook and project management,
automatic monthly folders, automatic attachment sorting, local read-only AI,
encrypted backup and admin panel.

## Installation

```bash
./install.sh
```

The script installs the Python dependencies (`cryptography`, `requests`) and
`python3-tk`, then creates the folders:

- `~/Desktop/Important` — all application data
- `~/Documents/Backsave` — encrypted backups

### Local AI (optional but recommended)

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull huihui_ai/qwen3-abliterated:4b
```

The application uses the standard **Qwen 3** model through Ollama by default.
Any model you have pulled can be used instead — see Troubleshooting below.

## Running

```bash
./lancer.sh              # home screen
python3 main.py create   # new project / logbook screen
python3 main.py select   # month + logbook selection screen
python3 alone.py         # standalone AI assistant (ALONE)
```

Four executable launchers are also kept inside `~/Desktop/Important`
(recreated automatically at every launch and by `install.sh`):

| Launcher | Purpose |
|---|---|
| `ALONE.sh` | standalone AI assistant — read-only, no chat ever saved |
| `Create.sh` | create a new project or logbook |
| `Select.sh` | select the month and the logbook (the last touched one is recommended) |
| `Backup.sh` | encrypted backup in a terminal |

The home screen highlights the **last touched logbook** as a recommendation.
Inside a logbook, the **Commands** box completes common commands while you
type (for example `nm` suggests `nmap -p-` in a dark-grey overlay; press
`Tab` to accept, `Enter` to append the command to `commandes.txt`).

## How it works

### Automatic monthly folders

The first launch of a month automatically creates its folder in
`~/Desktop/Important` (e.g. `December 2026`, then `January 2027` next month).
Everything created (project, logbook, attachment) goes into the selected month.

### Projects

"New project" asks for: name, start date (creation date added automatically),
description and other info. This information is written to `infos.txt`,
**mandatory** in every project.

### Logbooks

Open a project from the home screen; a logbook can then be created (name,
description, other info). Without `infos.txt` in the project, no logbook can be
created. The logbook gets its own `infos.txt`.

Typical layout:

```
December 2026
└── my-project
    ├── infos.txt          (mandatory)
    └── logbook-name-2026-12-07
        ├── infos.txt
        ├── scripts/       (optional)
        ├── images/        (optional)
        ├── audio/         (optional)
        ├── video/         (optional)
        └── commandes.txt  (optional)
```

### Automatic attachment sorting

"Attach files" sorts every file by extension:

| Extension | Destination |
|---|---|
| png, jpg, jpeg, gif, webp, bmp, svg, tiff, ico | `images/` |
| mp3, wav, flac, ogg, m4a, aac, wma, opus, mid, midi | `audio/` |
| mp4, mkv, avi, mov, webm, flv, wmv, m4v | `video/` |
| py, sh, bash, js, ts, pl, rb, ps1, lua, php | `scripts/` |
| txt, log | appended to `commandes.txt` |
| others | `others/` |

The folder is created on the first attachment; the next ones are added there
(automatic renaming on name conflict).

### Integrated AI

Every logbook has an AI chat area, also available standalone through
`ALONE.sh` (or `python3 alone.py`) over the whole `Important` tree.
Guarantees:

- **Read-only**: the AI can never create, modify or delete a file.
- **No chat is ever saved**: the conversation lives only in the open session.
- **Web access** via the `[WEB:url]` command. If a site refuses, the returned
  message says so: the site blocks, not the script.
- **Files and search**: `[LIST:path]`, `[READ:path]`, `[FIND:query]` (find a
  file or folder by name, e.g. "find the file Server infiltration"),
  `[DATE:YYYY-MM-DD]` (list everything dated on that day with its project).
- Nothing is sent anywhere except to Ollama locally (`127.0.0.1`) and to the
  websites the AI visits on demand.

### Encrypted backup

Menu **Backup → Create encrypted backup**, or from the command line:

```bash
python3 -m mcapp.save_cli
```

- The first backup asks for a **key (passphrase)** chosen by the user; it is
  stored as a derived verifier (PBKDF2-HMAC-SHA256, 480,000 iterations), never
  in clear text.
- The `Important` folder is compressed then **encrypted** (Fernet/AES) into
  `~/Documents/Backsave/save_<date>.mcbackup`: nothing is readable in place.
- Every backup contains a manifest (paths, sizes, SHA-256 hashes) and is
  **read back and verified** after writing; on failure the file is deleted and
  the backup is cancelled.

### Admin panel

Menu **Admin → Admin panel**:

1. Authentication: user + **root password** (verified through `sudo`) +
   **6-digit code** (set at first launch, stored hashed).
2. **Temporary decryption**: the selected backup is extracted into a temporary
   folder, browsable read-only.
3. **Randomize code**: generates a new 6-digit code (shown only once).
4. **Restore (replace Important)**: verifies every decrypted file, then
   replaces the `Important` folder. The old folder is kept as
   `Important.old-<date>` until the restore is confirmed — **no file is lost**.

## Choosing the AI model

The model is read from `~/.config/mcapp/config.json` (default:
`huihui_ai/qwen3-abliterated:4b`):

```json
{
  "model": "huihui_ai/qwen3-abliterated:4b",
  "think": false
}
```

- `model`: any model available in your local Ollama (`ollama list`).
- `think`: set to `false` to disable the model's reasoning output (equivalent
  to `--think=false` on the command line). `<think` blocks are always
  stripped from the answers shown in the chat.

## Troubleshooting

**`Model '...' not found in Ollama` (HTTP 404)** — the model name configured
for the app is not pulled. Either run `ollama pull <model>`, or set `"model"`
in `~/.mcapp` config (above) to a model from `ollama list`.

**`Ollama unreachable` (connection refused)** — the Ollama server is not
running. Start it with `ollama serve` (or the desktop app), then retry.

## Code layout

```
main.py                 entry point (modes: create, select)
alone.py                standalone AI assistant (ALONE)
lancer.sh               launcher
install.sh              installer (also creates the Important launchers)
mcapp/
├── config.py           paths, configuration, save key, last logbook
├── storage.py          monthly folders, projects, logbooks
├── sorter.py           automatic attachment sorting (incl. audio/)
├── launchers.py        ALONE.sh / Create.sh / Select.sh / Backup.sh
├── backup.py           encrypted backup, verification, restore
├── aiprovider.py       local AI (Ollama) read-only + web + search
├── adminpanel.py       admin panel
├── save_cli.py         command-line backup
├── theme.py            futuristic dark theme (ttk styles)
└── gui.py              graphical interface
```
