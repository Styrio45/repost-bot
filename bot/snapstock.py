"""The videos that wait for each Snapchat account, made ahead of time.

    python -m bot.snapstock need    prints what is missing, for .github/workflows/snapchat-videos.yml
    python -m bot.snapstock make    makes it

Reposts are the base: the videos of the creators who said yes ("Il a dit oui" in the app), the most
watched first and each one once, with a line of our own on the picture and the creator's name. Quizzes
(bot/quiz.py) go between them and take every place that is left. docs/data/snapstock.json is the list,
written only here. bot/snap.py publishes from it and writes what became of each video in snap.json.
"""
import copy
import hashlib
import json
import os
import random
import re
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from itertools import zip_longest
from pathlib import Path
from statistics import median

from . import quiz, snap
from .state import ROOT, load_config

SECONDS = (5, 60)                       # what Spotlight takes
RECENT = 200                            # how far back we read a creator's profile
TRIES = 10                              # clips downloaded at most for one account in one run
FAILS = 3                               # quizzes in a row that cannot be drawn: something else is wrong
WORK = ROOT / "work" / "stock"


class Unfit(Exception):
    """Why a clip is not for us: we do not look at it again."""


# ---------- the list ----------
def load(cfg: dict) -> dict:
    known = snap.stock()
    return {"accounts": {a["id"]: known.get(a["id"], []) for a in cfg["snapchat"]["accounts"]}}


def save(s: dict) -> None:
    if s["accounts"] == snap.stock():
        return                                              # nothing new: no commit, no new page
    s["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    snap.STOCK.write_text(json.dumps(s, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def waiting(a: dict, stock: list[dict]) -> list[dict]:
    """Those not used yet, and whose creator still agrees."""
    used = {i["id"] for i in a["items"]}
    return [i for i in stock if i["id"] not in used and snap.allowed(a, i)]


def missing(cfg: dict, a: dict, wait: list[dict]) -> tuple[int, int]:
    """How many reposts and quizzes to make: two reposts for one quiz, and quizzes alone while there is no repost."""
    size = cfg["snapchat"]["stock"]
    theirs = sum(bool(i["creator"]) for i in wait)
    reposts = max(0, size - size // 3 - theirs) if any(c.get("state") == "yes" for c in a.get("creators", [])) else 0
    return reposts, max(0, size - len(wait)) if a["id"] in quiz.KINDS else 0


# ---------- quizzes ----------
def draw(v: dict) -> tuple[str, str]:
    """The video of a quiz and its small picture (quiz/make.mjs)."""
    recipe, out = WORK / f"{v['id']}.json", WORK / f"{v['id']}.mp4"
    recipe.write_text(json.dumps(v["show"], ensure_ascii=False), encoding="utf-8")
    subprocess.run(["node", "make.mjs", str(recipe), str(out)], cwd=ROOT / "quiz", check=True, timeout=900, env=os.environ | {"PY": sys.executable})
    return str(out), str(out.with_suffix(".jpg"))


def learn(known: dict, a: dict) -> dict:
    """How each kind of quiz does on this account: 1 = like the others, 1.4 = twice as many views."""
    views = {i["id"]: i["views"] for i in a["items"] if i["state"] == "live" and i.get("views")
             and datetime.now(timezone.utc) - snap.when(i["at"]) > timedelta(days=2)}
    for v in known["videos"]:
        if v["id"] in views:
            v["views"] = views[v["id"]]
    seen = defaultdict(list)
    for v in known["videos"]:
        if v.get("views"):
            seen[v["kind"]].append(v["views"])
    usual = median([n for ns in seen.values() for n in ns] or [1])
    return {k: min(2, max(.5, (median(ns) / usual) ** .5)) for k, ns in seen.items() if len(ns) > 1}


# ---------- reposts ----------
def theirs(a: dict, clips: dict) -> list[dict]:
    """The videos of the creators who said yes: never used, the most watched first, one creator after the other."""
    from . import sources
    last = {c.get("who", ""): c["on"] for c in clips.values()}
    names = [c["name"] for c in a.get("creators", []) if c.get("state") == "yes"]
    each = []
    for name in sorted(names, key=lambda n: last.get(n.lower(), "")):       # those not seen for a while begin
        found = sources._list_one("tiktok", f"https://www.tiktok.com/@{name}", RECENT)
        fit = [c | {"creator": name} for c in found if c["key"] not in clips and SECONDS[0] <= (c["duration"] or 0) <= SECONDS[1]]
        each.append(sorted(fit, key=lambda c: -c["views"]))
    return [c for row in zip_longest(*each) for c in row if c]


def comment(rnd, a: dict, clip: dict, before: list[str]) -> str:
    """A line of our own that fits this video, not one of the last ones."""
    about = next((c.get("about", "") for c in a["creators"] if c["name"] == clip["creator"]), "")
    text = f"{clip['title']} {clip.get('description', '')} {about}".lower().replace("#", " ")
    fits = [line for theme, words, line in quiz.rows("notes") if theme == a["id"] and
            (not words or any(re.search(rf"(?<!\w){re.escape(w.strip())}(?!\w)", text) for w in words.split(",")))]
    return rnd.choice([x for x in fits if x not in before[-4:]] or fits or ["RATE IT OUT OF 10"])


def dress(path: str, name: str, note: dict) -> str:
    """The creator's video, full screen, with their name on it and our line during the first seconds."""
    recipe, png, out = WORK / f"{name}.json", WORK / f"{name}.png", WORK / f"{name}.mp4"
    recipe.write_text(json.dumps(note, ensure_ascii=False), encoding="utf-8")
    subprocess.run(["node", "note.mjs", str(recipe), str(png)], cwd=ROOT / "quiz", check=True, timeout=120)
    sound = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", path],
                           capture_output=True, text=True).stdout.strip()
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-loop", "1", "-t", "7", "-i", str(png), "-i", str(png.with_suffix("")) + "-name.png",
         "-f", "lavfi", "-t", str(SECONDS[1]), "-i", "anullsrc=r=48000:cl=stereo", "-filter_complex",
         "[0:v]scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,setsar=1,fps=30[v];"
         "[1:v]format=rgba,fade=in:st=0.3:d=0.3:alpha=1,fade=out:st=5.6:d=0.4:alpha=1[n];"
         "[v][2:v]overlay[x];[x][n]overlay=eof_action=pass,format=yuv420p[out]",
         "-map", "[out]", "-map", "0:a:0" if sound else "3:a", "-shortest", "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-maxrate", "7M", "-bufsize", "14M",
         "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", "-t", str(SECONDS[1]), "-movflags", "+faststart", str(out)], check=True, timeout=600)
    return str(out)


