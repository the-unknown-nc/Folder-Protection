"""Encrypted backup, integrity verification and restore (zero file loss)."""

import datetime as dt
import hashlib
import io
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from . import config


class BackupError(Exception):
    pass


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def collect_manifest(root):
    root = Path(root)
    files = []
    for path in sorted(root.rglob("*")):
        if path.is_file():
            files.append({
                "path": str(path.relative_to(root)),
                "size": path.stat().st_size,
                "sha256": _sha256(path),
            })
    return {
        "created": dt.datetime.now().isoformat(timespec="seconds"),
        "root": root.name,
        "total_files": len(files),
        "files": files,
    }


def list_backups():
    if not config.BACKUP_DIR.exists():
        return []
    return sorted(config.BACKUP_DIR.glob("*.mcbackup"), reverse=True)


def _decrypt_bytes(path, key):
    try:
        return Fernet(key).decrypt(Path(path).read_bytes())
    except InvalidToken:
        raise BackupError("Wrong key or corrupted backup.")


def create_backup(key):
    """Encrypt the whole Important folder and verify the backup before keeping it."""
    if not config.APP_DIR.exists():
        raise BackupError(f"{config.APP_DIR} does not exist, nothing to back up.")
    manifest = collect_manifest(config.APP_DIR)
    if manifest["total_files"] == 0:
        raise BackupError("No file to back up.")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(config.MANIFEST_NAME, json.dumps(manifest, indent=2))
        for entry in manifest["files"]:
            archive.write(config.APP_DIR / entry["path"], arcname=entry["path"])
    token = Fernet(key).encrypt(buffer.getvalue())
    config.BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = config.BACKUP_DIR / f"save_{stamp}.mcbackup"
    dest.write_bytes(token)
    report = verify_backup(dest, key)
    if report["verify"] != "OK" or report["total_files"] != manifest["total_files"]:
        dest.unlink(missing_ok=True)
        raise BackupError(
            "Backup verification failed: file deleted, nothing lost."
        )
    return dest, report


def verify_backup(path, key):
    data = _decrypt_bytes(path, key)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        manifest = json.loads(archive.read(config.MANIFEST_NAME))
        ok = True
        for entry in manifest["files"]:
            try:
                digest = hashlib.sha256(archive.read(entry["path"])).hexdigest()
            except KeyError:
                ok = False
                continue
            if digest != entry["sha256"]:
                ok = False
    return {"total_files": manifest["total_files"], "verify": "OK" if ok else "FAILED"}


def decrypt_backup(path, key, dest_dir):
    """Decrypt a backup into dest_dir, verifying every file."""
    data = _decrypt_bytes(path, key)
    dest_dir = Path(dest_dir).resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        manifest = json.loads(archive.read(config.MANIFEST_NAME))
        for entry in manifest["files"]:
            target = (dest_dir / entry["path"]).resolve()
            if target != dest_dir and dest_dir not in target.parents:
                raise BackupError(f"Invalid path in backup: {entry['path']}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(entry["path"]))
            if _sha256(target) != entry["sha256"]:
                raise BackupError(f"Corruption detected: {entry['path']}")
    return manifest


def restore(key, backup_path):
    """Replace Important with the decrypted content. The old folder is kept."""
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    tmp = Path(tempfile.mkdtemp(prefix="mcapp_restore_")) / "Important"
    manifest = decrypt_backup(backup_path, key, tmp)
    new_dir = config.APP_DIR.parent / f".Important.new-{stamp}"
    if new_dir.exists():
        shutil.rmtree(new_dir)
    shutil.move(str(tmp), str(new_dir))
    old_dir = None
    if config.APP_DIR.exists():
        old_dir = config.APP_DIR.parent / f"Important.old-{stamp}"
        shutil.move(str(config.APP_DIR), str(old_dir))
    shutil.move(str(new_dir), str(config.APP_DIR))
    after = collect_manifest(config.APP_DIR)
    if after["total_files"] != manifest["total_files"]:
        raise BackupError(
            "Post-restore verification failed (file count mismatch). "
            f"The old folder is kept: {old_dir}"
        )
    return {"files": after["total_files"], "old": str(old_dir) if old_dir else None}
