"""Local AI assistant (Ollama): read-only file access plus web access.

The AI can never create, modify or delete files. Paths are confined to the
working directory. Web access is direct: if a site refuses, the returned
message states that the site blocked it, not the script.
"""

import datetime as dt
import re
from pathlib import Path

import requests

from . import config


class AIError(Exception):
    pass


TOOL_RE = re.compile(r"\[(LIST|READ|WEB|FIND|DATE)\s*:\s*([^\]]+)\]", re.IGNORECASE)

SYSTEM_PROMPT = """You are an assistant integrated into a logbook and project management application.
Strict rules:
- You NEVER modify, create or delete files: you are strictly read-only.
- To inspect the working directory, emit one command on its own line:
  [LIST:relative_path] to list a directory
  [READ:relative_path] to read a text file
  [FIND:query] to find files or folders whose name contains the query
  [DATE:YYYY-MM-DD] to find files dated on that day
- To browse the web, emit: [WEB:https://example.com]
- After emitting commands, stop and wait for the results; they will be returned
  between <result> tags. Never invent them.
- When you have enough information, answer concisely and clearly in English."""

MAX_READ_SIZE = 200_000
MAX_FILE_CHARS = 8_000
MAX_WEB_CHARS = 6_000
MAX_RESULTS = 60

def strip_think(text):
    """Remove <think reasoning blocks (and unclosed leftovers)."""
    while True:
        lowered = text.lower()
        start = lowered.find("<think")
        if start == -1:
            break
        end = lowered.find("</think", start)
        if end == -1:
            text = text[:start]
            break
        tag_end = end + len("</think")
        if text[tag_end:tag_end + 1] == ">":
            text = text[:start] + text[tag_end + 1:]
        else:
            text = text[:start] + text[tag_end:]
    return text.strip()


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
            raise AIError("Path outside the working directory: access denied.")
        return path

    def _tool_list(self, raw):
        path = self._safe_path(raw)
        if not path.exists():
            return f"Directory not found: {raw}"
        if path.is_file():
            return f"[F] {path.name}"
        items = sorted(path.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
        if not items:
            return "(empty directory)"
        return "\n".join(
            f"[{'F' if item.is_file() else 'D'}] {item.name}" for item in items
        )

    def _tool_read(self, raw):
        path = self._safe_path(raw)
        if not path.is_file():
            return f"File not found: {raw}"
        if path.stat().st_size > MAX_READ_SIZE:
            return "File too large (reading limited to 200 KB)."
        try:
            return path.read_text(encoding="utf-8", errors="replace")[:MAX_FILE_CHARS]
        except OSError as exc:
            return f"Cannot read file: {exc}"

    def _tool_find(self, raw):
        query = raw.strip().lower()
        if not query:
            return "Empty search query."
        matches = []
        for path in sorted(self.base_dir.rglob("*")):
            if query in path.name.lower():
                rel = path.relative_to(self.base_dir)
                matches.append(("[D] " if path.is_dir() else "[F] ") + str(rel))
                if len(matches) >= MAX_RESULTS:
                    break
        if not matches:
            return f"No file or folder matching '{raw.strip()}' found."
        return "\n".join(matches)

    def _tool_date(self, raw):
        try:
            day = dt.date.fromisoformat(raw.strip())
        except ValueError:
            return "Invalid date format: use YYYY-MM-DD."
        matches = []
        for path in sorted(self.base_dir.rglob("*")):
            if not path.is_file():
                continue
            try:
                mtime = dt.date.fromtimestamp(path.stat().st_mtime)
            except OSError:
                continue
            if mtime == day:
                rel = path.relative_to(self.base_dir)
                matches.append(str(rel))
                if len(matches) >= MAX_RESULTS:
                    break
        if not matches:
            return f"No file dated {day.isoformat()} found."
        return "\n".join(matches)

    def _tool_web(self, raw):
        url = raw.strip()
        if not url.startswith(("http://", "https://")):
            return "Invalid URL: it must start with http:// or https://"
        try:
            response = requests.get(
                url,
                timeout=15,
                allow_redirects=True,
                headers={"User-Agent": "Mozilla/5.0 (mcapp-assistant)"},
            )
        except requests.RequestException as exc:
            return (
                f"The site blocked the request or is unreachable ({type(exc).__name__}). "
                "The script itself works: the site refused access."
            )
        ctype = response.headers.get("content-type", "")
        if "html" in ctype or "text" in ctype or ctype == "":
            body = response.text
        else:
            return f"Non-text content ({ctype}), {len(response.content)} bytes received."
        return f"HTTP {response.status_code}\n{body[:MAX_WEB_CHARS]}"

    def _run_tools(self, text):
        results = []
        for name, argument in TOOL_RE.findall(text):
            argument = argument.strip()
            try:
                if name.upper() == "LIST":
                    result = self._tool_list(argument)
                elif name.upper() == "READ":
                    result = self._tool_read(argument)
                elif name.upper() == "FIND":
                    result = self._tool_find(argument)
                elif name.upper() == "DATE":
                    result = self._tool_date(argument)
                else:
                    result = self._tool_web(argument)
            except AIError as exc:
                result = str(exc)
            results.append((f"[{name.upper()}:{argument}]", result))
        return results

    def send(self, history, user_text, max_rounds=4):
        """Send a message, run the AI's commands, return the final answer."""
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages += [dict(item) for item in history]
        messages.append({"role": "user", "content": user_text})
        content = ""
        payload = {"model": self.model, "messages": messages, "stream": False}
        if config.load_config().get("think") is False:
            payload["think"] = False
        for _ in range(max_rounds):
            try:
                response = requests.post(f"{self.url}/api/chat", json=payload, timeout=300)
                if response.status_code == 404:
                    raise AIError(
                        f"Model '{self.model}' not found in Ollama. "
                        f"Either run: ollama pull {self.model}   — or set the "
                        "model you already pulled in ~/.config/mcapp/config.json "
                        '("model": "...").'
                    )
                response.raise_for_status()
            except requests.RequestException as exc:
                raise AIError(
                    f"Ollama unreachable ({exc}). Start it with: ollama serve, "
                    f"then: ollama pull {self.model}"
                )
            content = strip_think(
                response.json().get("message", {}).get("content", "")
            ).strip()
            tool_results = self._run_tools(content)
            if not tool_results:
                return content
            rendered = "\n\n".join(
                f"<command>{command}</command>\n<result>\n{result}\n</result>"
                for command, result in tool_results
            )
            messages.append({"role": "assistant", "content": content})
            messages.append({
                "role": "user",
                "content": (
                    "Results of your commands:\n"
                    f"{rendered}\n\n"
                    "Continue and answer my original question."
                ),
            })
        return content
