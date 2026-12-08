"""Configuration, paths and save-key management."""

import base64
import hashlib
import json
import os
import secrets
from pathlib import Path

try:
    from cryptography.fernet import Fernet, InvalidToken
except ImportError:  # pragma: no cover
    Fernet = None
    InvalidToken = Exception

CONFIG_DIR = Path(os.environ.get("MCAPP_CONFIG_DIR", Path.home() / ".config" / "mcapp"))
CONFIG_FILE = CONFIG_DIR / "config.json"

DESKTOP = Path(os.environ.get("MCAPP_DESKTOP", Path.home() / "Desktop"))
APP_DIR = DESKTOP / "Important"
BACKUP_DIR = Path(os.environ.get("MCAPP_BACKUP_DIR", Path.home() / "Documents" / "Backsave"))

INFOS_FILENAME = "infos.txt"
COMMANDS_FILENAME = "commandes.txt"
CHAT_FILENAME = "ai_chat.md"
MANIFEST_NAME = "manifest.json"

DEFAULT_MODEL = "huihui_ai/qwen3-abliterated:4b"
OLLAMA_URL = "http://127.0.0.1:11434"
PBKDF2_ITERATIONS = 480_000

DEFAULT_CONFIG = {
    "model": DEFAULT_MODEL,
    "code_hash": None,
    "code_salt": None,
    "key_salt": None,
    "key_verifier": None,
    "last_logbook": None,
    "ui_completion": True,
    "ui_animations": True,
}


def load_config():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if CONFIG_FILE.exists():
        try:
            return {**DEFAULT_CONFIG, **json.loads(CONFIG_FILE.read_text(encoding="utf-8"))}
        except (json.JSONDecodeError, OSError):
            pass
    return dict(DEFAULT_CONFIG)


def save_config(cfg):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    os.chmod(CONFIG_FILE, 0o600)


def _hash_secret(secret, salt_hex):
    return hashlib.pbkdf2_hmac(
        "sha256", secret.encode("utf-8"), bytes.fromhex(salt_hex), PBKDF2_ITERATIONS
    ).hex()


def set_code(code):
    cfg = load_config()
    cfg["code_salt"] = secrets.token_bytes(16).hex()
    cfg["code_hash"] = _hash_secret(code, cfg["code_salt"])
    save_config(cfg)


def check_code(code):
    cfg = load_config()
def has_save_key():
    return bool(load_config().get("key_salt"))
    return secrets.compare_digest(cfg["code_hash"], _hash_secret(code, cfg["code_salt"]))


def randomize_code():
    code = f"{secrets.randbelow(1_000_000):06d}"
    set_code(code)
    return code


def set_last_logbook(path):
    cfg = load_config()
    cfg["last_logbook"] = str(path)
    save_config(cfg)


def get_last_logbook():
    path = load_config().get("last_logbook")
    if path and Path(path).is_dir():
        return Path(path)
    return None


def get_pref(key, default=True):
    value = load_config().get(key, default)
    return bool(value)


def set_pref(key, value):
    cfg = load_config()
    cfg[key] = bool(value)
    save_config(cfg)


def _derive_key(passphrase, salt):
    dk = hashlib.pbkdf2_hmac("sha256", passphrase.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return base64.urlsafe_b64encode(dk)


def set_save_key(passphrase):
    if Fernet is None:
        raise RuntimeError("The 'cryptography' module is required (pip install cryptography).")
    cfg = load_config()
    salt = secrets.token_bytes(16)
    key = _derive_key(passphrase, salt)
    verifier = Fernet(key).encrypt(b"mcapp-verifier")
    cfg["key_salt"] = salt.hex()
    cfg["key_verifier"] = verifier.decode("ascii")
    save_config(cfg)
    return key


def get_save_key(passphrase):
    cfg = load_config()
    if Fernet is None or not cfg.get("key_salt"):
        return None
    key = _derive_key(passphrase, bytes.fromhex(cfg["key_salt"]))
    try:
        Fernet(key).decrypt(cfg["key_verifier"].encode("ascii"))
    except InvalidToken:
        return None
    return key


def has_save_key():
    return bool(load_config().get("key_salt"))
