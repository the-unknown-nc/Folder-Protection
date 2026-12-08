"""Sauvegarde chiffrée en ligne de commande.

Usage :
    python3 -m mcapp.save_cli            # crée une sauvegarde chiffrée
"""

import getpass
import sys

from . import backup, config


def main():
    if not config.has_save_key():
        print("Première sauvegarde : choisissez une clé (phrase secrète).")
        first = getpass.getpass("Clé : ")
        confirm = getpass.getpass("Confirmez : ")
        if not first or first != confirm:
            sys.exit("Clés vides ou différentes : abandon.")
        key = config.set_save_key(first)
    else:
        passphrase = getpass.getpass("Clé de sauvegarde : ")
        key = config.get_save_key(passphrase)
        if key is None:
            sys.exit("Clé incorrecte.")
    try:
        dest, report = backup.create_backup(key)
    except backup.BackupError as exc:
        sys.exit(f"Échec : {exc}")
    print(f"Sauvegarde chiffrée : {dest}")
    print(f"{report['total_files']} fichiers, vérification d'intégrité : {report['verify']}")


if __name__ == "__main__":
    main()
