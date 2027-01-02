"""The clip reserve (data/pool.json): 100-200 candidate clips found by searching all the time.

Every clip has a status, and if it is not posted, the reason why:
    waiting   - can be posted (best score first)
    later     - fine, but not now (creator posted this week, style already used today...)
    wanted    - on YouTube: your computer has to give its file (bot/youtube.py)
    rejected  - never (already on your account, not English, too long...)
    posted    - done
Each refresh searches TikTok again (YouTube: once a day), adds the new clips and re-checks the old ones.
At posting time the bot takes the best clip of the reserve that fits the day.

    python -m bot.pool            # refresh now and write reports/pool.md
"""
import json
import os
from collections import Counter
from datetime import datetime, timedelta, timezone

from . import aside, language, sources, variety, youtube
from .state import ROOT, load_config, load_history, save_history, seen_keys

POOL = ROOT / "data" / "pool.json"
REPORT = ROOT / "reports" / "pool.md"
FILMED = 5          # clips of a creator refused for their pictures, none kept: enough to know
UNSEEN = 10         # clips of one creator that wait to be watched: many creators rather than one
KEEP_FIELDS = ("key", "platform", "url", "title", "uploader", "uploader_handle", "duration", "views",
               "timestamp", "source", "description")


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load() -> dict:
    if POOL.exists():
        return json.loads(POOL.read_text(encoding="utf-8"))
    return {"updated": None, "items": {}}


