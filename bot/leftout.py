"""The blacklist: the creators who are never reposted, because they asked for it (bot/comments.py) or because you
do not want them (config: blocked_creators). Nobody leaves it by taking another name, or through somebody else:
  TikTok gives every account a number that never changes. Whoever has a number of the list is on it, and so is
  every name that goes with this number.
  Their videos are known by their pictures: the bot refuses them also when another account puts them online, even
  cut, made longer, zoomed, faster or turned left to right. That is the only reason why it still reads their page,
  once a week.

This repository is public: a name is kept as a print (variety.hidden). Who it is stands on two closed cards
(bot/vault.py): one for the bot, that the key of its Buffer account opens, and one for you, for the app.

data/left_out.json: "lock" (what closes the bot's cards), "for" (whose code opens yours), "who" {print of a name: {
  "same": the prints of their other names and of their number, "id": the one of the number, "reposts": they only put
  the videos of others online, "card" (the bot's), "box" (yours), "next": when their page is read again,
  "videos": {print of a video: the prints of its pictures one after the other, the bot's five (media.frames) and
  then two a second (media.strip; zeros: a picture like many others), or how many times it could not be read}}}
A card: "names" (today's first), "why" (asked, you, adult, copy), "on" which day; the bot's one also has the
"number" and "todo", their videos to look at, the most seen first.
docs/data/left_out.json, for the app: "for", "who" [{"id", "box", "n": how many of their videos are known}].

    python -m bot.leftout NAME...       puts somebody on the list
"""
import contextlib
import copy
import io
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import dedupe, media, sources, variety, vault
from .state import LEFT_OUT as FILE, ROOT

APP = ROOT / "docs" / "data" / "left_out.json"
AT_ONCE = 30        # videos looked at in one run
TRIES = 3           # runs that try to read a video
AGAIN = 7           # days between two readings of a page
MOST = 1000         # videos of a page
WHY = ("", "copy", "adult", "you", "asked")             # the last one counts, when there are several
MIRROR = 0x5555555555555555                             # a picture turned left to right: every second bit of its print changes
FIVE = 5 * 16                                           # characters of the first five prints
NEAR = 14                                               # bits that may change in a picture that was zoomed or partly hidden
COMMON = 1 / 200                                        # a picture that looks like those of more clips than that says nothing
SPEEDS = (1, 1.05, 1.1, 1.15, 1.25, .95, .9, .85, .8)
BLANK = {"names": [], "number": "", "why": "", "on": "", "todo": []}


def load() -> dict:
    """A damaged file never stops the posts: comments.json and config.yaml still say who is on the list."""
    try:
        mem = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
        assert all(isinstance(w["same"], list) and isinstance(w["videos"], dict) for w in mem.get("who", {}).values())
        return mem
    except (ValueError, KeyError, TypeError, AttributeError, AssertionError) as e:
        print(f"::warning::{FILE.name} is damaged: {str(e)[:100]}")
        return {}


