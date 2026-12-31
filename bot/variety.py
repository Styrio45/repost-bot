"""Keep the feed varied: stories and films first, a joke from time to time, no recycled titles, no
creator or topic over-used."""
import hashlib
import math
import re
from datetime import date, datetime, timedelta, timezone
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


def subject(cfg: dict, clip: dict) -> str | None:
    """The topic of a clip: in its words, else in its hashtags (narrators put the same ones everywhere)."""
    said = f"{clip.get('title', '')} {clip.get('description', '')}"
    return topic(cfg, re.sub(r"[#@]\S+", " ", said)) or topic(cfg, said)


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
    patterns = list(ot.get("patterns") or [])
    if maker(cfg, clip) not in ("lore", "animation"):       # these put the names of the games under every video
        patterns += ot.get("game_patterns") or []
    return bool(bad & who) or any(re.search(p, text, re.I) for p in patterns)


def blocked(cfg: dict, clip: dict) -> bool:
    """Creators you never want reposted, official content (official_block) and off-topic clips
    (off_topic)."""
    return official(cfg, clip) or off_topic(cfg, clip) or unwanted(cfg, clip)


def hidden(name: str) -> str:
    """The print of a name: enough to recognise it, not to read it."""
    return hashlib.sha256(creator(name).encode()).hexdigest()[:16]


# somebody who gets the credit without an @: "edit by some.maker", "credits: some.maker"
CREDITED = re.compile(r"\b(?:by|via|credits?|cr|creator|owner|source|original)\b(?:\s+(?:goes\s+)?to\b)?\s*[:=>-]?\s*([\w.]{3,})", re.I)


def left_out(cfg: dict, name: str) -> bool:
    """This name, or number, is on the blacklist (bot/leftout.py; config: blocked_creators)."""
    who = creator(name)
    return bool(who) and (who in {creator(b) for b in cfg.get("blocked_creators") or []} or hidden(who) in cfg.get("left_out", ()))


def unwanted(cfg: dict, clip: dict) -> bool:
    """A creator who is left out: neither their videos nor, as far as the text says it, somebody else's
    video with their voice or their work in it ("names": those of the whole text, sources.download)."""
    said = _said(clip)
    names = {clip.get("uploader"), clip.get("uploader_handle"), clip.get("credit"), *(clip.get("names") or ()),
             *re.findall(r"@([\w.]+)", f"{clip.get('url') or ''} {said}"), *CREDITED.findall(said)}
    bad = {creator(b) for b in cfg.get("blocked_creators") or []}
    return any(left_out(cfg, n) for n in names) or any(len(b) >= 6 and b in creator(said) for b in bad)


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
    """A voice-over that plays a scene, like those you publish yourself; not a joke with voices (config:
    makers, meme). Hashtags don't count: everybody writes #40kmemes."""
    if clip.get("kind"):                                    # somebody, or the bot, has watched it
        return clip["kind"] == "voice-over"
    return voice(cfg, clip) and maker(cfg, clip) != "meme" and not JOKE.search(re.sub(r"#\S+", " ", _said(clip)))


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


def maker(cfg: dict, clip: dict) -> str:
    """What this creator always makes: lore, animation, meme (config: variety.makers), or ""."""
    who = {creator(clip.get(k)) for k in ("uploader", "uploader_handle", "credit")} - {""}
    makers = (cfg.get("variety") or {}).get("makers") or {}
    return next((name for name, names in makers.items() if who & {creator(n) for n in names or []}), "")


KIND_TAG = {"meme": r"#\w*(memes?|humou?r|funny|parody)\b", "animation": r"#\w*(animat\w*|blender\w*)\b", "edit": r"#\w*edits?\b"}


def kind(cfg: dict, clip: dict) -> str:
    """What a clip is, for the mix of the feed: lore (a voice tells a story), voice-over (voices play a
    scene), animation, edit, game (a moment of a game), meme, or other when nothing says it.
    What was seen in the clip itself counts first ("kind": your list was sorted by eye, the bot watches and
    listens to what it finds), then its creator, then its words. Hashtags come last: narrators write
    #40kmemes too."""
    known = clip.get("kind") or ("voice-over" if acted(cfg, clip) else maker(cfg, clip))
    if known:
        return known
    said = " ".join(str(clip.get(k) or "") for k in ("title", "description"))
    words = re.sub(r"[#@]\S+", " ", said)
    if JOKE.search(words):
        return "meme"
    for name in ("animation", "lore", "edit"):
        if re.search(STYLE_RX[name], words, re.I):
            return name
    return next((name for name, rx in KIND_TAG.items() if re.search(rx, said, re.I)), "other")


def watched(cfg: dict, clip: dict, seconds: float) -> str:
    """What a clip is, once the bot has looked at its pictures (joke: 0 to 1, footage.rate) and listened to
    its first minute (speech: seconds of voice, language.check). Its creator still counts first, but a funny
    animation counts as a meme."""
    v, words = cfg.get("variety") or {}, re.sub(r"[#@]\S+", " ", _said(clip))
    known, told, funny = maker(cfg, clip), kind(cfg, clip), clip.get("joke", 0) >= v.get("joke_limit", 1)
    if known and not (known == "animation" and funny):
        return known
    if funny or told != "voice-over" and JOKE.search(words):
        return "meme"
    if told not in ("voice-over", "animation") and not re.search(STYLE_RX["edit"], words, re.I) \
            and clip.get("speech", 0) >= 0.9 * max(min(seconds, 60), 1):
        return "lore"                                       # somebody talks from the beginning to the end
    if told == "meme":                                      # only a hashtag said it, the pictures do not
        return next((st for st in ("animation", "edit") if re.search(KIND_TAG[st], _said(clip), re.I)), "other")
    return told


