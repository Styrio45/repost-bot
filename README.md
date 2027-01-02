# Astra : file d'attente TikTok Warhammer 40k

4 clips de fans par jour sur TikTok (@astraquantinutum40k), à 13h, 16h, 20h et 22h, heure de Paris.
Le bot prépare tout à l'avance sur GitHub, Buffer publie. Aucun ordinateur à laisser allumé : le tien, quand il
l'est, rapporte les vidéos de YouTube.

## Comment ça marche

1. **Recherche** : le bot cherche sur YouTube et surveille des créateurs TikTok, en découvre d'autres et garde une
   réserve de clips (`data/pool.json`).
   **YouTube d'abord** (`bot/youtube.py`, depuis le 31 décembre 2026) : 3 des 4 vidéos d'un jour au maximum, puis ta
   liste et TikTok (`youtube` dans `config.yaml`). YouTube refuse les téléchargements aux serveurs de GitHub : c'est
   ton ordinateur qui les fait, tout seul, quand il est allumé. Le bot écrit la liste de ce qu'il veut
   (`docs/data/youtube.json`), l'ordinateur dépose chaque vidéo dans la version GitHub « youtube », un brouillon que toi
   seul vois ; elle est effacée après publication. Sans ordinateur, TikTok et ta liste continuent.
   **Tes exemples** (`youtube.examples` dans `config.yaml`, un lien par ligne) : l'ordinateur les télécharge en premier,
   ils passent dès qu'une heure se libère, et les autres vidéos de leurs créateurs passent avant celles que le bot
   trouve ailleurs.
   **À faire une fois**, sur l'ordinateur, dans PowerShell :
   `irm https://raw.githubusercontent.com/Styrio45/repost-bot/main/pc/installer.ps1 | iex`
   (la carte « YouTube d'abord » de l'onglet « Bot » montre les gestes, puis où ça en est). Pour l'enlever : supprime le
   dossier `%LOCALAPPDATA%\AstraPC` et « Astra » dans le dossier Démarrage (Windows+R, `shell:startup`).
2. **Tri** : jamais de contenu officiel Games Workshop, jamais LichkeanVO, jamais deux fois le même
   clip (comparaison des images), en anglais, avec de la variété (créateur, style, sujet). Le bot
   regarde aussi les images : un clip monté avec des scènes de film, de dessin animé ou de jeu est refusé,
   et un dessin qui n'est pas tout public aussi.
   **Ta liste passe avant** : les clips que tu as mis de côté et les vidéos de ton ancien compte
   (`data/aside.json`, `bot/aside.py`) sortent d'abord, chacun une seule fois, avec la même légende et la
   même variété : les histoires, les scènes et les animations en premier, puis celles qui avaient le mieux
   marché. Une vidéo que tu donnes toi-même
   (« file » dans la liste) attend son tour dans la branche `files`, ou dans un ZIP gardé dans une release.
   Si une de tes vidéos disparaît de ton TikTok, l'application te prévient et une partie de la liste
   attend ton accord.
   **Le mélange suit tes statistiques** (`bot/trends.py`, depuis le 31 décembre 2026) : chaque vidéo d'un jour ou
   plus est comparée à celles publiées autour (vues, likes, commentaires, partages, enregistrements), et chaque genre
   reçoit plus ou moins de places dans la semaine. Départ : 14 narrations des livres (deux par jour, depuis le
   2 janvier 2027), 4 edits, 4 animations, 3 vidéos de lore, 2 mèmes et 1 autre, avec un minimum et un maximum pour
   chacun (`per_week` dans `config.yaml`). Si la
   narration baisse, les mèmes remontent. Un clip déjà dans la file cède sa place quand son genre y est trop présent.
   La carte « Ce qui marche » de l'onglet « Stats » montre tout ; `python -m bot.trends` aussi.
   **Narration** : des textes et des scènes des romans, lus ou joués (`voice_creators`, et `bot/ears.py` qui reconnaît
   à l'oreille une scène d'une explication). Les nouvelles passent d'abord, puis celles de ta liste. Une scène peut
   durer jusqu'à dix minutes, la limite de TikTok ; une seule de plus de 4 minutes par jour (`long_sec`). Si TikTok
   refuse une vidéo pour sa durée, le bot la remplace, le retient et ne propose plus que des plus courtes.
   **Jamais de mème ni de BD doublés par des voix** (`never: [dub]`) : ceux de ta liste restent de côté, rien n'est perdu.
   Le bot regarde et écoute chaque clip qu'il trouve pour savoir ce que c'est.
   **Tes propres posts** : le bot note les vidéos que tu publies toi-même et ne les ressort jamais.
