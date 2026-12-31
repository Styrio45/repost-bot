"""YouTube first (since 31 December 2026): what the bot finds comes from there before TikTok.

GitHub's servers can search YouTube but not download from it. Your own computer does that part, quietly
(pc/astra.ps1):
  - the bot says which videos it wants, the best first: docs/data/youtube.json, "wanted"
  - your computer puts them in the release "youtube" of this repository, a draft that only you can see:
    <id>.zip, with video.mp4, sound.m4a and info.json; pc.json says when it came, and which videos YouTube
    no longer has
  - the bot tries them like its other finds, before those of TikTok (config: youtube.per_day), and deletes
    the files that it no longer needs

Without your computer nothing stops: the videos come from TikTok.
"""
import io
import json
import os
import re
import subprocess
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import requests

from . import variety
from .state import ROOT

API = "https://api.github.com"
TAG = "youtube"
FILE = ROOT / "docs" / "data" / "youtube.json"
FILES: dict = {}        # {key: its file}: what your computer has given, read at the start of a run
BOX: dict = {}          # the release: its id, all its files, and what your computer says about itself ("pc")


def settings(cfg: dict) -> dict:
    return {"stock": 40, "per_day": 3, "per_creator": 4, "search_hours": 20} | (cfg.get("youtube") or {})


def _ask(method: str, path: str, **k):
    url = path if path.startswith("http") else f"{API}/repos/{os.environ['GITHUB_REPOSITORY']}{path}"
    h = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"} | k.pop("headers", {})
    r = getattr(requests, method)(url, headers=h, timeout=k.pop("timeout", 60), **k)
    r.raise_for_status()
    return r


def _content(asset: dict) -> bytes:
    return _ask("get", asset["url"], headers={"Accept": "application/octet-stream"}, timeout=300).content


def look(create: bool = False) -> None:
    """What your computer has given so far. When GitHub does not answer: nothing, and TikTok goes on."""
    FILES.clear()
    BOX.clear()
    if not os.environ.get("GITHUB_TOKEN") or not os.environ.get("GITHUB_REPOSITORY"):
        return
    try:
        box = next((r for r in _ask("get", "/releases", params={"per_page": 100}).json() if r["draft"] and r["tag_name"] == TAG), None)
        if not box and create:
            box = _ask("post", "/releases", json={
                "tag_name": TAG, "name": "Vidéos YouTube (de ton ordinateur)", "draft": True,
                "body": "Ton ordinateur dépose ici les vidéos choisies par le robot. Brouillon : personne d'autre ne le voit."}).json()
        if not box:
            return
        assets, page = [], 1
        while len(assets) == 100 * (page - 1):
            assets += _ask("get", f"/releases/{box['id']}/assets", params={"per_page": 100, "page": page}).json()
            page += 1
        assets = {a["name"]: a for a in assets if a.get("state", "uploaded") == "uploaded"}
        BOX.update(id=box["id"], assets=assets)
        if "pc.json" in assets:
            BOX["pc"] = json.loads(_content(assets["pc.json"]).decode("utf-8-sig"))
        FILES.update({f"youtube:{n[:-4]}": a for n, a in assets.items() if re.fullmatch(r"[\w-]{11}\.zip", n)})
    except Exception as e:
        print(f"::warning::the videos of your computer were not read: {str(e)[:200]}")


def fetch(cand: dict, workdir: Path) -> tuple[Path, dict]:
    """One of those videos, whole, and what YouTube says about it."""
    safe = cand["key"].replace(":", "_")
    folder, path, info = workdir / safe, workdir / f"{safe}.mp4", {}
    folder.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(_content(FILES[cand["key"]]))) as z:
        there = set(z.namelist())
        for name in {"video.mp4", "sound.m4a"} & there:
            (folder / name).write_bytes(z.read(name))
        if "info.json" in there:
            info = json.loads(z.read("info.json").decode("utf-8-sig"))
    apart = (folder / "sound.m4a").exists()                 # YouTube gives the pictures and the sound apart
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(folder / "video.mp4"),
                    *(["-i", str(folder / "sound.m4a")] if apart else []), "-map", "0:v:0", "-map", "1:a:0" if apart else "0:a:0?",
                    "-c", "copy", "-movflags", "+faststart", str(path)], check=True, timeout=300, capture_output=True)
    return path, info


def is_one(clip: dict) -> bool:
    return str(clip.get("key")).startswith("youtube:")


def enough(cfg: dict, day: str, posts: list[dict]) -> bool:
    """That day has its videos of YouTube already: the others come from your list and from TikTok."""
    return sum(is_one(p) and str(p.get("posted_at", ""))[:10] == day for p in posts) >= settings(cfg)["per_day"]