def repost(a: dict, clip: dict, clips: dict) -> tuple[dict, str, str] | None:
    """(the item, its video, its picture), None when the clip does not come. clips: those already used or left out."""
    from . import captions, dedupe, media, sources
    from .posters.snapchat import describe
    key, got = clip["key"], sources.download(clip, WORK)
    if not got:
        return None
    size = media.probe(got["path"])
    if size["height"] < 1.7 * size["width"] or size["width"] < 700:
        raise Unfit("not full screen")
    if not SECONDS[0] <= size["duration"] <= SECONDS[1] + 1:
        raise Unfit("too long or too short")
    prints = dedupe.frame_hashes(media.frames(got["path"], WORK))
    if dedupe.is_duplicate(prints, [c for c in clips.values() if c.get("hashes")], 10, 3):
        raise Unfit("already used")
    rnd = random.Random(key)
    line = comment(rnd, a, got, [c["note"] for c in clips.values() if c.get("note")])
    name = f"{a['id']}-{key.split(':')[1]}"
    path = dress(got["path"], name, {"theme": a["id"] if a["id"] in quiz.KINDS else "foot", "look": rnd.choice(quiz.LOOKS.get(a["id"], ["night"])), "note": line, "credit": f"@{clip['creator']}"})
    title = captions.clean(got | {"platform": "tiktok"}) or line.capitalize()
    clips[key] = {"who": clip["creator"].lower(), "note": line, "hashes": prints}
    return ({"id": name, "kind": "repost", "title": title, "creator": clip["creator"], "source": clip["url"],
             "caption": describe(title, clip["creator"], got.get("creator_tags", [])[:8] + quiz.TAGS.get(a["id"], [])[:2])}, path, media.thumbnail(path))