3. **File d'attente** : dix jours de clips prêts (40) dans `docs/data/queue.json`, avec la légende
   finale : titre, crédit du créateur, ses hashtags, puis les tiens (5 au total, la limite de TikTok).
   Les vidéos attendent dans la version GitHub « queue » et sont effacées après publication.
4. **Publication automatique** : le bot donne à [Buffer](https://buffer.com) (forfait gratuit) les clips
   des 2 prochains jours. Ils partent seuls, en public, même si GitHub s'arrête. Buffer garde 10 posts
   en attente au maximum : le bot complète à chaque passage. Un clip refusé par TikTok est remplacé.
   **À faire une fois** : ajouter TikTok dans Buffer, y créer une clé, la mettre dans le secret GitHub
   `BUFFER_API_KEY` (la page « Publier » de l'application montre ces étapes et les coche). La clé dure 1 an.
   Sans cette clé, ou si Buffer s'arrête, l'application te prévient à l'heure exacte et ouvre TikTok
   avec la vidéo ; la légende est déjà copiée.
5. **Vérification** : le téléphone, puis le bot, regardent ton profil public. Vu en ligne = confirmé.
6. **Commentaires** : une douzaine de fois par jour, le bot lit les commentaires de tes vidéos (Buffer les donne),
   les compte et les trie en une dizaine de langues (`bot/comments.py`, `bot/sayings.py`). L'onglet « Avis » de
   l'application montre les totaux, ce que les gens réclament et les vidéos à regarder. Il en tient compte :
   les créateurs qui plaisent et les sujets réclamés passent plus souvent. Si un créateur demande de retirer sa
   vidéo, il passe sur la liste noire, ses autres clips sortent de la file et de ta liste, et ton téléphone te
   prévient : TikTok ne laisse aucun programme supprimer une vidéo en ligne, ce geste reste pour toi.
   Ce dépôt est public : les pseudos et les messages y sont fermés à clé, un par un (`docs/data/words.json`,
   `bot/vault.py`). Ton code, à coller une fois dans l'onglet « Avis », les ouvre sur ton appareil et nulle part ailleurs.
7. **Liste noire** (`bot/leftout.py`) : les créateurs qui ne sont plus jamais repostés, parce qu'ils l'ont demandé ou
   parce que tu n'en veux pas (`blocked_creators` dans `config.yaml`). Personne n'en sort en changeant de pseudo
   (TikTok donne à chaque compte un numéro qui ne change jamais), ni par un autre compte : le bot regarde une fois
   chacune de leurs vidéos et la reconnaît ensuite à l'image, même coupée, rallongée, zoomée, accélérée ou
   retournée. Leur page est relue chaque semaine pour les nouvelles. La liste est dans l'onglet « Avis », fermée
   par le même code. À la main :
   `python -m bot.leftout pseudo`.

## Snapchat

Notre propre outil, gratuit et sans intermédiaire : `bot/snap.py` donne les vidéos à Snapchat par son
[API officielle](https://developers.snap.com/marketing-api/Public-Profile-API/GetStarted), et Snapchat les
publie seul sur Spotlight à l'heure prévue. **À faire une fois** : déclarer l'outil dans un compte pro
Snapchat, mettre ses deux clés dans le secret GitHub `SNAP_KEYS`, puis demander à Snapchat d'ouvrir
l'accès (l'application montre ces étapes et prépare le message).
**En attendant leur accord** (`by_hand` dans `config.yaml`) : aux mêmes heures, l'application du téléphone te
prévient. Un geste ouvre Snapchat avec la vidéo, le texte est déjà copié ; tu choisis Spotlight et tu envoies.
Dès qu'un compte est relié, ses vidéos partent toutes seules.
**La réserve** : le workflow « Snapchat videos » garde six vidéos prêtes par compte (`bot/snapstock.py`), et le
workflow « Snapchat » en publie trois par jour au plus : deux reposts, puis un quiz.
**Les reposts** : dès qu'un créateur a dit oui (bouton « Il a dit oui » de l'application), le bot reprend seul
ses vidéos en plein écran, les plus vues d'abord, chacune une seule fois, avec son nom sur l'image et dans la
description, et une phrase à nous (`quiz/bank/notes.txt`). Sans accord noté, rien de lui n'est pris.
**Nos propres vidéos** : des quiz animés de 30 secondes, 15 jeux et 14 décors. `bot/quiz.py` choisit les
questions dans `quiz/bank` : une question déjà posée ne revient pas avant au moins 600 vidéos. Quatre jeux
(l'intrus, les gobelets, compter, qui a disparu) sont tirés au hasard : ceux-là ne s'épuisent jamais. `quiz/` en fait
une vidéo. Dessins, musique et bruitages sont faits par le code : aucune image de match ou d'anime, donc
personne à qui demander. À la main : `python -m bot.quiz foot 3 work/quiz` écrit trois recettes, puis dans
`quiz`, `npm ci` et `node make.mjs recette.json video.mp4`. Il faut ffmpeg, Chrome et Python avec numpy et
scipy. Faits vérifiés avec des données ouvertes
([matchs internationaux](https://github.com/martj42/international_results),
[openfootball](https://github.com/openfootball),
[anime-offline-database](https://github.com/manami-project/anime-offline-database)). Polices sous licence OFL ;
emojis [Fluent](https://github.com/microsoft/fluentui-emoji) et drapeaux
[circle-flags](https://github.com/HatScripts/circle-flags) sous licence MIT.
**Ajouter un compte** : une ligne dans `config.yaml` (`snapchat`), puis le bouton « Relier » de son onglet.
La page `docs/snapchat.html` présente l'outil et reçoit le code quand tu relies un compte ; les accès sont
gardés chiffrés dans `data/snap_state.enc`.

## Application Android

En haut de la page, on choisit TikTok (Warhammer) ou Snapchat (comptes animé et football).

[Télécharger AstraPosts.apk](https://github.com/Styrio45/repost-bot/releases/download/app/AstraPosts.apk).
À partir de la version 3.1, elle s'installe ses nouvelles versions toute seule (Android 12 et plus ; avant,
Android demande de confirmer). Sur ordinateur : https://styrio45.github.io/repost-bot/status.html.
À partir de la version 3.2, elle rouvre sa page toute seule si celle-ci s'arrête ou reste bloquée.
Le code est dans `android/`, l'écran est la page `docs/status.html`. Pour publier une version : augmenter
`versionCode` dans `android/app/build.gradle` et pousser sur `main` ; les téléphones la voient en 15 minutes.
`android-test/` et le workflow « android-test » la testent sur de vrais Android virtuels.

## Fichiers utiles

| Quoi | Où |
|---|---|
| Horaires, règles, sources, hashtags | `config.yaml` |
| File d'attente et vérification | `bot/phonequeue.py` |
| Publication automatique | `bot/autopilot.py`, `bot/posters/buffer.py` |
| Snapchat | `bot/snap.py`, `bot/posters/snapchat.py`, `docs/data/snap.json` |
| Réserve de vidéos Snapchat | `bot/snapstock.py`, `docs/data/snapstock.json`, ce qui a servi dans `data/quiz.json` |
| Quiz animés | `bot/quiz.py`, questions dans `quiz/bank`, vidéo dans `quiz/make.mjs` |
| Statistiques de l'application | `bot/appdata.py` |
| YouTube et ton ordinateur | `bot/youtube.py`, `pc/astra.ps1`, `pc/installer.ps1` |
| Choix des clips | `bot/pool.py`, `bot/variety.py`, `bot/judge.py`, `bot/dedupe.py` |
| Images de films refusées | `bot/footage.py`, seuil dans `config.yaml` (`footage`) |
| Historique (jamais reposté) | `data/history.json` |
| Tests, sans réseau et sans toucher aux vraies données | `bash tests/run.sh` (détails : `tests/README.md`) |

Workflows : « Daily repost » remplit la file (4 fois par jour), « Refresh app data (TikTok) » lit ton
profil. À la main : Actions → Daily repost → Run workflow → `now` ajoute un clip à publier tout de suite,
`dry-run` montre seulement les choix.

Secrets (Settings → Secrets → Actions) : `YTDLP_COOKIES` pour les téléchargements,
`BUFFER_API_KEY` pour la publication automatique, `TIKTOK_CLIENT_SECRET` protège aussi la clé de
signature de l'application.

## À savoir

- TikTok ne laisse pas une application personnelle publier en public toute seule : il faut passer par
  une application qu'il a validée. C'est le rôle de Buffer.
- Droits d'auteur : créditer un créateur ne donne pas son autorisation. S'il demande le retrait,
  supprime la vidéo.
