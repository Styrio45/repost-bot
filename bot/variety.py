"""Keep the feed varied: no recycled titles, no creator or topic over-used."""
import re
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher

GENERIC = {"warhammer", "40k", "40000", "lore", "grimdark", "imperium", "emperor", "astartes",
           "space marine", "chaos", "heresy", "primarch", "edit"}


def _norm(text: str) -> str:
    text = re.sub(r"#\S+|@\S+|all credits?.*", " ", (text or "").lower())
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", text)).strip()


def topic(cfg: dict, text: str) -> str | None:
    """Most specific keyword in the text (e.g. 'angron'), ignoring generic words."""
    low = (text or "").lower()
    for k in cfg["style"].get("keywords", []):
        if k.lower() not in GENERIC and re.search(rf"\b{re.escape(k.lower())}", low):
            return k.lower()
    return None


def creator(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def check(cfg: dict, clip: dict, posted: list[dict], today_picks: list[dict]) -> str | None:
    """Return why this clip would make the feed repetitive, or None if it's fine."""
    v = cfg.get("variety") or {}
    now = datetime.now(timezone.utc)
    recent = posted[-v.get("topic_window_posts", 10):]

    # 1. same (or almost same) title as something already posted = recycled content
    t = _norm(clip.get("description") or clip.get("title"))
    if len(t) >= 10:
        for p in posted[-v.get("title_check_posts", 800):] + today_picks:
            old = _norm(p.get("title"))
            if t == old or (len(t) >= 15 and SequenceMatcher(None, t, old).ratio() >= 0.85):
                return f"same title as an earlier post ({p.get('key')})"

    # 2. same creator too recently
    c = creator(clip.get("uploader"))
    days = v.get("creator_cooldown_days", 7)
    if c:
        if any(creator(p.get("uploader")) == c for p in today_picks):
            return f"creator {clip.get('uploader')} already picked today"
        for p in reversed(posted):
            try:
                when = datetime.fromisoformat(p["posted_at"])
            except Exception:
                continue
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            if now - when > timedelta(days=days):
                break
            if creator(p.get("uploader")) == c:
                return f"creator {clip.get('uploader')} posted less than {days} days ago"

    # 3. same topic too often (e.g. 3 Angron edits in a row)
    tp = topic(cfg, f"{clip.get('title','')} {clip.get('description','')}")
    if tp:
        if any(topic(cfg, f"{p.get('title','')} {p.get('description','')}") == tp for p in today_picks):
            return f"topic '{tp}' already picked today"
        used = sum(1 for p in recent if topic(cfg, p.get("title", "")) == tp)
        if used >= v.get("topic_max_in_window", 2):
            return f"topic '{tp}' used {used} times in the last {len(recent)} posts"
    return None