def save(p: dict) -> None:
    POOL.parent.mkdir(parents=True, exist_ok=True)
    POOL.write_text(json.dumps(p, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def age_hours(p: dict) -> float:
    """Hours since the last search ("updated" is also the date of a simple check of the clips)."""
    try:
        return (datetime.now(timezone.utc) - datetime.fromisoformat(p.get("searched") or p["updated"])).total_seconds() / 3600
    except Exception:
        return 1e9


def _slim(c: dict) -> dict:
    out = {k: c.get(k) for k in KEEP_FIELDS}
    out["description"] = (out.get("description") or "")[:300]
    return out


def evaluate(cfg, hist, item: dict, today_posts: list) -> tuple[str, str]:
    """(status, why) for one clip, from the cheap checks (no download)."""
    k = item["key"]
    if variety.official(cfg, item):
        return "rejected", "contenu officiel"
    if variety.off_topic(cfg, item):
        return "rejected", "hors Warhammer 40k"
    if variety.blocked(cfg, item):
        return "rejected", "créateur exclu (ta demande)"
    if variety.refused(cfg, item):
        return "rejected", "narration de mème ou de BD (ta demande)"
    if any(p.get("key") == k for p in hist["posted"]):
        return "posted", "posté"
    if k in hist["rejected"]:
        return "rejected", hist["rejected"][k]
    d = item.get("duration")
    if d and not (cfg["min_duration_sec"] <= d <= max(cfg["max_duration_sec"], 60 * 40)) or \
            youtube.is_one(item) and not (cfg["min_duration_sec"] <= (d or 0) <= variety.longest(cfg, item)):
        return "rejected", f"durée {d or 0:.0f}s"
    why = language.check(cfg, item)
    if why:
        return "rejected", f"pas en anglais : {why}"
    from .judge import judge_free
    v = judge_free(cfg, item)                      # Warhammer and your style, from title/hashtags
    if v["fit_score"] < cfg["style"]["min_fit_score"]:
        return "rejected", f"pas dans ton style / hors Warhammer ({v['reason']})"
    why = variety.check(cfg, item, hist["posted"], today_posts)
    if why:
        if why.startswith("same title"):
            return "rejected", f"déjà sur ton compte ({why})"
        return "later", why
    return "waiting", ""


def refresh(cfg=None, hist=None, search=True) -> dict:
    """Search all sources, add new clips, re-check every clip. Returns the pool."""
    from .main import preference_score
    import random
    hist = hist or load_history()
    cfg = variety.learned(cfg or load_config(), hist)
    p = load()
    items = p["items"]
    on_github = os.environ.get("GITHUB_ACTIONS") == "true"      # (YouTube can be searched from there, not downloaded)
    if search:
        tube = []
        if on_github and age_hours({"searched": p.get("youtube")}) >= youtube.settings(cfg)["search_hours"]:
            tube = (cfg["sources"].get("youtube") or []) + youtube.channels(items)
        cands = sources.list_candidates(cfg, tube)
        if tube and any(youtube.is_one(c) for c in cands):
            p["youtube"] = now_iso()
        try:
            sources.learn_creators(cfg, cands)
        except Exception as e:
            print(f"[pool] creator discovery skipped: {e}")
        seen = seen_keys(hist)
        new = 0
        for c in cands:
            if c["key"] not in items and c["key"] not in seen:
                items[c["key"]] = _slim(c) | {"found": now_iso()}
                new += 1
            elif c["key"] in items:                    # fresher view counts
                items[c["key"]]["views"] = c.get("views") or items[c["key"]].get("views")
                items[c["key"]]["duration"] = items[c["key"]].get("duration") or c.get("duration")
        print(f"[pool] {len(cands)} clips seen, {new} new in the reserve")
        p["searched"] = now_iso()
    for k in aside.keys():                              # your own list goes out by itself, before the reserve
        items.pop(k, None)
    kinds = p.setdefault("kinds", {})                   # watched once, known for good (also when it is found again)
    for k in kinds.keys() & items.keys():
        items[k]["kind"] = kinds[k]
    tz = cfg["timezone"]
    from zoneinfo import ZoneInfo
    today = datetime.now(ZoneInfo(tz)).date().isoformat()
    today_posts = [x for x in hist["posted"] if str(x.get("posted_at", ""))[:10] == today]
    rng = random.Random(datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    like = youtube.liked(aside.load()["clips"])
    for it in items.values():
        it["like"] = next((like[n] for n in (variety.creator(it.get("uploader")), variety.creator(it.get("uploader_handle"))) if n in like), None)
        if not it["like"] or it["like"] == "voice-over" and not variety.of_the_novels(it):      # (they may play video games too)
            del it["like"]
        it["status"], it["why"] = evaluate(cfg, hist, it, today_posts)
        it["checked"] = now_iso()
        if on_github and youtube.is_one(it) and it["key"] not in youtube.FILES and it["status"] in ("waiting", "later"):
            it["status"], it["why"] = "wanted", "YouTube : à télécharger par ton ordinateur"
        it["score"] = round(preference_score(cfg, it, rng), 3) if it["status"] in ("waiting", "later", "wanted") else None
    # creators whose videos are all made of official pictures: the others are not worth a download
    who = lambda i: variety.creator(i.get("uploader") or i.get("uploader_handle"))
    filmed = Counter(who(i) for i in items.values() if "footage" in (i["why"] or ""))
    fine = {who(i) for i in items.values() if i.get("kind") or i["status"] == "posted"}      # (kind: watched, and kept)
    for it in items.values():
        if it["status"] in ("waiting", "later") and filmed[who(it)] >= FILMED and who(it) not in fine:
            it["status"], it["why"] = "rejected", "toutes ses vidéos regardées ont des images officielles"
    # diversity: at most N ready clips per creator, the rest waits ("later")
    cap = (cfg.get("pool") or {}).get("per_creator", 4)
    per = {}
    for it in sorted((i for i in items.values() if i["status"] == "waiting"), key=lambda i: -(i["score"] or 0)):
        c = who(it)
        per[c] = per.get(c, 0) + 1
        if c and per[c] > cap:
            it["status"], it["why"] = "later", f"réserve : déjà {cap} clips de ce créateur (diversité)"
    # keep the reserve to size: the best of those already watched, then of the others (of each style, of many
    # creators) + the history of decisions: first what was refused after a look at the clip
    size, n, more = (cfg.get("pool") or {}).get("size", 200), Counter(), []
    open_ = sorted((i for i in items.values() if i["status"] in ("waiting", "later")), key=lambda i: -(i["score"] or 0))
    watched = [i for i in open_ if i.get("kind")][:size]
    for i in (i for i in open_ if not i.get("kind")):
        of = ("creator", who(i)), ("style", variety.kind(cfg, i))
        if n[of[0]] < UNSEEN and n[of[1]] < size // 3:
            more.append(i)
            n.update(of)
    voices = [i for i in open_ if variety.good_voice(cfg, i)][:100]                         # (they have times of their own)
    tube = [i for i in open_ if i["key"] in youtube.FILES] + sorted((i for i in items.values() if i["status"] == "wanted"), key=lambda i: -(i["score"] or 0))[:150]
    cutoff = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    closed = [i for i in items.values() if i["status"] in ("posted", "rejected") and i.get("checked", "") >= cutoff]
    looked = [i for i in closed if i["key"] in hist["rejected"]]
    p["items"] = {i["key"]: i for i in watched + more + voices + tube + looked + [i for i in closed if i["key"] not in hist["rejected"]][-1000:]}
    p["kinds"] = dict(list(kinds.items())[-5000:])
    p["updated"] = now_iso()
    save(p)
    save_history(hist)
    write_report(p)
    return p


def candidates(cfg, hist) -> list[dict]:
    """Clips to try at posting time: the reserve (refreshed when too old), best first. Those that do not fit
    today are there too: the times to fill are days ahead (pick_clips looks at the day)."""
    pc = cfg.get("pool") or {}
    p = load()
    if age_hours(p) > pc.get("refresh_hours", 3) or sum(
            1 for i in p["items"].values() if i.get("status") == "waiting") < pc.get("min_waiting", 20):
        p = refresh(cfg, hist)
    else:
        p = refresh(cfg, hist, search=False)          # re-check statuses only (fast)
    out = [dict(i) for i in p["items"].values() if i.get("status") in ("waiting", "later")]
    out.sort(key=lambda i: -(i.get("score") or 0))
    return out


def learn(key: str, kind: str, joke: float = 0) -> None:
    """Remember what a clip is, now that it has been watched (variety.watched), and how much its pictures
    look like a meme: it waits for the right day."""
    p = load()
    if p.setdefault("kinds", {}).get(key) != kind:
        p["kinds"][key] = kind
        if key in p["items"]:
            p["items"][key].update(kind=kind, joke=joke)
        save(p)


def note(key: str, status: str, why: str) -> None:
    """Record what happened to a clip at posting time (posted / why not)."""
    p = load()
    if key in p["items"]:
        p["items"][key].update(status=status, why=why, checked=now_iso())
        save(p)


def write_report(p: dict) -> None:
    items = list(p["items"].values())
    by = Counter(i["status"] for i in items)
    lines = [f"# Réserve de clips ({datetime.now(timezone.utc):%d/%m %H:%M} UTC)", "",
             f"- **{by['waiting']} prêts** à poster, {by['later']} pour plus tard, "
             f"{by['rejected']} écartés, {by['posted']} postés",
             f"- {by['wanted']} choisis sur YouTube, à télécharger par ton ordinateur", ""]
    lines += ["## Les 20 prochains (meilleur score d'abord)", ""]
    for i in sorted((i for i in items if i["status"] == "waiting"), key=lambda i: -(i["score"] or 0))[:20]:
        lines.append(f"- {i['title'][:70]} — {i.get('uploader') or '?'} ({i['platform']}, {i.get('views') or '?'} vues)")
    lines += ["", "## Pourquoi pas encore postés", ""]
    reasons = Counter(_reason_group(i["why"]) for i in items if i["status"] in ("later", "rejected"))
    for r, n in reasons.most_common(15):
        lines.append(f"- {n} × {r}")
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _reason_group(why: str) -> str:
    w = why or ""
    for pat, label in (("narration de mème", "narrations de mèmes et de BD (genre LichkeanVO)"), ("créateur exclu", "créateur exclu (LichkeanVO...)"), ("left out", "créateur exclu (LichkeanVO...)"), ("diversité", "trop de clips du même créateur (diversité)"),
                       ("hors Warhammer", "hors Warhammer / pas dans ton style"), ("creator", "créateur déjà posté récemment"),
                       ("style '", "style déjà pris aujourd'hui / trop souvent"),
                       ("topic", "sujet déjà traité récemment"), ("anglais", "pas en anglais"),
                       ("déjà sur ton compte", "déjà sur ton compte"), ("duplicate", "déjà sur ton compte (même image)"),
                       ("durée", "durée hors limites"), ("duration", "durée hors limites"), ("fit", "pas assez dans ton style")):
        if pat in w:
            return label
    return w[:60] or "autre"


if __name__ == "__main__":
    refresh()
    print(REPORT.read_text(encoding="utf-8"))
