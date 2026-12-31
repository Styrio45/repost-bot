"""The videos of the creators who are left out (variety.left_out), known by their pictures: the bot refuses them also
when another account has put them online again without naming anybody.

data/left_out.json: {video: the prints of its pictures, or how many times it could not be read}
"""
import json

from . import dedupe, media, sources, variety
from .state import ROOT

FILE = ROOT / "data" / "left_out.json"
AT_ONCE = 12        # videos looked at in one run
TRIES = 3           # runs that try to read a video


def load() -> dict:
    """A damaged file never stops the posts: the videos are looked at again."""
    try:
        return json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
    except ValueError as e:
        print(f"::warning::{FILE.name} is damaged: {str(e)[:100]}")
        return {}


def same(cfg: dict, hashes: list[str], mirrored: list[str] | None = None) -> bool:
    """These pictures are those of one of their videos."""
    d, theirs = cfg["dedupe"], [{"hashes": h} for h in load().values() if isinstance(h, list)]
    return bool(dedupe.is_duplicate(hashes, theirs, d["frame_distance"], d["matching_frames"], mirror_hashes=mirrored))


def learn(cfg: dict) -> None:
    """Looks once at each of their videos that the bot knows (its reserve and your list), the most seen ones first."""
    from . import aside, pool
    from .main import WORK
    noted = load()
    theirs = {c["key"]: c for c in [*pool.load()["items"].values(), *aside.load()["clips"]]
              if c["platform"] == "tiktok" and variety.unwanted(cfg, c)}
    todo = [c for k, c in theirs.items() if not isinstance(noted.get(k, 0), list) and noted.get(k, 0) < TRIES]
    for c in sorted(todo, key=lambda c: -(c.get("views") or 0))[:AT_ONCE]:
        try:
            clip = sources.download(c, WORK)
            noted[c["key"]] = dedupe.frame_hashes(media.frames(clip["path"], WORK / "frames")) if clip else noted.get(c["key"], 0) + 1
        except Exception as e:                      # a photo post, a damaged file
            noted[c["key"]] = noted.get(c["key"], 0) + 1
            print(f"{c['key']}: pictures not read ({str(e)[:120]})")
    if todo:
        FILE.write_text(json.dumps(noted, indent=1) + "\n", encoding="utf-8")
        print(f"creators left out: the pictures of {sum(isinstance(h, list) for h in noted.values())} videos are known, {max(len(todo) - AT_ONCE, 0)} to come")
