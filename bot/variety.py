"""Keep the feed varied: no recycled titles, no creator or topic over-used."""
import math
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


def official(cfg: dict, clip: dict) -> bool:
    """Official Games Workshop / Warhammer+ / game-publisher content: never reposted (config: official_block)."""
    ob = cfg.get("official_block") or {}
    bad = {creator(b) for b in ob.get("creators") or []}
    who = {creator(clip.get("uploader")), creator(clip.get("uploader_handle")),
           creator(clip.get("credit")), creator(clip.get("channel"))} - {""}
    url = (clip.get("url") or "").lower()
    if bad & who or any(f"@{b}/" in url or url.endswith(f"@{b}") or f"/@{b}?" in url for b in bad):
        return True
    text = " ".join(str(clip.get(k) or "") for k in ("title", "caption", "description"))
    return any(re.search(p, text, re.I) for p in ob.get("patterns") or [])


def off_topic(cfg: dict, clip: dict) -> bool:
    """Not Warhammer 40k, game footage, reactions, other people's work (config: off_topic).
    Only for clips the bot searches itself, never for a clip you planned."""
    ot = cfg.get("off_topic") or {}
    bad = {creator(b) for b in ot.get("creators") or []}
    who = {creator(clip.get("uploader")), creator(clip.get("uploader_handle"))} - {""}
    text = " ".join(str(clip.get(k) or "") for k in ("title", "caption", "description"))
    return bool(bad & who) or any(re.search(p, text, re.I) for p in ot.get("patterns") or [])


def blocked(cfg: dict, clip: dict) -> bool:
    """Creators you never want reposted, official content (official_block) and off-topic clips
    (off_topic)."""
    return official(cfg, clip) or off_topic(cfg, clip) or unwanted(cfg, clip)


def unwanted(cfg: dict, clip: dict) -> bool:
    """A creator you never want reposted (config: blocked_creators): neither their videos nor, as far as
    the text says it, somebody else's video with their voice in it."""
    bad = {creator(b) for b in cfg.get("blocked_creators") or []} - {""}
    who = {creator(clip.get("uploader")), creator(clip.get("uploader_handle")), creator(clip.get("credit"))}
    url, said = (clip.get("url") or "").lower(), creator(_said(clip))
    return bool(bad & who) or any(f"@{b}/" in url or url.endswith(f"@{b}") or len(b) >= 6 and b in said for b in bad)


STYLE_RX = {"meme": r"meme|parody|dub\b|dubbed|be like|\bvs\.?\b|versus|\bpov\b|virgin|chad|sales pitch|"
                    r"when you|😂|🤣|\blol\b|lmao|funny|skit|comedy|joke",
            "animation": r"animat|episode|short film|cgi|blender",
            "lore": r"\blore\b|explained|story of|book \d|history of|did you know",
            "edit": r"\bedit\b|4k|cinematic|tribute|amv"}


def style(text: str) -> str:
    for name, rx in STYLE_RX.items():
        if re.search(rx, text or "", re.I):
            return name
    return "other"


VOICE = re.compile(r"voice[\s-]*(over|acting|acted|act(or|ress)s?\s*[:=@-])|voiced by|\bdub(s|bed|bing)?\b|"
                   r"#\w*(voiceover|voiceact|comicdub|fandub)|dramatic reading", re.I)
JOKE = re.compile(r"meme|parody|be like|virgin|\bchad\b|when you|😂|🤣|\blol\b|lmao|funny|skit|comedy|joke", re.I)
PART = re.compile(r"\b(?:part|pt)\b\.?\s*#?(?:\d|[iv]+\b)|\bp\.?[1-9]\b", re.I)
RUDE = re.compile(r"\b([gb]f|(girl|boy) ?friend|waifu|husbando|\w*wife|milf|thicc|sexy|sweet|scruff|kiss\w*|lick\w*|naughty|bratty|"
                  r"pregnant|seduc\w*|flirt\w*|horny|nsfw|smut|outfit|slaanesh|aids|mental)\b", re.I)


def _by(cfg: dict, clip: dict, names: str) -> bool:
    known = {creator(c) for c in (cfg.get("variety") or {}).get(names) or []}
    return bool(known & {creator(clip.get(k)) for k in ("uploader", "uploader_handle", "credit")} - {""})


def _said(clip: dict) -> str:
    return " ".join(str(clip.get(k) or "") for k in ("title", "caption", "description"))


def voice(cfg: dict, clip: dict) -> bool:
    """A voice-over or a dub: its text says so, or its creator makes little else (config: voice_creators)."""
    return _by(cfg, clip, "voice_creators") or bool(VOICE.search(_said(clip)))


def acted(cfg: dict, clip: dict) -> bool:
    """A voice-over that plays a scene, like those you publish yourself; not a joke with voices, there
    are many of them already (config: joke_creators). Hashtags don't count: everybody writes #40kmemes."""
    return voice(cfg, clip) and not _by(cfg, clip, "joke_creators") and not JOKE.search(re.sub(r"#\S+", " ", _said(clip)))


def longest(cfg: dict, clip: dict) -> int:
    """Seconds at most for a clip that the bot finds: a scene needs more time than an edit (config: voice_max_sec)."""
    return max(cfg["max_duration_sec"], (cfg.get("variety") or {}).get("voice_max_sec", 0) if acted(cfg, clip) else 0)


