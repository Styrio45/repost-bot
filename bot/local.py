"""Runs on YOUR PC, called by scripts/clipboard_poster.py after each download.

For every video you download by copying its link:
  1. checks: already posted? (your Instagram history), English?, variety
  2. too long -> keeps the most action-packed part; vertical 9:16; caption in your format
  3. event video (Astartes II) -> published on Instagram right away
     anything else           -> uploaded to Instagram WITHOUT publishing and queued;
                                the GitHub bot publishes it at the next 12:00 / 12:01 slot

Needs a file "local_secrets.env" next to config.yaml (never committed):
    IG_USER_ID=...
    IG_ACCESS_TOKEN=...
    GITHUB_TOKEN=...      (fine-grained token, this repo only, Contents: read and write)
"""
import base64
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

from . import dedupe, language, media, variety
from .judge import clean_caption
from .state import ROOT, load_config

SECRETS = ROOT / "local_secrets.env"
API = "https://api.github.com"


def say(msg):
    print(f"   [bot] {msg}", flush=True)


def load_secrets():
    if not SECRETS.exists():
        raise SystemExit(f"Fichier manquant : {SECRETS}\n"
                         "Crée-le avec IG_USER_ID=..., IG_ACCESS_TOKEN=... et GITHUB_TOKEN=...")
    for line in SECRETS.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


class Repo:
    """Read/write the shared files (history, PC queue) through the GitHub API."""

    def __init__(self, repo: str):
        self.repo = repo
        self.h = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                  "Accept": "application/vnd.github+json"}

    def read(self, path: str):
        r = requests.get(f"{API}/repos/{self.repo}/contents/{path}", headers=self.h, timeout=60)
        if r.status_code == 404:
            return None, None
        r.raise_for_status()
        j = r.json()
        sha = j["sha"]
        if j.get("content"):
            text = base64.b64decode(j["content"]).decode("utf-8")
        else:  # files over 1 MB: ask for the raw content
            raw = requests.get(f"{API}/repos/{self.repo}/contents/{path}", timeout=120,
                               headers=self.h | {"Accept": "application/vnd.github.raw+json"})
            raw.raise_for_status()
            text = raw.text
        return json.loads(text), sha

    def add_manual_item(self, item: dict):
        for _ in range(3):  # retry if the bot committed at the same moment
            data, sha = self.read("data/manual.json")
            data = data or {"items": []}
            data["items"].append(item)
            body = {"message": f"PC: {item['status']} {item['key']}",
                    "content": base64.b64encode(json.dumps(data, indent=1, ensure_ascii=False)
                                                .encode()).decode()}
            if sha:
                body["sha"] = sha
            r = requests.put(f"{API}/repos/{self.repo}/contents/data/manual.json",
                             headers=self.h, json=body, timeout=60)
            if r.status_code in (200, 201):
                return
        raise RuntimeError(f"could not save to GitHub: {r.status_code} {r.text[:200]}")


def is_event(cfg, title: str) -> bool:
    ev = cfg.get("event") or {}
    if not ev.get("enabled"):
        return False
    return bool(re.search(ev["title_regex"], title or "", re.I)) and \
        not re.search(ev.get("exclude_regex") or r"$^", title or "", re.I)


def slots_ahead(cfg, now: datetime) -> list[datetime]:
    """The posting slots of the next 24 h (an unpublished upload lives 24 h)."""
    tz = ZoneInfo(cfg["timezone"])
    local = now.astimezone(tz)
    out = []
    for day in (local.date(), local.date() + timedelta(days=1)):
        for t in cfg["post_times"]:
            hh, mm = map(int, t.split(":"))
            s = datetime(day.year, day.month, day.day, hh, mm, tzinfo=tz)
            # skip a slot starting in <25 min: that day's run may already have started
            if now + timedelta(minutes=25) < s <= now + timedelta(hours=23, minutes=25):
                out.append(s)
    return out


