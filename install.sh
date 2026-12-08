#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
echo "=== Installation — Mains Courantes & Projets ==="

if command -v apt-get >/dev/null 2>&1; then
    sudo apt-get update -y
    sudo apt-get install -y python3-tk python3-pip || true
fi

python3 -m pip install --user -r requirements.txt

mkdir -p "$HOME/Desktop/Important" "$HOME/Documents/Backsave"

echo
echo "IA locale (recommandé) :"
echo "  1. Installez Ollama :  curl -fsSL https://ollama.com/install.sh | sh"
echo "  2. Téléchargez le modèle :  ollama pull qwen3:4b"
echo
echo "Lancement :  ./lancer.sh"
echo "Sauvegarde en ligne de commande :  python3 -m mcapp.save_cli"
