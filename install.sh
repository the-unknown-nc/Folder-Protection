#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
echo "=== Installation — Logbooks & Projects ==="

if command -v apt-get >/dev/null 2>&1; then
    sudo apt-get update -y
    sudo apt-get install -y python3-tk python3-pip || true
fi

python3 -m pip install --user -r requirements.txt

mkdir -p "$HOME/Desktop/Important" "$HOME/Documents/Backsave"

echo
echo "Local AI (recommended):"
echo "  1. Install Ollama:  curl -fsSL https://ollama.com/install.sh | sh"
echo "  2. Pull the model:  ollama pull huihui_ai/qwen3-abliterated:4b"
echo
python3 -c "from mcapp.launchers import ensure_launchers; ensure_launchers()" \
    && echo "Launchers created in ~/Desktop/Important (ALONE.sh, Create.sh, Select.sh, Backup.sh)"
echo
echo "Run the app with:  ./lancer.sh"
echo "Command-line backup:  python3 -m mcapp.save_cli"
