# Warhammer 40k repost bot (YouTube Shorts + TikTok → Instagram Reels + TikTok)

Every day at **12:00 and 12:01 Paris time** it posts 2 Warhammer 40k clips to Instagram Reels and TikTok. Each clip:

1. Comes from your sources (YouTube channels/searches, TikTok profiles), newest first.
2. **Has not been posted before.** The bot checks the source ID and also compares
   5 frames of the video against everything you've posted. Re-uploads of the same
   clip by other accounts are caught, even with a new caption or re-encode.
3. **Fits what you've been posting lately.** Claude looks at the frames and title,
   compares them with your style description and your last 30 posts, and gives a
   0–100 score. Only clips scoring 70 or more get posted. Claude also writes the caption.
4. Is turned vertical (9:16) if needed, then posted to Instagram Reels and TikTok with
   the caption, `credit: @username` of the original creator, and your hashtags.

Captions and hashtags are learned automatically from your last 20 Instagram posts
(`hashtags: auto` in `config.yaml`). You can also write your own list there instead.

Everything is set in `config.yaml`. The post history is saved in `data/history.json`,
and the bot commits it back to the repo after every run.

## Test campaign

| Checkpoint | When | What happens |
|---|---|---|
| Test | 14 days | Writes `reports/checkpoint-14d.md`, then **pauses** until you set `test_approved: true` |
| 1, 3, 6, 9, 12 months | — | Writes a report and keeps posting |
| After that | every 3 months | Same |

To run straight through without the pause, set `pause_after_test: false`.

## Setup (about 30 min, once)

1. **Make a private GitHub repo** with these files.
2. **Claude API key**: create one at console.anthropic.com and add it as the repo secret `ANTHROPIC_API_KEY`.
3. **Instagram** (must be a Creator or Business account): follow the steps at the top of
   `scripts/instagram_auth.py`, then run it on your computer. It prints `IG_USER_ID` and
   `IG_ACCESS_TOKEN`. Add them as secrets. The Instagram token lasts 60 days, and the bot
   renews it on every run. To save the renewed token automatically, also add a secret
   `GH_SECRET_PAT`. Create it at GitHub → Settings → Developer settings → Fine-grained
   tokens, for this repo only, with the permission "Secrets: Read and write". Without it,
   re-run the script about every 50 days.
4. **TikTok**: follow the steps at the top of `scripts/tiktok_auth.py`, then run it. It prints
   `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET` and `TIKTOK_REFRESH_TOKEN`. Add them as secrets.
5. Secrets go in: repo → Settings → Secrets and variables → Actions → New repository secret.
6. **Test it**: Actions tab → "Daily repost" → Run workflow → `dry-run`. The log shows which
   clips it would post and why. Then try `now` to post one real pair.
7. After that it runs by itself every day.

## Things you must know

- **Instagram:** while your Meta app is in development mode, only accounts added as testers
  can use it. Your own account is enough. Instagram allows up to 50 API posts per day.
- **The credit tags the creator's YouTube/TikTok username.** On Instagram, that @ points to
  whoever owns that name there, which may be a different person.
- **TikTok posts start out private (`SELF_ONLY`).** This lasts until TikTok approves
  your app for Direct Post. The bot automatically falls back to whatever privacy TikTok allows.
- **Copyright.** Games Workshop and original creators can file takedowns. Strikes on
  Instagram and TikTok can end the account. Credit doesn't protect you. Consider
  a test account for the 2-week trial.
- **Downloading from GitHub servers can get blocked.** YouTube sometimes answers "sign in to
  confirm you're not a bot". If the log shows that, export your browser cookies
  (the "Get cookies.txt LOCALLY" extension) and paste the file content into a secret
  named `YTDLP_COOKIES`.
- **TikTok profile URLs sometimes fail** with "Unable to extract secondary user ID". Use
  `tiktokuser:<channel_id>` instead. The channel ID is in the `channel_id` field when you run
  `yt-dlp -j <any video URL from that profile>`.
- **Timing.** GitHub's scheduler can start late. The bot starts about 20 minutes early and
  waits, so it normally posts right at 12:00. If GitHub is very late, it posts as soon as it starts,
  as long as that's within 3 hours.
- **Cost.** Claude judges up to 12 clips per day, roughly $0.01–0.03 per clip on
  `claude-opus-5-5`. GitHub Actions uses about 30 min/day, which fits the
  free 2,000 min/month on a private repo.

## Commands (local)

```bash
pip install -r requirements.txt   # also needs ffmpeg
python -m bot.main --dry-run      # pick clips, post nothing
python -m bot.main --now          # post immediately
python -m bot.main                # scheduled mode (what GitHub runs)
```

## Sur ton PC : copier un lien = poster (scripts/clipboard_poster.py)

Ton téléchargeur par presse-papiers, relié au bot. Il tourne avec TA connexion,
donc YouTube fonctionne.

- Lien **Astartes II** (événement) → la partie la plus dynamique (90 s) est publiée tout de suite.
- **Tout autre lien** → vérifié (déjà posté ? anglais ? variété ?), envoyé à Instagram sans
  publier, puis publié par le bot GitHub au prochain créneau 12h00 / 12h01.
  Maximum 2 en attente (les envois non publiés expirent après 24 h).

Installation (une fois) :
1. Télécharge le repo : bouton vert **Code → Download ZIP**, puis décompresse-le.
2. Dans ce dossier : `pip install -r requirements-pc.txt` (FFmpeg doit être installé).
3. Crée un fichier `local_secrets.env` à côté de `config.yaml` :
   ```
   IG_USER_ID=17841469489743486
   IG_ACCESS_TOKEN=le même code que dans GitHub
   GITHUB_TOKEN=un token GitHub "fine-grained" (ce repo seulement, Contents : Read and write)
   ```
4. Copie tes `cookies.txt` / `cookies_tiktok.txt` dans le dossier `scripts/`.
5. Lance : `python scripts/clipboard_poster.py`

Rien n'est publié tant que `live: false` dans config.yaml (les envois restent invisibles).