def handle(path: str, info: dict, url: str, post_now: bool = False) -> None:
    """Called after a successful download. post_now=True publishes right away
    (scripts/post_now.py), even if this link was queued before."""
    from .posters import instagram
    load_secrets()
    cfg = load_config()
    local = cfg.get("local") or {}
    repo = Repo(local.get("github_repo", "Styrio45/repost-bot"))
    hist, _ = repo.read("data/history.json")
    man, _ = repo.read("data/manual.json")
    man_items = (man or {}).get("items", [])
    previous = hist["posted"] + [{"key": i["key"], "title": i.get("title", ""), "uploader": i.get("uploader", ""),
                                  "hashes": i.get("hashes", []),
                                  "posted_at": i.get("posted_at") or i.get("uploaded_at")} for i in man_items]

    platform = (info.get("extractor_key") or "").lower() or "link"
    clip = {"key": f"{'tiktok' if 'tiktok' in platform else 'youtube' if 'youtube' in platform else platform}:{info.get('id')}",
            "platform": "tiktok" if "tiktok" in platform else platform, "url": url,
            "title": info.get("title") or "", "description": (info.get("description") or "")[:500],
            "uploader": info.get("uploader") or info.get("channel") or "",
            "uploader_handle": info.get("uploader_id") or "", "path": path}
    event = is_event(cfg, clip["title"])
    say(f"{'ÉVÉNEMENT ' + cfg['event']['name'] if event else 'Vidéo'} : {clip['title'][:80]}")

    if any(p["key"] == clip["key"] for p in hist["posted"]) or \
            any(i["key"] == clip["key"] and i.get("status") == "posted" for i in man_items):
        say("STOP : ce lien a déjà été posté."); return
    if any(i["key"] == clip["key"] for i in man_items):
        if not post_now:
            say("STOP : ce lien est déjà en file. (Pour le publier tout de suite : "
                "python scripts/post_now.py <lien>)"); return
        say("déjà en file : on le publie quand même tout de suite (l'ancien envoi sera ignoré)")
        previous = [p for p in previous if p["key"] != clip["key"]]

    dur = media.probe(path)["duration"]
    if event:
        clip["path"] = media.best_segment(path, cfg["event"].get("best_part_sec", 90))
        say(f"gardé les {cfg['event'].get('best_part_sec', 90)} s les plus dynamiques")
    elif dur > cfg["max_duration_sec"]:
        clip["path"] = media.best_segment(path, cfg.get("long_videos", {}).get("clip_length_sec", 60))
        say(f"trop longue ({dur:.0f}s) : gardé les 60 s les plus dynamiques")

    frames = media.frames(clip["path"], Path(clip["path"]).parent / "_frames")
    clip["hashes"] = dedupe.frame_hashes(frames)
    d = cfg["dedupe"]
    dup = dedupe.is_duplicate(clip["hashes"], previous, d["frame_distance"], d["matching_frames"],
                              mirror_hashes=dedupe.frame_hashes(frames, mirrored=True))
    if dup:
        say(f"STOP : déjà posté ({dup.get('title', '')[:60]}). Pas de contenu recyclé."); return
    why = language.check(cfg, clip, clip["path"])
    if why:
        say(f"STOP : pas en anglais ({why})."); return
    if not event:
        why = variety.check(cfg, clip, previous, [])
        if why:
            say(f"STOP : variété ({why}). Réessaie dans quelques jours."); return

    from .main import build_caption
    clip["caption"] = clean_caption(clip)
    if event:
        clip["caption"] = cfg["event"].get("name") or clip["caption"]
    caption = build_caption(cfg, clip)[1]
    if event and cfg["event"].get("hashtags"):
        caption = caption.rsplit("\n", 1)[0] + "\n" + " ".join(cfg["event"]["hashtags"])
    vpath = media.make_vertical(clip["path"])
    tz = ZoneInfo(cfg["timezone"])
    now = datetime.now(timezone.utc)
    item = {"key": clip["key"], "url": url, "title": clip["caption"], "uploader": clip["uploader"],
            "caption": caption, "hashes": clip["hashes"]}

    if event or post_now:
        if not cfg.get("live"):
            say("live: false -> envoyé SANS publier (test). Mets live: true pour publier pour de vrai.")
            instagram.post(vpath, caption, cfg["targets"]["instagram"], publish=False)
            return
        mid = instagram.post(vpath, caption, cfg["targets"]["instagram"])
        res = {"instagram": mid}
        if cfg["targets"]["instagram"].get("also_story"):
            try:
                res["instagram_story"] = instagram.post_story(vpath, cfg["targets"]["instagram"])
                say("Story publiée aussi ✅")
            except Exception as e:
                say(f"(story non publiée : {str(e)[:120]})")
        item |= {"status": "posted", "posted_at": datetime.now(tz).isoformat(timespec="seconds"),
                 "results": res}
        repo.add_manual_item(item)
        say(f"PUBLIÉ sur Instagram ✅ (id {mid})")
        return

    # queue for the next slots (max = slots in the next 24 h, uploads expire after 24 h)
    pending = [i for i in man_items if i.get("status") == "queued"
               and i["key"] not in {p["key"] for p in hist["posted"]}
               and now - datetime.fromisoformat(i["uploaded_at"]) < timedelta(hours=23, minutes=30)]
    free = len(slots_ahead(cfg, now)) - len(pending)
    if free <= 0:
        say("File pleine pour les prochaines 24 h (2 posts/jour). Recopie ce lien demain après 12h.")
        return
    container = instagram.post(vpath, caption, cfg["targets"]["instagram"], publish=False)
    cid = re.search(r"container (\S+)", container).group(1)
    item |= {"status": "queued", "container_id": cid,
             "uploaded_at": now.isoformat(timespec="seconds")}
    if cfg["targets"]["instagram"].get("also_story"):
        try:
            sc = instagram.post_story(vpath, cfg["targets"]["instagram"], publish=False)
            item["story_container_id"] = re.search(r"container (\S+)", sc).group(1)
        except Exception as e:
            say(f"(story non préparée : {str(e)[:120]})")
    repo.add_manual_item(item)
    nxt = slots_ahead(cfg, now)[len(pending)]
    say(f"EN FILE ✅ : sera publié le {nxt:%d/%m à %H:%M}")