class Blacklist:
    """The list, opened, with those of config.yaml on it. done() saves it."""

    def __init__(self, cfg: dict):
        self.cfg, self.key, mem = cfg, os.environ.get("BUFFER_API_KEY", "").strip(), load()
        self.who, self.lock = mem.get("who", {}), vault.reader(self.key) if self.key else mem.get("lock", "")
        for w in self.who.values():
            if self.lock != mem.get("lock"):                # Buffer has given another key
                w.pop("card", None)
            if vault.READER != mem.get("for"):              # you have another code
                w.pop("box", None)
        self.you = variety.creator(cfg["targets"]["tiktok"].get("account"))
        self.cards = {p: self._open(w) for p, w in self.who.items()}
        self.before = copy.deepcopy(self.cards)
        names = cfg.get("blocked_creators") or []
        for n in names:                                     # ("lichkean" is a piece of "LichkeanVO", not somebody else)
            if not any(variety.creator(n) != variety.creator(o) and variety.creator(n) in variety.creator(o) for o in names):
                self.meet([n], why="adult" if n in (cfg.get("adult_creators") or []) else "you")

    def _open(self, w: dict) -> dict | None:
        """What stands on the bot's card. None: not for whoever runs this."""
        try:
            return vault.look(w["card"], self.key) if w.get("card") else copy.deepcopy(BLANK)
        except Exception:
            return None

    def find(self, prints: set) -> str | None:
        return next((p for p, w in self.who.items() if p in prints or not prints.isdisjoint(w["same"])), None)

    def new(self, p: str) -> str:
        self.who[p], self.cards[p] = {"same": [], "videos": {}}, copy.deepcopy(BLANK)
        return p

    def meet(self, names: list, number="", why: str = "", on: str = "", today: bool = False) -> str | None:
        """An account with these names and this number: its place on the list, None when it is not on it.
        why: puts it on the list. today: this is the name it has now."""
        names = [n for n in dict.fromkeys(str(x or "").strip().lstrip("@") for x in names) if variety.creator(n) not in ("", self.you)]
        number = str(number or "") if re.fullmatch(r"\d{5,}", str(number or "")) else ""
        theirs, by_number = {variety.hidden(x) for x in [*names, number] if x}, number and variety.hidden(number)
        p = self.find(theirs) or (self.new(variety.hidden(names[0])) if why and names else None)
        if not p:
            return None
        w, card = self.who[p], self.cards[p]
        if number and w.get("id", by_number) != by_number:      # somebody else took a name they had: refused, no more
            return p
        if number:
            w["id"] = by_number
        w["same"] = sorted({*w["same"], *theirs} - {p})
        if card is not None:
            have = {variety.creator(n) for n in names[:today]}
            card["names"] = names[:today] + [n for n in card["names"] if variety.creator(n) not in have]
            card["names"] += [n for n in names if variety.creator(n) not in {variety.creator(x) for x in card["names"]}]
            card["number"] = card["number"] or number
            self.say(p, why, on)
        return p

    def say(self, p: str, why: str, on: str) -> None:
        card = self.cards[p]
        if card is not None and WHY.index(why) > WHY.index(card["why"]):
            card.update(why=why, on=on or card["on"])

    def done(self) -> None:
        yours = lambda card: {k: (card or BLANK)[k] for k in ("names", "why", "on")}
        for p, w in self.who.items():
            card, before = self.cards[p], self.before.get(p)
            if card and card["names"]:
                w["reposts"] = card["why"] == "copy"
                if not w.get("box") or yours(card) != yours(before):
                    w["box"] = vault.close(yours(card))
                if self.lock and (not w.get("card") or card != before):
                    w["card"] = vault.close(card, self.lock)
        mem = {"lock": self.lock, "for": vault.READER, "who": self.who}
        if mem != load():
            FILE.write_text(json.dumps(mem, indent=1) + "\n", encoding="utf-8")
        self.cfg["left_out"] = set(self.cfg.get("left_out", ())) | {x for p, w in self.who.items() for x in (p, *w["same"])}


def add(cfg: dict, names: list, why: str, on: str = "", number="", video: str = "", hashes: list | None = None) -> None:
    """Puts somebody on the list, for good. video, hashes: one of their videos, and its pictures."""
    b = Blacklist(cfg)
    p = b.meet(names, number, why, on)
    if p and hashes:
        videos, v = b.who[p]["videos"], variety.hidden(video.split(":")[-1])
        videos[v] = videos[v] if isinstance(videos.get(v), str) else "".join(hashes).ljust(FIVE, "0")
    b.done()


def refresh(cfg: dict, hist: dict, asked: dict) -> None:
    """Their numbers and their other names, from every clip the bot has seen. asked: {print of a name: day} (comments.json)."""
    from . import aside, pool
    b = Blacklist(cfg)
    for name, on in asked.items():
        p = b.find({name}) or b.new(name)
        b.say(p, "copy" if b.who[p].get("reposts") else "asked", on)
    clips = [c for c in [*pool.load()["items"].values(), *aside.load()["clips"], *hist["posted"]] if "tiktok.com" in (c.get("url") or "")]
    seen = {(str(c.get("uploader") or ""), str(c.get("uploader_handle") or c.get("number") or "")) for c in clips}
    for _ in range(2):                                      # (a number gives a name, which gives other clips)
        for name, number in sorted(seen):
            b.meet([name], number)
    b.done()


def same(cfg: dict, hashes: list[str], seconds: float | None) -> bool:
    """These five pictures of a clip that lasts so long are in one of their videos: at the same moments, or in the
    same rhythm. (dedupe.is_duplicate looks for them anywhere in the video: with hundreds of videos, three dark
    pictures always look like one of somebody's.)"""
    near, enough = cfg["dedupe"]["frame_distance"], cfg["dedupe"]["matching_frames"]
    clip = [int(h, 16) for h in hashes or []]
    for v in (v for w in load().get("who", {}).values() for v in w["videos"].values() if isinstance(v, str)):
        theirs = [int(v[i:i + 16], 16) for i in range(0, len(v), 16)]
        for new in (clip, [n ^ MIRROR for n in clip]):
            if sum(_useful(o) and (n ^ o).bit_count() <= near for n, o in zip(new, theirs[:5])) >= enough \
                    or seconds and _rhythm(new, seconds, theirs[5:]) >= enough:
                return True
    return False


def _useful(n: int) -> bool:
    return 4 < n.bit_count() < 60                           # (not a black picture)