# ---------- all of it ----------
def keep(rel, item: dict, video: str, picture: str | None) -> dict:
    """Puts a video in the bot's storage, where the app and bot/snap.py find it."""
    from . import media
    data = Path(video).read_bytes()
    item.update(video=rel.upload(video, f"{item['id']}.mp4", "video/mp4"), sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
                duration=round(media.probe(video)["duration"]), made=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    if picture:
        item["thumb"] = rel.upload(picture, f"{item['id']}.jpg", "image/jpeg")
    return item


def make(cfg: dict, storage) -> bool:
    """Fills the list of every account. storage: opens the bot's storage. Returns False when something is still missing."""
    d, s, mem, rel, fine = snap.load(cfg), load(cfg), quiz.load(), None, True
    WORK.mkdir(parents=True, exist_ok=True)
    today = datetime.now(timezone.utc).date().isoformat()
    for a in d["accounts"]:
        wait = s["accounts"][a["id"]] = waiting(a, s["accounts"][a["id"]])
        known = mem.setdefault(a["id"], {"used": {}, "videos": []})
        clips, likes = known.setdefault("clips", {}), learn(known, a)
        reposts, _ = missing(cfg, a, wait)
        for clip in (theirs(a, clips)[:TRIES] if reposts else []):
            if not reposts:
                break
            try:
                made = repost(a, clip, clips)
            except (Unfit, subprocess.SubprocessError, OSError) as e:       # the others go on
                print(f"{a['id']}: {clip['key']} left out: {str(e)[:300]}")
                clips[clip["key"]] = {"why": str(e)[:80] if isinstance(e, Unfit) else "unreadable", "on": today}
                continue
            if not made:
                continue
            rel = rel or storage()
            wait.append(keep(rel, *made))
            clips[clip["key"]]["on"] = today
            reposts -= 1
            quiz.save(mem), save(s)                         # an interrupted run loses nothing
            print(f"{a['id']}: {wait[-1]['id']} ready | {wait[-1]['caption']}")
        _, quizzes = missing(cfg, a, wait)
        after, failed = mem, 0                              # what will have been asked once this video is stored
        while quizzes and failed < FAILS:
            after = copy.deepcopy(after)
            v = quiz.video(after, a["id"], likes)
            try:
                video, picture = draw(v)
            except (subprocess.SubprocessError, OSError) as e:
                print(f"::warning::{v['id']} not drawn: {str(e)[:300]}")
                failed += 1                                 # the next one is another quiz
                continue
            rel = rel or storage()
            wait.append(keep(rel, {"id": v["id"], "kind": v["kind"], "title": v["label"], "creator": "", "caption": v["caption"]}, video, picture))
            mem, failed, quizzes = after, 0, quizzes - 1
            quiz.save(mem), save(s)
            print(f"{a['id']}: {v['id']} ready | {v['caption']}")
        fine = fine and not quizzes
    quiz.save(mem), save(s)
    clean(rel or storage(), d, s)
    return fine


def clean(rel, d: dict, s: dict) -> None:
    """Deletes the videos nobody waits for any more; the small pictures stay as long as the app shows them."""
    items = [i for a in d["accounts"] for i in a["items"]]
    wait = [i for l in s["accounts"].values() for i in l] + [i for i in items if i["state"] in ("ready", "given", "hand")]
    names = {f"{i['id']}.{ext}" for i in wait for ext in ("mp4", "jpg")} | {f"{i['id']}.jpg" for i in items}
    for name, asset in rel.assets().items():
        if name not in names:
            rel.delete(asset)


def main(what: str) -> int:
    cfg = load_config()
    if what == "need":
        d, s = snap.load(cfg), load(cfg)
        lack = {a["id"]: missing(cfg, a, waiting(a, s["accounts"][a["id"]])) for a in d["accounts"]}
        print(f"make={'yes' if any(any(x) for x in lack.values()) else 'no'}")
        return 0
    from .storage import Release
    return 0 if make(cfg, lambda: Release("snap", "File d'attente Snapchat")) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "need"))
