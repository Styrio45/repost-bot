# Tests

Chaque test tourne dans sa propre copie du projet, sans réseau : rien n'est publié et les vraies
données ne changent pas. Buffer, TikTok et Snapchat sont imités, et l'horloge est avancée à la main.

| Commande | Ce qui est vérifié | Durée |
|---|---|---|
| `bash tests/run.sh` | le bot : heures de publication, Buffer, liste d'attente, voiceovers, file du téléphone, Snapchat | 40 s |
| `bash tests/run.sh videos` | la fabrication des vidéos Snapchat | 1 min |
| `bash tests/run.sh quiz` | les questions des quiz et leurs images | 15 s |
| `bash tests/run.sh instagram` | la lecture du fichier d'Instagram, avec deux faux fichiers | 10 s |
| `bash tests/run.sh screens` | l'application, sur téléphone et sur ordinateur | 1 min 30 |

À installer avant : `pip install -r requirements.txt scipy zstandard`, ffmpeg, et pour `videos`, `quiz` et
`screens` : Chromium avec Playwright, puis `npm ci --prefix quiz`.

Deux jours servent de point de départ : le 22/12/2026 (21 clips prêts, 3 par jour, début de la publication
automatique) et le 26/12/2026 (la veille du passage à 4 par jour).

Après un changement dans `docs/` : `python3 tests/offline_test.py fix` donne un nouveau numéro à la copie de
l'application que le téléphone garde (`docs/sw.js`). Sans lui, `screens` échoue.

Autres outils, à lancer dans une copie du projet :

- `tests/when.py 13,16,20,22 60` : quand chaque clip de la liste d'attente sortira, avec les vraies règles.
- `scripts/read_instagram_export.py` : retrouve les vidéos de l'ancien compte dans le fichier d'Instagram.