def _rhythm(new: list[int], seconds: float, theirs: list[int]) -> int:
    """How many of the five pictures follow each other in the long row of theirs as they do in the clip, whatever its
    beginning, its end and its speed. Those that look alike count once."""
    apart = lambda n, o: (n ^ o).bit_count() > NEAR
    found = [(i, j) for i, n in enumerate(new) for j, o in enumerate(theirs) if (n ^ o).bit_count() <= NEAR and _useful(o)]
    best = 0
    for speed in SPEEDS if len({i for i, _ in found}) > 1 else ():
        starts = sorted((j / 2 - speed * seconds * (.1 + .2 * i), i, j) for i, j in found)      # where the clip would begin in it
        for a, (first, *_) in enumerate(starts):
            here = []
            for start, i, j in starts[a:]:
                if start > first + 1:                       # (within a second)
                    break
                if all(apart(new[i], new[k]) and apart(theirs[j], theirs[m]) for k, m in here):
                    here.append((i, j))
            best = max(best, len(here))
    return best


def _row(prints: list[str], clips: list[list[int]]) -> str:
    """The long row of a video, without the pictures that look like those of several of your clips: a dark scene, a
    face in the middle. (With them, one long dark video looked like a clip out of twenty.)"""
    like = lambda n, clip: any((n ^ o).bit_count() <= NEAR or (n ^ o ^ MIRROR).bit_count() <= NEAR for o in clip)
    return "".join("0" * 16 if sum(like(int(h, 16), c) for c in clips) > max(2, len(clips) * COMMON) else h for h in prints)


def learn(cfg: dict, hist: dict) -> None:
    """Looks once at each of their videos and keeps the prints of its pictures, nothing else. Not at those of an
    account that puts the videos of others online: these are not theirs."""
    from .main import WORK
    b, left, today = Blacklist(cfg), AT_ONCE, datetime.now(timezone.utc).date()
    clips = [[int(h, 16) for h in p["hashes"]] for p in hist["posted"] if p.get("hashes")]
    for p in sorted(b.who, key=lambda p: -WHY.index((b.cards[p] or BLANK)["why"])):
        w, card = b.who[p], b.cards[p]
        if not card or not card["names"] or card["why"] == "copy":
            continue
        of = lambda v: w["videos"].get(variety.hidden(v), 0)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):       # (the log is public)
            if w.get("next", "") <= today.isoformat():
                page = _page(card)
                w["next"] = (today + timedelta(days=AGAIN if page else 1)).isoformat()
                if page:
                    b.meet([page[0]["uploader"]], page[0]["uploader_handle"], today=True)
                    videos = [c["key"].split(":")[1] for c in sorted(page, key=lambda c: -(c.get("views") or 0))]
                    card["todo"] = [v for v in videos if of(v) in range(TRIES) or isinstance(of(v), str) and len(of(v)) <= FIVE]
            now, later = card["todo"][:left], card["todo"][left:]
            with ThreadPoolExecutor(4) as ex:
                for v, pictures in zip(now, ex.map(lambda v: _look(v, clips, WORK), now)):
                    w["videos"][variety.hidden(v)] = pictures or (of(v) if isinstance(of(v), str) else of(v) + 1)
        left -= len(now)
        card["todo"] = later + [v for v in now if of(v) in range(TRIES)]
    b.done()
    print(f"blacklist: {len(b.who)} accounts, the pictures of {sum(map(known, b.who.values()))} videos, "
          f"{sum(len(c['todo']) for c in b.cards.values() if c)} to come")


def known(w: dict) -> int:
    return sum(isinstance(v, str) for v in w["videos"].values())


def _page(card: dict) -> list[dict]:
    """Their videos. TikTok opens a page by its number too, whatever its name is today."""
    for who in filter(None, [card["number"], *card["names"]]):
        found = sources._list_one("tiktok", f"https://www.tiktok.com/@{who}", MOST)
        page = [c for c in found if not card["number"] or str(c["uploader_handle"]) == card["number"]]
        if page:
            return page
    return []


def _look(video: str, clips: list, work: Path) -> str | None:
    """The prints of the pictures of a video. None: it cannot be read (photos, or no longer there)."""
    try:
        clip = sources.download({"key": f"tiktok:{video}", "platform": "tiktok", "url": f"https://www.tiktok.com/@_/video/{video}", "title": "",
                                 "description": "", "uploader": "", "uploader_handle": "", "duration": None}, work)
        return clip and "".join(dedupe.frame_hashes(media.frames(clip["path"], work / "frames"))).ljust(FIVE, "0") \
            + _row(dedupe.frame_hashes(media.strip(clip["path"])), clips)
    except Exception:
        return None


def show() -> None:
    """The list, for the app. Only your code opens the names."""
    mem = load()
    if mem.get("who"):
        out = {"for": mem.get("for", ""), "who": [{"id": p, "box": w.get("box", ""), "n": known(w)} for p, w in mem["who"].items()]}
        APP.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    from .state import load_config
    for NAME in sys.argv[1:]:
        add(load_config(), [NAME], "you", datetime.now(timezone.utc).date().isoformat())
    show()
    print(f"blacklist: {len(load().get('who', {}))} accounts")
