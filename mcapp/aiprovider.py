"""Assistant IA local (Ollama) : lecture seule des fichiers + accès web.

L'IA ne peut ni créer, ni modifier, ni supprimer de fichiers. Les chemins sont
confinés au dossier de travail. L'accès web est direct : si un site refuse, le
message renvoyé indique que c'est le site qui bloque, pas le script.
"""

import re
from pathlib import Path

import requests

from . import config


class AIError(Exception):
    pass


TOOL_RE = re.compile(r"\[(LISTE|LIRE|WEB)\s*:\s*([^\]]+)\]", re.IGNORECASE)

SYSTEM_PROMPT = """Tu es un assistant intégré à une application de mains courantes et de projets.
Règles strictes :
- Tu ne modifies, ne crées et ne supprimes JAMAIS de fichiers : tu es en lecture seule.
- Pour consulter les fichiers du dossier de travail, émets une commande sur sa propre ligne :
  [LISTE:chemin_relatif] pour lister un dossier
  [LIRE:chemin_relatif] pour lire un fichier texte
- Pour consulter internet, émets : [WEB:https://exemple.com]
- Après avoir émis des commandes, arrête-toi et attends les résultats ; ils te seront
  renvoyés entre balises <résultat>. Ne les invente jamais.
- Quand tu as assez d'informations, réponds en français, de façon concise et claire."""

MAX_READ_SIZE = 200_000
MAX_FILE_CHARS = 8_000
MAX_WEB_CHARS = 6_000


class OllamaAI:
    def __init__(self, base_dir, model=None, url=None):
        self.base_dir = Path(base_dir).resolve()
        self.model = model or config.load_config().get("model", config.DEFAULT_MODEL)
        self.url = (url or config.OLLAMA_URL).rstrip("/")

    @classmethod
    def available(cls, url=None):
        url = (url or config.OLLAMA_URL).rstrip("/")
        try:
            return requests.get(f"{url}/api/tags", timeout=2).ok
        except requests.RequestException:
            return False

    def _safe_path(self, raw):
        path = (self.base_dir / raw.strip()).resolve()
        if path != self.base_dir and self.base_dir not in path.parents:
            raise AIError("Chemin hors du dossier de travail : accès refusé.")
        return path

    def _tool_liste(self, raw):
        path = self._safe_path(raw)
        if not path.exists():
            return f"Dossier introuvable : {raw}"
        if path.is_file():
            return f"[F] {path.name}"
        items = sorted(path.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
        if not items:
            return "(dossier vide)"
        return "\n".join(
            f"[{'F' if item.is_file() else 'D'}] {item.name}" for item in items
        )

    def _tool_lire(self, raw):
        path = self._safe_path(raw)
        if not path.is_file():
            return f"Fichier introuvable : {raw}"
        if path.stat().st_size > MAX_READ_SIZE:
            return "Fichier trop volumineux (lecture limitée à 200 Ko)."
        try:
            return path.read_text(encoding="utf-8", errors="replace")[:MAX_FILE_CHARS]
        except OSError as exc:
            return f"Lecture impossible : {exc}"

    def _tool_web(self, raw):
        url = raw.strip()
        if not url.startswith(("http://", "https://")):
            return "URL invalide : commence par http:// ou https://"
        try:
            response = requests.get(
                url,
                timeout=15,
                allow_redirects=True,
                headers={"User-Agent": "Mozilla/5.0 (mcapp-assistant)"},
            )
        except requests.RequestException as exc:
            return (
                f"Le site a bloqué ou est injoignable ({type(exc).__name__}). "
                "Le script fonctionne : c'est le site qui refuse l'accès."
            )
        ctype = response.headers.get("content-type", "")
        if "html" in ctype or "text" in ctype or ctype == "":
            body = response.text
        else:
            return f"Contenu non textuel ({ctype}), {len(response.content)} octets reçus."
        return f"HTTP {response.status_code}\n{body[:MAX_WEB_CHARS]}"

    def _run_tools(self, text):
        results = []
        for name, argument in TOOL_RE.findall(text):
            argument = argument.strip()
            try:
                if name.upper() == "LISTE":
                    result = self._tool_liste(argument)
                elif name.upper() == "LIRE":
                    result = self._tool_lire(argument)
                else:
                    result = self._tool_web(argument)
            except AIError as exc:
                result = str(exc)
            results.append((f"[{name.upper()}:{argument}]", result))
        return results

    def send(self, history, user_text, max_rounds=4):
        """Envoie un message, exécute les commandes de l'IA, renvoie la réponse finale."""
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages += [dict(item) for item in history]
        messages.append({"role": "user", "content": user_text})
        content = ""
        for _ in range(max_rounds):
            try:
                response = requests.post(
                    f"{self.url}/api/chat",
                    json={"model": self.model, "messages": messages, "stream": False},
                    timeout=300,
                )
                response.raise_for_status()
            except requests.RequestException as exc:
                raise AIError(
                    f"Ollama injoignable ({exc}). Lancez : ollama serve, puis "
                    f"ollama pull {self.model}"
                )
            content = response.json().get("message", {}).get("content", "").strip()
            tool_results = self._run_tools(content)
            if not tool_results:
                return content
            rendered = "\n\n".join(
                f"<commande>{command}</commande>\n<résultat>\n{result}\n</résultat>"
                for command, result in tool_results
            )
            messages.append({"role": "assistant", "content": content})
            messages.append({
                "role": "user",
                "content": (
                    "Résultats de tes commandes :\n"
                    f"{rendered}\n\n"
                    "Continue et réponds à ma question initiale."
                ),
            })
        return content
