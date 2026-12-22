# Astra : file d'attente TikTok Warhammer 40k

3 clips de fans par jour sur TikTok (@astraquantinutum40k), à 13h, 16h et 22h, heure de Paris.
Le bot prépare tout à l'avance sur GitHub ; ton application publie. Aucun ordinateur à laisser allumé.

## Comment ça marche

1. **Recherche** : le bot surveille des créateurs TikTok, en découvre d'autres et garde une réserve
   de clips (`data/pool.json`).
2. **Tri** : jamais de contenu officiel Games Workshop, jamais LichkeanVO, jamais deux fois le même
   clip (comparaison des images), en anglais, avec de la variété (créateur, style, sujet). Le bot
   regarde aussi les images : un clip monté avec des scènes de film, de dessin animé ou de jeu est refusé.
3. **File d'attente** : une semaine de clips prêts (21) dans `docs/data/queue.json`, avec la légende
   finale : titre, crédit du créateur, ses hashtags, puis les tiens (5 au total, la limite de TikTok).
   Les vidéos attendent dans la version GitHub « queue » et sont effacées après publication.
4. **Publication** : l'application Android te prévient à l'heure exacte, même sans réseau. Un appui
   ouvre TikTok avec la vidéo, la légende est déjà copiée : colle, publie.
   Sur ordinateur : https://styrio45.github.io/repost-bot/status.html (installable aussi).
5. **Vérification** : le téléphone, puis le bot, regardent ton profil public. Vu en ligne = confirmé.
   Un clip non publié 12 h après son heure reçoit une nouvelle date ; au bout de deux fois, il sort.

## Application Android

[Télécharger AstraPosts.apk](https://github.com/Styrio45/repost-bot/releases/download/app/AstraPosts.apk).
Le code est dans `android/`, l'écran est la page `docs/status.html` (mise à jour sans réinstaller).
`android-test/` et le workflow « android-test » la testent sur un vrai Android virtuel.

## Fichiers utiles

| Quoi | Où |
|---|---|
| Horaires, règles, sources, hashtags | `config.yaml` |
| File d'attente et vérification | `bot/phonequeue.py` |
| Statistiques de l'application | `bot/appdata.py` |
| Choix des clips | `bot/pool.py`, `bot/variety.py`, `bot/judge.py`, `bot/dedupe.py` |
| Images de films refusées | `bot/footage.py`, seuil dans `config.yaml` (`footage`) |
| Historique (jamais reposté) | `data/history.json` |

Workflows : « Daily repost » remplit la file (4 fois par jour), « Refresh app data (TikTok) » lit ton
profil. À la main : Actions → Daily repost → Run workflow → `now` ajoute un clip à publier tout de suite,
`dry-run` montre seulement les choix.

Secrets (Settings → Secrets → Actions) : `YTDLP_COOKIES` pour les téléchargements,
`TIKTOK_CLIENT_SECRET` protège aussi la clé de signature de l'application. Facultatif :
`BUFFER_API_KEY`, pour que Buffer publie tout seul à la place de l'application.

## À savoir

- TikTok ne laisse pas une application personnelle publier en public toute seule : c'est pour ça que
  la dernière étape se fait dans TikTok, avec ton doigt.
- Droits d'auteur : créditer un créateur ne donne pas son autorisation. S'il demande le retrait,
  supprime la vidéo.