def channels(items: dict) -> list[str]:
    """The pages of the creators who have already given several videos that fit: their other videos are worth a look.
    (Not their page of Shorts: it says neither how long they are nor how much they were seen.)"""
    n = Counter(i["uploader_handle"] for i in items.values() if is_one(i) and i.get("status") in ("wanted", "waiting", "later", "posted")
                and str(i.get("uploader_handle")).startswith("@"))
    return [f"https://www.youtube.com/{who}/videos" for who, k in n.most_common(12) if k >= 2]


def note(cfg: dict, hist: dict) -> None:
    """The videos that YouTube no longer has, says your computer: they are not asked for again."""
    from . import aside
    no = {f"youtube:{k}": str(why)[:120] for k, why in ((BOX.get("pc") or {}).get("no") or {}).items() if re.fullmatch(r"[\w-]{11}", k)}
    a, changed = aside.load(), False
    for c in a["clips"]:
        if c["key"] in no and not c.get("gone"):
            c["gone"], changed = f"no longer available: {no[c['key']]}", True
    if changed:
        aside.save(a)
    mine = aside.keys(a)
    for k, why in no.items():
        if k not in mine:
            hist["rejected"].setdefault(k, f"not available: {why}")


def _open(cfg: dict, hist: dict, q: dict) -> list[dict]:
    """The videos of YouTube that can still go out, those of your list first."""
    from . import aside, pool
    a = aside.load()
    state = aside.states(cfg, hist, q, a)
    yours = aside.in_order([c | {"list": True} for c in a["clips"] if is_one(c) and state[c["key"]] in ("computer", "left") and c.get("rank") != 2
                            and not c.get("file") and not variety.unwanted(cfg, c)], cfg)
    waiting = {i["key"] for i in q.get("items", [])}
    found = [i for i in pool.load()["items"].values() if is_one(i) and i.get("status") in ("wanted", "waiting", "later") and i["key"] not in waiting]
    scenes = sorted((i for i in found if variety.good_voice(cfg, i)), key=lambda i: -variety.voice_rank(i))
    rest = [i for i in found if variety.kind(cfg, i) != "voice-over"]
    return yours + scenes + sorted(rest, key=lambda i: -(i.get("score") or 0))


def wanted(cfg: dict, hist: dict, q: dict) -> list[dict]:
    """The videos to ask your computer for: what is missing to have `stock` of them ahead, each kind with its share
    of the week, never too many of the same creator; the most needed first."""
    s, share = settings(cfg), variety.week(cfg) or {"other": 1}
    open_, lines = _open(cfg, hist, q), {st: [] for st in share}
    have, by = Counter(), Counter()
    for c in open_:
        st = variety.in_week(cfg, variety.kind(cfg, c))
        if c["key"] in FILES:
            have[st] += 1
            by[variety.creator(c.get("uploader"))] += 1
        elif st in lines:
            lines[st].append(c)
    out, whole = [], sum(share.values())
    while sum(have.values()) < s["stock"] and any(share[st] and lines[st] for st in lines):
        n = sum(have.values()) + 1
        st = max((x for x in lines if lines[x] and share[x]), key=lambda x: share[x] / whole * n - have[x])
        c = lines[st].pop(0)
        if by[variety.creator(c.get("uploader"))] >= s["per_creator"]:
            continue
        have[st] += 1
        by[variety.creator(c.get("uploader"))] += 1
        out.append(c | {"kind": variety.kind(cfg, c)})
    return out


def clean(hist: dict, q: dict) -> None:
    """Deletes the files of the videos that have gone out, or that did not fit."""
    from . import aside, pool
    a, items, posted = aside.load(), pool.load()["items"], {p["key"] for p in hist["posted"]}
    open_ = {c["key"] for c in a["clips"] if not c.get("gone")} | {k for k, i in items.items() if i.get("status") != "rejected"}
    keep = (open_ | {i["key"] for i in q["items"]}) - posted - (hist["rejected"].keys() - aside.keys(a))
    for k in [k for k in FILES if k not in keep]:
        _ask("delete", FILES[k]["url"])
        del FILES[k]


def show(cfg: dict, hist: dict, q: dict, now: datetime) -> None:
    """The list for your computer, and the figures of the app."""
    old = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
    pc = BOX.get("pc") or old.get("pc")
    waiting = [i for i in q["items"] if is_one(i) and i["state"] == "ready"]
    ask = wanted(cfg, hist, q)
    FILE.write_text(json.dumps({
        "updated": now.astimezone(timezone.utc).isoformat(timespec="seconds"), "release": BOX.get("id") or old.get("release"),
        "ready": len(FILES.keys() - {i["key"] for i in waiting}), "waiting": len(waiting),
        "posted": sum(is_one(p) and str((p.get("results") or {}).get("tiktok", "")) != "" for p in hist["posted"]),
        "pc": {k: pc[k] for k in ("seen", "given", "say", "version") if k in pc} if pc else None,
        "wanted": [{"id": c["key"].split(":", 1)[1], "title": c.get("title") or "", "by": c.get("uploader") or "", "sec": c.get("duration"),
                    "kind": c["kind"], "list": bool(c.get("list"))} for c in ask]}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
