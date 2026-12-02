# Repost bot: Warhammer 40k repost bot (YouTube + TikTok → YouTube Shorts + TikTok)

Every day at **12:00 and 12:01 Paris time** it posts 2 clips. Each clip:

1. Comes from your sources (YouTube channels/searches, TikTok profiles), newest first.
2. **Has not been posted before.** The bot checks the source ID and also compares
   5 frames of the video against everything you've posted. Re-uploads of the same
   clip by other accounts are caught, even with a new caption or re-encode.
3. **Fits what you've been posting lately.** Claude looks at the frames and title,
   compares them with your style description and your last 30 posts, and gives a
   0–100 score. Only clips scoring 70 or more get posted. Claude also writes the caption.
4. Is turned vertical (9:16) if needed, then posted to YouTube Shorts and TikTok
   with credit to the original creator.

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
3. **YouTube**: follow the steps at the top of `scripts/youtube_auth.py`, then run it on
   your computer. It prints `YT_CLIENT_ID`, `YT_CLIENT_SECRET` and `YT_REFRESH_TOKEN`.
   Add them as secrets.
4. **TikTok**: follow the steps at the top of `scripts/tiktok_auth.py`, then run it. It prints
   `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET` and `TIKTOK_REFRESH_TOKEN`. Add them as secrets.
5. Secrets go in: repo → Settings → Secrets and variables → Actions → New repository secret.
6. **Test it**: Actions tab → "Daily repost" → Run workflow → `dry-run`. The log shows which
   clips it would post and why. Then try `now` to post one real pair.
7. After that it runs by itself every day.

## Things you must know

- **YouTube API uploads start out private.** Until Google audits your API project
  (free; request it in Google Cloud → YouTube API → "audit and quota extension"),
  videos uploaded through the API are locked to private.
- **TikTok posts start out private (`SELF_ONLY`).** This lasts until TikTok approves
  your app for Direct Post. The bot automatically falls back to whatever privacy TikTok allows.
- **Copyright.** NBA and other rights holders file takedowns. Strikes on YouTube
  (3 = channel deleted) and TikTok can end the account. Credit doesn't protect you. Consider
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