def good_voice(cfg: dict, clip: dict) -> bool:
    """An acted scene that the bot may choose by itself: seen enough at its creator's, long enough to be a
    scene, whole (no "part 2"), and that anybody can watch."""
    said, v = re.sub(r"#\S+", " ", _said(clip)), cfg.get("variety") or {}
    return (acted(cfg, clip) and (clip.get("views") or 0) >= v.get("voice_min_views", 0) and
            (clip.get("duration") or 0) >= v.get("voice_min_sec", 0) and not PART.search(said) and not RUDE.search(said))


def voice_rank(clip: dict) -> float:
    """The scenes to try first: much seen at their creator's, with characters that everybody knows
    ("Dante meets Guilliman"); the funny ones after them."""
    from . import captions
    title = str(clip.get("title") or "")
    known = min(len(captions.people(title)) + 2 * bool(re.search(r"\bprimarchs\b", title, re.I)), 2)
    return 15 * math.log10(max(clip.get("views") or 0, 1)) + 10 * known - 10 * bool(JOKE.search(_said(clip)))


def kind(cfg: dict, clip: dict) -> str:
    """The style that counts for the mix of the feed: a scene with voices is one, whatever it tells."""
    return "voice-over" if acted(cfg, clip) else style(f"{clip.get('title', '')} {clip.get('description', '')}")


def same_title(a: str, b: str) -> bool:
    """The same title, almost the same, or one of them with something added ("... part 2")."""
    short = min(a, b, key=len)
    return a == b or len(a) >= 15 and SequenceMatcher(None, a, b).ratio() >= 0.85 or len(short) >= 25 and short in a and short in b


def _close(post: dict, now: datetime, days: int) -> bool:
    """Less than that many days between them, before or after: some are queued for later."""
    try:
        when = datetime.fromisoformat(post["posted_at"])
    except Exception:
        return False
    return abs(now - (when if when.tzinfo else when.replace(tzinfo=timezone.utc))) <= timedelta(days=days)


def same_scene(cfg: dict, clip: dict, posts: list[dict], now: datetime) -> dict | None:
    """The video, close to that date, where the same two characters meet: the scenes of the novels are
    played by several voices."""
    from . import captions
    cast, days = captions.people(_said(clip)), (cfg.get("variety") or {}).get("scene_cooldown_days", 14)
    if not 2 <= len(cast) <= 3:                             # more names than that is a list, not a scene
        return None
    return next((p for p in posts if _close(p, now, days) and len(them := captions.people(_said(p))) <= 3 and len(cast & them) >= 2), None)


def check(cfg: dict, clip: dict, posted: list[dict], today_picks: list[dict], day: str | None = None,
          titles: bool = True) -> str | None:
    """Return why this clip would make the feed repetitive, or None if it's fine.
    day: the date it is chosen for (default: now). titles: a title already used is a repeat."""
    v = cfg.get("variety") or {}
    now = datetime.fromisoformat(f"{day}T12:00:00+00:00") if day else datetime.now(timezone.utc)
    recent = posted[-v.get("topic_window_posts", 10):]

    # 1. same (or almost same) title as something already posted = recycled content
    t = _norm(clip.get("description") or clip.get("title"))
    if titles and len(t) >= 10:
        for p in posted[-v.get("title_check_posts", 800):] + today_picks:
            if same_title(t, _norm(p.get("title"))):
                return f"same title as an earlier post ({p.get('key')})"

    # 2. same creator too recently
    c = creator(clip.get("uploader"))
    days = v.get("creator_cooldown_days", 7)
    if c:
        if any(creator(p.get("uploader")) == c for p in today_picks):
            return f"creator {clip.get('uploader')} already picked today"
        if any(creator(p.get("uploader")) == c and _close(p, now, days) for p in posted):
            return f"creator {clip.get('uploader')} posted less than {days} days ago"
    if same := same_scene(cfg, clip, posted, now):
        return f"same scene as another post of these days ({same.get('key')})"

    # 3. keep the mix of styles: never two of the same style on one day,
    #    and no style taking over the last few posts
    st = kind(cfg, clip)
    if st != "other":
        if any(kind(cfg, p) == st for p in today_picks):
            return f"style '{st}' already picked today"
        win = posted[-v.get("style_window_posts", 6):]
        used = sum(1 for p in win if kind(cfg, {k: p.get(k) for k in ("title", "uploader")}) == st)
        if used >= v.get("style_max_in_window", 3):
            return f"style '{st}' used {used} times in the last {len(win)} posts"

    # 4. same topic too often (e.g. 3 Angron edits in a row)
    tp = topic(cfg, f"{clip.get('title','')} {clip.get('description','')}")
    if tp:
        if any(topic(cfg, f"{p.get('title','')} {p.get('description','')}") == tp for p in today_picks):
            return f"topic '{tp}' already picked today"
        used = sum(1 for p in recent if topic(cfg, p.get("title", "")) == tp)
        if used >= v.get("topic_max_in_window", 2):
            return f"topic '{tp}' used {used} times in the last {len(recent)} posts"
    return None