def same_title(a: str, b: str) -> bool:
    """The same title, almost the same, or one of them with something added ("... part 2")."""
    short = min(a, b, key=len)
    return a == b or len(a) >= 15 and SequenceMatcher(None, a, b).ratio() >= 0.85 or len(short) >= 25 and short in a and short in b


def _apart(post: dict, now: datetime) -> timedelta:
    """The time between them, before or after: some are queued for later."""
    try:
        when = datetime.fromisoformat(post["posted_at"])
    except Exception:
        return timedelta.max
    return abs(now - (when if when.tzinfo else when.replace(tzinfo=timezone.utc)))


def _close(post: dict, now: datetime, days: int) -> bool:
    return _apart(post, now) <= timedelta(days=days)


def nearest_last(posts: list[dict], day: str) -> list[dict]:
    """The posts, those around that day at the end: check() looks at the last ones for the topics."""
    noon = datetime.fromisoformat(f"{day}T12:00:00+00:00")
    return sorted(posts, key=lambda p: _apart(p, noon), reverse=True)


def days_between(a: str, b: str) -> int:
    """Full days between two dates (or times) written year-month-day."""
    return abs((date.fromisoformat(a[:10]) - date.fromisoformat(b[:10])).days)


def another_meme(cfg: dict, day: str, posts: list[dict]) -> dict | None:
    """The meme that goes out too close to that day, before or after it (config: variety.meme_every_days)."""
    every = (cfg.get("variety") or {}).get("meme_every_days", 0)
    return next((p for p in posts if p.get("posted_at") and days_between(str(p["posted_at"]), day) < every and kind(cfg, p) == "meme"), None)


def loose(cfg: dict) -> dict:
    """The rules for a day that nothing fits: the same creator sooner, one more of a style or a topic.
    Never one more meme."""
    v = cfg.get("variety") or {}
    return cfg | {"variety": v | {"loose": True, "creator_cooldown_days": min(v.get("creator_cooldown_days", 7), 3)}}


def missing(cfg: dict, day: str, posts: list[dict]) -> list[str]:
    """The styles that should go out that day: none of them for so many days, before or after (config:
    variety.style_every_days)."""
    return [st for st, every in ((cfg.get("variety") or {}).get("style_every_days") or {}).items()
            if not any(p.get("posted_at") and days_between(str(p["posted_at"]), day) < every and kind(cfg, p) == st for p in posts)]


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
    day: the date it is chosen for (default: now). titles: a title already used is a repeat.
    posted: the nearest to that day last (nearest_last)."""
    v = cfg.get("variety") or {}
    now = datetime.fromisoformat(f"{day}T12:00:00+00:00") if day else datetime.now(timezone.utc)
    recent = posted[-v.get("topic_window_posts", 10):]

    # 1. same (or almost same) title as something already posted = recycled content
    t = _norm(clip.get("description") or clip.get("title"))
    if titles and len(t) >= 10:
        for p in posted[-v.get("title_check_posts", 800):] + today_picks:
            if same_title(t, _norm(p.get("title"))):
                return f"same title as an earlier post ({p.get('key')})"

    # 2. same creator too recently (a voice that tells stories, or an animator, may come back sooner)
    c, st = creator(clip.get("uploader")), kind(cfg, clip)
    days = min(v.get("creator_cooldown_days", 7), (v.get("style_cooldown_days") or {}).get(st, 99))
    if c:
        if any(creator(p.get("uploader")) == c for p in today_picks):
            return f"creator {clip.get('uploader')} already picked today"
        if any(creator(p.get("uploader")) == c and _close(p, now, days) for p in posted):
            return f"creator {clip.get('uploader')} posted less than {days} days ago"
    if same := same_scene(cfg, clip, posted, now):
        return f"same scene as another post of these days ({same.get('key')})"

    # 3. the mix: a meme from time to time, and a day never made of one style
    if st == "meme" and (near := another_meme(cfg, now.date().isoformat(), posted)):
        return f"style 'meme': one goes out on {str(near['posted_at'])[:10]}"
    if st == "meme" or st != "other" and not v.get("loose"):
        if sum(kind(cfg, p) == st for p in today_picks) >= (v.get("style_per_day") or {}).get(st, 1):
            return f"style '{st}' already picked today"

    # 4. same topic too often (e.g. 3 Angron edits in a row)
    tp = subject(cfg, clip)
    if tp and not v.get("loose"):
        if any(subject(cfg, p) == tp for p in today_picks):
            return f"topic '{tp}' already picked today"
        used = sum(1 for p in recent if topic(cfg, p.get("title", "")) == tp)
        if used >= v.get("topic_max_in_window", 2):
            return f"topic '{tp}' used {used} times in the last {len(recent)} posts"
    return None
