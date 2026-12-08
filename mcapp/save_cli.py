"""Encrypted backup from the command line.

Usage:
    python3 -m mcapp.save_cli            # create an encrypted backup
"""

import getpass
import sys

from . import backup, config


def main():
    if not config.has_save_key():
        print("First backup: choose a key (passphrase).")
        first = getpass.getpass("Key: ")
        confirm = getpass.getpass("Confirm: ")
        if not first or first != confirm:
            sys.exit("Empty or different keys: aborting.")
        key = config.set_save_key(first)
    else:
        passphrase = getpass.getpass("Backup key: ")
        key = config.get_save_key(passphrase)
        if key is None:
            sys.exit("Wrong key.")
    try:
        dest, report = backup.create_backup(key)
    except backup.BackupError as exc:
        sys.exit(f"Failed: {exc}")
    print(f"Encrypted backup: {dest}")
    print(f"{report['total_files']} files, integrity check: {report['verify']}")


if __name__ == "__main__":
    main()
