# Mains Courantes & Projets

Application desktop pour **Kali Linux** : gestion de mains courantes et de projets,
dossiers mensuels automatiques, tri automatique des pièces jointes, IA locale en
lecture seule, sauvegarde chiffrée et panneau d'administration.

## Installation

```bash
./install.sh
```

Le script installe les dépendances Python (`cryptography`, `requests`) et
`python3-tk`, puis crée les dossiers :

- `~/Desktop/Important` — toutes les données de l'application
- `~/Documents/Backsave` — sauvegardes chiffrées

### IA locale (optionnel mais recommandé)

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen3:4b
```

L'application utilise le modèle standard **Qwen 3** via Ollama. La variante
« abliterated » (censure sécurité retirée) n'est volontairement pas incluse.

## Lancement

```bash
./lancer.sh
```

## Fonctionnement

### Dossiers mensuels automatiques

Au premier lancement du mois, un dossier est créé automatiquement dans
`~/Desktop/Important` (ex. `Décembre 2026`, puis `Janvier 2027` le mois suivant).
Toute création (projet, main courante, pièce jointe) va dans le dossier du mois
sélectionné.

### Projets

« Démarrer un projet » demande : nom, date de début (date de création ajoutée
automatiquement), description et autres infos. Ces informations sont écrites dans
`infos.txt`, **obligatoire** dans chaque projet.

### Mains courantes

Un projet s'ouvre depuis l'accueil ; on peut alors créer une main courante
(nom, description, autres infos). Sans `infos.txt` dans le projet, aucune main
courante ne peut être créée. La main courante reçoit son propre `infos.txt`.

Arborescence type :

```
Décembre 2026
└── mon-projet
    ├── infos.txt          (obligatoire)
    └── nom-main-courante-2026-12-07
        ├── infos.txt
        ├── scripts/       (optionnel)
        ├── images/        (optionnel)
        ├── video/         (optionnel)
        ├── commandes.txt  (optionnel)
        └── chat_ia.md     (conversation avec l'IA)
```

### Tri automatique des pièces jointes

« Joindre des fichiers » classe chaque fichier selon son extension :

| Extension | Destination |
|---|---|
| png, jpg, jpeg, gif, webp, bmp, svg, tiff, ico | `images/` |
| mp4, mkv, avi, mov, webm, flv, wmv, m4v | `video/` |
| py, sh, bash, js, ts, pl, rb, ps1, lua, php | `scripts/` |
| txt, log | ajout à la fin de `commandes.txt` |
| autres | `autres/` |

Le dossier est créé à la première pièce jointe ; les suivantes y sont ajoutées
(renommage automatique en cas de conflit de nom).

### IA intégrée

Chaque main courante dispose d'un espace de discussion avec l'IA, enregistré dans
`chat_ia.md`. Garanties :

- **Lecture seule** : l'IA ne peut ni créer, ni modifier, ni supprimer de fichier.
  Les chemins sont confinés au dossier de la main courante.
- **Accès web** via la commande `[WEB:url]`. Si un site refuse, le message
  renvoyé l'indique : c'est le site qui bloque, pas le script.
- **Fichiers** : `[LISTE:chemin]` et `[LIRE:chemin]`.
- Aucune donnée n'est envoyée ailleurs qu'à Ollama en local (`127.0.0.1`) et aux
  sites que l'IA visite à la demande.

### Sauvegarde chiffrée

Menu **Sauvegarde → Créer une sauvegarde chiffrée**, ou en ligne de commande :

```bash
python3 -m mcapp.save_cli
```

- La première sauvegarde demande une **clé (phrase secrète)** choisie par
  l'utilisateur ; elle est stockée sous forme de vérificateur dérivé
  (PBKDF2-HMAC-SHA256, 480 000 itérations), jamais en clair.
- Le dossier `Important` est compressé puis **chiffré** (Fernet/AES) dans
  `~/Documents/Backsave/save_<date>.mcbackup` : rien n'est lisible sur place.
- Chaque sauvegarde contient un manifeste (chemins, tailles, empreintes SHA-256)
  et est **re-lue et vérifiée** après écriture ; en cas d'échec, le fichier est
  supprimé et la sauvegarde annulée.

### Admin panel

Menu **Admin → Panneau d'administration** :

1. Authentification : utilisateur + **mot de passe root** (vérifié via `sudo`) +
   **code à 6 chiffres** (défini au premier lancement, stocké haché).
2. **Décryptage temporaire** : la sauvegarde sélectionnée est extraite dans un
   dossier temporaire et consultable en lecture seule.
3. **Randomiser le code** : génère un nouveau code à 6 chiffres (affiché une
   seule fois).
4. **Restaurer (remplacer Important)** : vérifie chaque fichier décrypté, puis
   remplace le dossier `Important`. L'ancien dossier est conservé sous
   `Important.ancien-<date>` tant que la restauration n'est pas confirmée —
   **aucun fichier n'est perdu**.

## Structure du code

```
main.py                 point d'entrée
lancer.sh               lancement
install.sh              installation
mcapp/
├── config.py           chemins, configuration, clé de sauvegarde
├── storage.py          dossiers mensuels, projets, mains courantes
├── sorter.py           tri automatique des pièces jointes
├── backup.py           sauvegarde chiffrée, vérification, restauration
├── aiprovider.py       IA locale (Ollama) lecture seule + web
├── adminpanel.py       panneau d'administration
├── save_cli.py         sauvegarde en ligne de commande
└── gui.py              interface graphique
```
