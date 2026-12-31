"""Daily run: find 2 new on-style clips, post them at 12:00 and 12:01 Paris time.

    python -m bot.main            # scheduled mode (used by GitHub Actions)
    python -m bot.main --now      # ignore the clock, post right away (testing)
    python -m bot.main --dry-run  # pick clips and show decisions, post nothing
"""
import argparse
import json
import math
import os
import re
import shutil
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import campaign, dedupe, footage, incidents, language, leftout, manual, media, planned, sources, status, variety
from . import youtube as tube
from .state import ROOT, load_config, load_history, save_history, seen_keys

WORK = ROOT / "work"


def log(msg: str) -> None:
    print(f"{datetime.now(timezone.utc):%H:%M:%S}Z {msg}", flush=True)


def checkpoint_gate(cfg, hist, today) -> bool:
    """Write checkpoint reports; return False if the bot should pause."""
    start = datetime.fromisoformat(hist["campaign_start"]).date()
    for name, when in campaign.checkpoint_dates(start, cfg, today):
        if when <= today and name not in hist["checkpoints_done"]:
            write_report(hist, name, start, when)
            hist["checkpoints_done"].append(name)
            log(f"checkpoint {name} reached -> reports/checkpoint-{name}.md")
    c = cfg["campaign"]
    test_end = campaign.checkpoint_dates(start, cfg, today)[0][1]
    if c.get("pause_after_test") and not c.get("test_approved") and today >= test_end:
        log("2-week test finished. Paused: set campaign.test_approved: true in config.yaml to continue.")
        return False
    return True


def write_report(hist, name, start, when):
    posts = [p for p in hist["posted"] if p["posted_at"][:10] <= when.isoformat()]
    labels = {}
    for p in posts:
        labels[p.get("label", "?")] = labels.get(p.get("label", "?"), 0) + 1
    lines = [f"# Checkpoint {name}", "", f"Campaign start: {start}  ·  checkpoint date: {when}", "",
             f"- Clips posted: {len(posts)}",
             f"- Days with posts: {len({p['posted_at'][:10] for p in posts})}",
             f"- Clips rejected (duplicate / off-style / failed): {len(hist['rejected'])}",
             f"- Posting errors: {sum(1 for p in posts if p.get('errors'))}", "",
             "## Content mix", ""] + [f"- {k}: {v}" for k, v in sorted(labels.items(), key=lambda x: -x[1])]
    lines += ["", "## Posts", "", "| date | label | fit | title | Instagram | TikTok |", "|---|---|---|---|---|---|"]
    for p in posts:
        r = p.get("results", {})
        yt = r.get("instagram", "-")
        lines.append(f"| {p['posted_at'][:16]} | {p.get('label','')} | {p.get('fit_score','')} | "
                     f"{p.get('title','')[:60].replace('|','/')} | {yt} | {r.get('tiktok','-')} |")
    out = ROOT / "reports" / f"checkpoint-{name}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines) + "\n")


def learn_from_instagram(cfg) -> None:
    """Use your real Instagram captions as style examples, and your usual hashtags."""
    import re
    from collections import Counter
    from .posters import instagram
    cap_cfg = cfg["caption"]
    if not cap_cfg.get("learn_from_instagram", True):
        return
    caps = instagram.recent_captions(20, cfg["targets"].get("instagram", {}).get("api_version", "v23.0"))
    if not caps:
        return
    if not cap_cfg.get("examples"):
        # caption text without the hashtags / credit lines
        cleaned = []
        for c in caps:
            text = re.sub(r"#\w+", "", c)
            text = "\n".join(l for l in text.splitlines() if l.strip() and "credit" not in l.lower()).strip()
            if text:
                cleaned.append(text[:200])
        cap_cfg["examples"] = cleaned[:10]
    if cap_cfg.get("hashtags") == "auto":
        counts = Counter(t.lower() for c in caps for t in re.findall(r"#\w+", c))
        cap_cfg["hashtags"] = [t for t, _ in counts.most_common(cap_cfg.get("max_hashtags", 10))]
    log(f"learned from {len(caps)} Instagram posts; hashtags: {' '.join(cap_cfg['hashtags'])}")


from .variety import STYLE_RX  # noqa: E402  (same style definitions as the variety rules)


_PROFILE = None


def account_profile() -> dict:
    """Learned from your whole account (data/account_profile.json, refreshed every day)."""
    global _PROFILE
    if _PROFILE is None:
        import json
        p = ROOT / "data" / "account_profile.json"
        _PROFILE = json.loads(p.read_text()) if p.exists() else {}
    return _PROFILE


def preference_score(cfg, c, rng) -> float:
    """Higher = tried first: the styles you want most (config: style.prefer.styles; the others as learned
    from your own account), then the topics and creators that did best on it, the clip's own views, and
    some randomness."""
    import re
    from . import comments, variety as _v
    pref = cfg["style"].get("prefer") or {}
    prof = account_profile()
    text = f"{c.get('title', '')} {c.get('description', '')}".lower()
    score = 0.0
    st, wanted = _v.kind(cfg, c), pref.get("styles") or {}
    score += wanted[st] if st in wanted else (prof.get("styles", {}).get(st) or {}).get("score", 0)
    tp = _v.topic(cfg, text)
    if tp:
        score += (prof.get("topics", {}).get(tp) or {}).get("score", 0)
    for topic, pts in (pref.get("topics") or {}).items():
        if re.search(rf"\b{re.escape(topic)}", text):
            score += pts
    who = _v.creator(c.get("uploader") or "")
    for name, row in (prof.get("creators") or {}).items():
        if who and _v.creator(name) == who:
            score += row.get("score", 0)
            break
    views = int(c.get("views") or 0)
    if views:          # a clip that already worked for its creator has better chances on your account
        score += max(-30, min(30, pref.get("views", 15) * math.log10(max(views, 100) / 10_000)))
    score += comments.points(c)     # what people say and ask for under your videos
    score += 30 * bool(c.get("like"))                       # by the creator of a video that you gave as an example
    if c.get("kind"):  # already watched: it will do. The more it looks like a joke, the later it goes
        score += 20 - 80 * (c.get("joke") or 0)
    return score + rng.uniform(0, pref.get("randomness", 35))


def pick_clips(cfg, hist, n: int, extra: list | None = None, exclude: set | None = None,
               day: str | None = None, cands: list | None = None, in_order: bool = False, only=None) -> list[dict]:
    """The best clips for that day, downloaded and checked. only: what they must be, also once they have
    been watched (for example a narration)."""
    if n <= 0:
        return []
    today_s = day or datetime.now(ZoneInfo(cfg["timezone"])).date().isoformat()
    previous = variety.nearest_last(hist["posted"] + (extra or []), today_s)
    posted_today = [p for p in previous if str(p.get("posted_at", ""))[:10] == today_s]   # incl. planned/PC clips of today
    footage.ready()         # fails when the pictures cannot be checked: nothing is queued unseen
    from .judge import is_trusted, judge, judge_free, judge_trusted
    use_ai = cfg["claude"].get("enabled", True)
    if use_ai:
        import anthropic
        client = anthropic.Anthropic()
    seen = seen_keys(hist) | (exclude or set())
    from . import pool
    # the reserve (100-200 clips), refreshed every few hours
    all_cands = pool.candidates(cfg, hist) if cands is None else cands
    cands = [c for c in all_cands if c["key"] not in seen and not variety.blocked(cfg, c) and (not only or only(c))]
    # de-duplicate keys across sources, keep order (newest first per source)
    uniq, keys = [], set()
    for c in cands:
        if c["key"] not in keys:
            keys.add(c["key"]); uniq.append(c)
    # Mix sources so every search gets a chance, and favour clips with more views.
    import random
    rng = random.Random(datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    if not in_order:                                        # (the best ones are already first)
        rng.shuffle(uniq)
        uniq.sort(key=lambda c: -preference_score(cfg, c, rng))
    log(f"reserve: {len(all_cands)} clips, {len(uniq)} candidates for {today_s}")

    picked, judged, yt_blocked, filmed, later = [], 0, 0, [], Counter()
    d = cfg["dedupe"]
    for c in uniq:
        if len(picked) >= n or judged >= cfg["style"]["max_clips_judged_per_day"]:
            break
        why = variety.check(cfg, c, previous, picked + posted_today, day=day)
        if why:            # not rejected forever: the same clip may fit another day
            later[re.sub(r"'(.*?)'.*", r"\1", why)] += 1
            continue
        trusted = is_trusted(cfg, c)
        lv = cfg.get("long_videos") or {}
        can_cut = trusted and lv.get("cut_trusted")
        max_src = lv.get("max_source_minutes", 40) * 60 if can_cut else variety.longest(cfg, c)
        dur = c.get("duration")
        if dur and not (cfg["min_duration_sec"] <= dur <= max_src):
            hist["rejected"][c["key"]] = f"duration {dur}s"
            continue
        if trusted and judge_trusted(cfg, c)["fit_score"] == 0:   # check the title before downloading
            hist["rejected"][c["key"]] = judge_trusted(cfg, c)["reason"]
            continue
        why = language.check(cfg, c)           # text only, before downloading
        if why:
            hist["rejected"][c["key"]] = f"not English: {why}"
            continue
        if c["platform"] == "youtube" and c["key"] not in tube.FILES and (yt_blocked >= 3 or os.environ.get("GITHUB_ACTIONS") == "true"):
            continue                            # YouTube refuses GitHub's servers: your computer gives those
        clip = sources.download(c, WORK)
        if not clip:
            if c["platform"] == "youtube" and "not a bot" in (sources.LAST_ERROR or ""):
                yt_blocked += 1
                if yt_blocked == 3:
                    log("YouTube is blocking downloads from this server (bot check): skipping YouTube today")
            incidents.record("download", sources.LAST_ERROR or "download failed", "handled")
            continue  # maybe temporary; try again another day
        if variety.official(cfg, clip):     # the full description can reveal official footage
            hist["rejected"][c["key"]] = "official content"
            log(f"skipped {c['key']}: official Warhammer / publisher content")
            continue
        if variety.off_topic(cfg, clip):
            hist["rejected"][c["key"]] = "off topic (not Warhammer 40k)"
            log(f"skipped {c['key']}: not Warhammer 40k")
            continue
        try:
            info = media.probe(clip["path"])
            if can_cut and info["duration"] > cfg["max_duration_sec"]:
                clip["path"] = media.best_segment(clip["path"], lv.get("clip_length_sec", 60))
                log(f"cut {c['key']} ({info['duration']:.0f}s) to its most action-packed {lv.get('clip_length_sec', 60)}s")
                info = media.probe(clip["path"])
            if not (cfg["min_duration_sec"] <= info["duration"] <= variety.longest(cfg, clip) + 1):
                hist["rejected"][c["key"]] = f"duration {info['duration']:.0f}s"
                continue
            frames = media.frames(clip["path"], WORK / "frames")
            clip["hashes"], mirrored = dedupe.frame_hashes(frames), dedupe.frame_hashes(frames, mirrored=True)
        except media.NoVideo as e:
            log(f"skipped {c['key']}: {e}")
            hist["rejected"][c["key"]] = str(e)
            continue
        except Exception as e:              # a damaged file must not stop the others; tried again another day
            log(f"skipped {c['key']}: unreadable file ({str(e)[:150]})")
            incidents.record("video", str(e)[:200], "handled")
            continue
        if variety.unwanted(cfg, clip) or leftout.same(cfg, clip["hashes"], info["duration"]):      # somebody else's copy
            log(f"SKIP {c['key']}: its creator is left out")
            hist["rejected"][c["key"]] = "creator left out"
            continue
        dup = dedupe.is_duplicate(clip["hashes"], previous + picked,
                                  d["frame_distance"], d["matching_frames"], mirror_hashes=mirrored)
        if dup:
            log(f"SKIP duplicate {c['key']} == already posted {dup['key']} ({dup['posted_at'][:10] if 'posted_at' in dup else 'today'})")
            hist["rejected"][c["key"]] = f"duplicate of {dup['key']}"
            continue
        why = variety.check(cfg, clip, previous, picked + posted_today, day=day)
        if why:
            log(f"later {c['key']}: {why}")
            continue
        why = footage.check(cfg, clip["path"], clip)    # the pictures: never an official video
        filmed = filmed + [c["key"]] if why else []
        if len(filmed) >= 30:                           # not believable: these clips stay in the reserve
            for k in filmed:
                hist["rejected"].pop(k, None)
            raise footage.Unavailable("30 clips refused in a row: the image check is broken")
        if why:
            log(f"SKIP {c['key']}: {why}")
            hist["rejected"][c["key"]] = why
            continue
        why = language.check(cfg, clip, clip["path"])   # text + spoken language
        if why:
            log(f"SKIP {c['key']}: not English ({why})")
            hist["rejected"][c["key"]] = f"not English: {why}"
            continue
        c["kind"] = clip["kind"] = c.get("kind") or variety.watched(cfg, clip, info["duration"])
        pool.learn(c["key"], clip["kind"], clip.get("joke", 0))     # (known without a download the next time)
        if tube.is_one(c) and clip["kind"] == "voice-over" and not variety.voice(cfg, clip):
            log(f"SKIP {c['key']}: a novel read aloud, and nothing says by whom")
            hist["rejected"][c["key"]] = "a novel read aloud, and nothing says by whom (the official audiobook?)"
            continue
        why = variety.check(cfg, clip, previous, picked + posted_today, day=day)
        if why or only and not only(clip):
            log(f"later {c['key']}: {why or 'another style: ' + clip['kind']}")
            continue
        judged += 1
        if use_ai:
            verdict = judge(client, cfg, hist, clip, frames)
        elif trusted:
            verdict = judge_trusted(cfg, clip)
        else:
            verdict = judge_free(cfg, clip)
        if not verdict:
            hist["rejected"][c["key"]] = "not judged (refusal/empty)"
            continue
        log(f"{c['key']} fit={verdict['fit_score']} [{verdict['label']}] {verdict['reason']}")
        if verdict["fit_score"] < cfg["style"]["min_fit_score"]:
            hist["rejected"][c["key"]] = f"fit {verdict['fit_score']}: {verdict['reason']}"
            continue
        clip.update(verdict)
        picked.append(clip)
    if later and not picked:
        log("fit another day: " + ", ".join(f"{n} {why}" for why, n in later.most_common(6)))
    return picked


# publish errors caused by the video itself; anything else (login, limit, network, server)
# would hit the next clip too
# hashtags that say nothing: they don't take one of the 5 places
GENERIC_TAG = re.compile(r"#(fyp\w*|fy|foryou\w*|viral\w*|xyzbca|trend\w*|tiktok\w*|capcut\w*|edit|edits|video|meme|memes)", re.I)
CLIP_FAULT = re.compile(r"format_check|rate_check|duration_check|picture_size|file_format|2207026|2207052|2207003", re.I)


def build_caption(cfg, clip, platform: str = "") -> tuple[str, str]:
    """title / credit / hashtags. On TikTok the credit is an @mention of the creator's TikTok
    account (clickable, they get notified) when the clip comes from TikTok."""
    from . import captions
    cap = clip.get("caption") or captions.clean(clip) or captions.fallback(clip)
    credit = ""
    if cfg["caption"].get("credit"):
        h = clip.get("uploader_handle") or ""
        handle = h if h.startswith("@") else clip.get("uploader") or h
        if handle:
            username = handle.lstrip("@").replace(" ", "")
            if username.isdigit():                        # a numeric account id is not a credit
                username = planned.credit_name(clip, clip.get("url", "")).replace(" ", "")
            fmt = cfg["caption"].get("credit_format", "🎥 @{username}")
            if platform == "tiktok" and "tiktok.com" in (clip.get("url") or "") and username:
                fmt = cfg["targets"].get("tiktok", {}).get("credit_format", "All credits to @{username}")
            credit = fmt.format(username=username)
    # the creator's hashtags first, then yours, each once
    own = list(cfg["caption"].get("hashtags", []))
    if variety.kind(cfg, dict(clip, caption=cap)) == "meme":
        own += cfg["caption"].get("meme_hashtags", [])
    creator = clip.get("creator_tags") or sources.creator_tags(clip.get("title", ""), clip.get("description", ""))
    have = {t.lower() for t in sources.hashtags(cap)}
    tags = [t for t in sources.hashtags(" ".join(creator + own)) if t.lower() not in have]
    ttk = cfg["targets"].get("tiktok", {})
    limit = ttk.get("max_hashtags") if platform == "tiktok" else None
    if limit and len(tags) + len(have) > limit:
        # TikTok only makes 5 clickable: your two main ones, then the creator's, then your others
        keep = [t for t in ttk.get("keep_hashtags", []) if t.lower() not in have]
        kept = {t.lower() for t in keep} | have
        theirs = [t for t in creator if t.lower() not in kept and not GENERIC_TAG.fullmatch(t)]
        room = max(limit - len(have) - len(keep), 0)
        chosen = sources.hashtags(" ".join(theirs[:room] + keep + own))
        tags = [t for t in chosen if t.lower() not in have][: max(limit - len(have), 0)]
    while True:                               # TikTok captions: 2200 characters at most
        full = "\n".join(x for x in [cap, credit, " ".join(tags)] if x)
        if not tags or len(full.encode("utf-16-le")) // 2 <= 2200:
            return cap, full
        tags.pop(-len(own) - 1 if len(tags) > len(own) else -1)   # drop creator tags before yours



def post_reel(src, path, caption, tcfg, publish=True):
    """Instagram Reel, same upload as the version that worked on 12 Dec.
    Returns (media id, file posted)."""
    from .posters import instagram
    return instagram.post(path, caption, tcfg, publish=publish), path


def publish(cfg, clip) -> dict:
    from .posters import instagram, tiktok, youtube
    ig_cfg = cfg["targets"].get("instagram", {})
    if clip.get("container_id"):          # sent from your PC, already uploaded
        try:
            mid = instagram.publish_container(clip["container_id"], ig_cfg)
            log(f"Instagram Reel posted (from your PC queue): media id {mid}")
            out = {"results": {"instagram": mid}, "errors": {}}
        except Exception as e:
            log(f"Instagram FAILED (queued item): {e}")
            return {"results": {}, "errors": {"instagram": str(e)[:500]}}
        if ig_cfg.get("also_story") and clip.get("story_container_id"):
            try:
                out["results"]["instagram_story"] = instagram.publish_container(clip["story_container_id"], ig_cfg)
                log("Instagram Story posted (from your PC queue)")
            except Exception as e:
                out["errors"]["instagram_story"] = str(e)[:300]; log(f"Instagram Story FAILED: {e}")
        return out
    path = media.make_vertical(clip["path"])
    short_cap, full_cap = build_caption(cfg, clip)
    results, errors = {}, {}
    t = cfg["targets"]
    if t.get("instagram", {}).get("enabled"):
        try:
            results["instagram"], path = post_reel(clip["path"], path, full_cap, t["instagram"])
            log(f"Instagram Reel posted: media id {results['instagram']}")
        except Exception as e:
            errors["instagram"] = str(e)[:500]; log(f"Instagram FAILED: {e}")
        if results.get("instagram") and t["instagram"].get("also_story"):
            try:   # a failed story never blocks the Reel
                results["instagram_story"] = instagram.post_story(path, t["instagram"])
                log(f"Instagram Story posted: media id {results['instagram_story']}")
            except Exception as e:
                errors["instagram_story"] = str(e)[:300]; log(f"Instagram Story FAILED: {e}")
    if t.get("youtube_shorts", {}).get("enabled"):
        try:
            desc = full_cap + f"\n\nOriginal: {clip['url']}"
            results["youtube_shorts"] = youtube.post(path, short_cap, desc,
                                                     cfg["caption"].get("hashtags", []), t["youtube_shorts"])
            log(f"YouTube Short posted: https://youtu.be/{results['youtube_shorts']}")
        except Exception as e:
            errors["youtube_shorts"] = str(e)[:500]; log(f"YouTube FAILED: {e}")
    ig_on = t.get("instagram", {}).get("enabled")
    if t["tiktok"]["enabled"] and not clip.get("skip_tiktok") and (results.get("instagram") or not ig_on):   # same clip as Instagram, never a refused one
        try:
            results["tiktok"] = tiktok.post(path, build_caption(cfg, clip, "tiktok")[1], t["tiktok"])
            log(f"TikTok posted: publish_id={results['tiktok']}")
        except Exception as e:
            errors["tiktok"] = str(e)[:500]; log(f"TikTok FAILED: {e}")
    return {"results": results, "errors": errors}


def missing_secrets(cfg, posting: bool) -> list[str]:
    need = ["ANTHROPIC_API_KEY"] if cfg["claude"].get("enabled", True) else []
    t = cfg["targets"]
    if posting and t.get("instagram", {}).get("enabled"):
        need += ["IG_USER_ID", "IG_ACCESS_TOKEN"]
    if posting and t.get("tiktok", {}).get("enabled"):
        need += ["TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET"]
        if not (ROOT / "data" / "tiktok_state.enc").exists():
            need.append("TIKTOK_REFRESH_TOKEN")
    if posting and t.get("youtube_shorts", {}).get("enabled"):
        need += ["YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"]
    return [n for n in need if not os.environ.get(n)]


def _origin_json(path: str, ref: str = "main"):
    import json
    import subprocess
    subprocess.run(["git", "fetch", "-q", "origin", ref], cwd=ROOT, capture_output=True)
    r = subprocess.run(["git", "show", f"origin/{ref}:{path}"], cwd=ROOT, capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None


def _claim_slot(slot: datetime) -> None:
    """Tell the PC that GitHub is posting this slot (so it never posts it too)."""
    import json
    from . import pcsync
    try:
        r = pcsync.Remote(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"])
        r.ensure_branch(pcsync.STATUS_BRANCH)
        body = {"slot": pcsync.iso(slot), "at": pcsync.iso(pcsync.utcnow()), "run": os.environ.get("GITHUB_RUN_ID")}
        r.put(pcsync.GITHUB_CLAIM, json.dumps(body).encode(), "GitHub: posting slot", branch=pcsync.STATUS_BRANCH)
    except Exception as e:
        log(f"could not mark the slot as taken by GitHub: {e}")


def _github_report(slot: datetime, result: str, title: str = "", creator: str = "", why: str = "") -> None:
    """GitHub tells your PC what it did for a slot (data/github_status.json, pc-status branch)."""
    import json
    from . import pcsync
    try:
        r = pcsync.Remote(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"])
        r.ensure_branch(pcsync.STATUS_BRANCH)
        body = {"slot": pcsync.iso(slot), "result": result, "title": title, "creator": creator, "why": why,
                "at": pcsync.iso(pcsync.utcnow()), "run": os.environ.get("GITHUB_RUN_ID")}
        r.put(pcsync.GITHUB_STATUS, json.dumps(body, ensure_ascii=False).encode(), f"GitHub: slot {result}",
              branch=pcsync.STATUS_BRANCH)
    except Exception as e:
        log(f"could not tell the PC what GitHub did: {e}")


def github_backup_turn(cfg, slot: datetime) -> bool:
    if not (cfg.get("pc") or {}).get("auto_post", False):
        _claim_slot(slot)                 # (an old PC version still running sees it and stays out)
        return True                       # your PC never posts by itself: GitHub posts every slot
    ok = _backup_turn(cfg, slot)
    if not ok:
        _github_report(slot, "left-to-pc", why="ton PC s'en est occupé")
    if ok:
        _claim_slot(slot)
    return ok


def _backup_turn(cfg, slot: datetime) -> bool:
    """On GitHub only: when your PC runs the bot, the PC posts and GitHub is the backup.
    Returns True if GitHub must post this slot (PC off, or the PC gave up on it)."""
    from . import pcsync
    status = _origin_json(pcsync.STATUS, "pc-status") or {}
    if not pcsync.pc_alive(status):
        return True                                          # PC off: GitHub posts as usual
    log(f"your PC is on: it posts the {slot:%H:%M} slot, GitHub only steps in if it doesn't")
    deadline = slot + timedelta(minutes=150)
    while datetime.now(timezone.utc) < deadline:
        hist_remote = _origin_json("data/history.json") or {}
        d = pcsync.backup_decision(status, hist_remote, slot, datetime.now(timezone.utc))
        if d == "skip":
            log("your PC posted this slot: nothing to do"); return False
        if d == "post":
            log("your PC did not post this slot: GitHub posts it (backup)"); return True
        time.sleep(300)
        status = _origin_json(pcsync.STATUS, "pc-status") or {}
    log("your PC is still working on this slot after 2.5 h: GitHub leaves it to the PC")
    return False


def slots_for_page(cfg, plan, tz) -> list:
    """Today's posting times (daily + planned) for the status page."""
    today = datetime.now(tz).date()
    out = set(campaign.slot_times(cfg, today))
    out |= {planned.at(e) for e in plan if not e.get("done") and planned.at(e).astimezone(tz).date() == today}
    return sorted(out)


def sleep_until(when: datetime):
    secs = (when - datetime.now(timezone.utc)).total_seconds()
    if secs > 0:
        log(f"waiting {secs/60:.1f} min until {when.isoformat()}")
        time.sleep(secs)


def single_url(cfg, hist, url: str, publish: bool) -> None:
    """Process ONE given link end to end: download, checks, cut if too long, caption, upload.
    publish=False stops right before publishing (invisible test)."""
    import re
    from .judge import clean_caption
    from .posters import instagram
    platform = "tiktok" if "tiktok.com" in url else "youtube"
    m = re.search(r"(?:v=|youtu\.be/|shorts/|video/)([\w-]+)", url)
    cand = {"key": f"{platform}:{m.group(1) if m else re.sub(r'\W', '', url)[-20:]}", "platform": platform,
            "url": url, "title": "", "uploader": "", "uploader_handle": "", "duration": None,
            "description": "", "source": "manual"}
    lines = [f"# Single link test {datetime.now(ZoneInfo(cfg['timezone'])):%d/%m/%Y %H:%M}", "", f"- Link: {url}"]

    def report(extra):
        lines.extend(extra)
        (ROOT / "reports").mkdir(exist_ok=True)
        (ROOT / "reports" / "last-link-test.md").write_text("\n".join(lines) + "\n")

    clip = sources.download(cand, WORK)
    if not clip:
        why = sources.LAST_ERROR[:300]
        blocked = "not a bot" in why
        report([f"- **Download: FAILED** - {'YouTube bot check (blocks GitHub servers)' if blocked else why}"])
        log(f"download failed: {why}")
        return
    info = media.probe(clip["path"])
    lines += [f"- Title: {clip['title']}", f"- Creator: {clip['uploader']}",
              f"- Download: OK ({info['width']}x{info['height']}, {info['duration']:.0f}s)"]
    if info["duration"] > cfg["max_duration_sec"]:
        clip["path"] = media.best_segment(clip["path"], cfg.get("long_videos", {}).get("clip_length_sec", 60))
        lines.append(f"- Too long: kept the most action-packed {media.probe(clip['path'])['duration']:.0f}s")
    frames = media.frames(clip["path"], WORK / "frames")
    hashes = dedupe.frame_hashes(frames)
    d = cfg["dedupe"]
    dup = dedupe.is_duplicate(hashes, hist["posted"], d["frame_distance"], d["matching_frames"],
                              mirror_hashes=dedupe.frame_hashes(frames, mirrored=True))
    if variety.unwanted(cfg, clip) or leftout.same(cfg, hashes, media.probe(clip["path"])["duration"]):
        report(["- **Not published: this creator is on the blacklist.**"])
        return
    lines.append(f"- Already posted before: {'YES, same as ' + dup['key'] + ' (' + dup.get('title','') + ')' if dup else 'no'}")
    lang = language.check(cfg, clip, clip["path"])
    lines.append(f"- English check: {lang or 'OK'}")
    vary = variety.check(cfg, clip, hist["posted"], [])
    lines.append(f"- Variety check: {vary or 'OK'}")
    clip["caption"] = clean_caption(clip)
    caption = build_caption(cfg, clip)[1]
    lines += ["", "Caption:", "```", caption, "```", ""]
    path = media.make_vertical(clip["path"])
    v = media.probe(path)
    lines.append(f"- Final video: {v['width']}x{v['height']}, {v['duration']:.0f}s")
    if dup and publish:
        report(["- **Not published: this clip was already posted (no recycled content).**"])
        return
    try:
        res, path = post_reel(clip["path"], path, caption, cfg["targets"]["instagram"], publish=publish)
        lines.append(f"- **Instagram: OK - {res}**")
        if publish:
            hist["posted"].append({"key": clip["key"], "url": url, "title": clip["caption"],
                                   "uploader": clip["uploader"], "label": "manual", "fit_score": None,
                                   "hashes": hashes, "posted_at": datetime.now(ZoneInfo(cfg["timezone"])).isoformat(timespec="seconds"),
                                   "results": {"instagram": res}, "errors": {}})
            save_history(hist)
    except Exception as e:
        lines.append(f"- **Instagram: FAILED - {str(e)[:400]}**")
    report([])
    log("\n".join(lines))


def tiktok_test() -> None:
    """Which TikTok account is connected, and what happened to the last drafts sent. Uploads nothing."""
    from .posters import buffer, tiktok
    cfg = load_config()
    hist = load_history()
    if buffer.enabled():                    # publishing goes through Buffer: check that instead
        ch = buffer.tiktok_channel(cfg["targets"]["tiktok"].get("account", ""))
        found = buffer.posts(ch["organizationId"], ch["id"], datetime.now(timezone.utc) - timedelta(days=3))
        log(f"Buffer connected to TikTok @{buffer.short(ch.get('name'))}; {len(found)} posts these days")
        for x in reversed(found):
            log(f"  {x['status']} {x.get('dueAt')} {x.get('externalLink') or ''} "
                f"{(x.get('error') or {}).get('message') or ''}")
        return
    h = {"Authorization": f"Bearer {tiktok._access_token()}"}
    lines = [f"# TikTok check {datetime.now(ZoneInfo(cfg['timezone'])):%d/%m/%Y %H:%M}", ""]
    acc = tiktok.account(h)
    lines += ["## Connected account", "```", json.dumps(acc, ensure_ascii=False)[:800], "```", ""]
    sent = [(p.get("posted_at", ""), p.get("title", "")[:60], p["results"]["tiktok"])
            for p in hist["posted"] if str((p.get("results") or {}).get("tiktok", "")).startswith("v_")][-8:]
    sent += [("", "(test run 19/12)", x) for x in os.environ.get("TIKTOK_IDS", "").split() if x]
    lines.append("## Last drafts sent")
    for at, title, pid in sent:
        lines.append(f"- {at} {title} -> {json.dumps(tiktok.status(pid, h), ensure_ascii=False)[:400]}")
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "last-tiktok-test.md").write_text("\n".join(lines) + "\n")
    log("\n".join(lines))
    shutil.rmtree(WORK, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--now", action="store_true", help="post immediately, ignore the 12:00 schedule")
    ap.add_argument("--count", type=int, default=1, help="with --now: how many clips, one minute apart")
    ap.add_argument("--dry-run", action="store_true", help="pick clips but do not post")
    ap.add_argument("--upload-test", action="store_true",
                    help="pick clips and upload them to Instagram WITHOUT publishing (invisible test)")
    ap.add_argument("--url", default="", help="process this one link (with --upload-test or --now)")
    ap.add_argument("--slot", default="", help="exact slot this run is for (ISO time; used by the PC bot)")
    ap.add_argument("--planned", action="store_true",
                    help="post the clip planned in data/planned.json for the coming hour")
    ap.add_argument("--tiktok-test", action="store_true",
                    help="pick one clip and send it to your TikTok drafts (nothing public)")
    args = ap.parse_args()
    if args.url:
        cfg0 = load_config()
        if not args.upload_test and not cfg0.get("live", False):
            log("NOT LIVE: set 'live: true' in config.yaml to allow real posts. Running as an invisible test.")
        single_url(cfg0, load_history(), args.url.strip(),
                   publish=bool(args.now and not args.upload_test and cfg0.get("live", False)))
        shutil.rmtree(WORK, ignore_errors=True)
        return
    if args.tiktok_test:
        tiktok_test()
        return
    if args.upload_test:
        args.dry_run = True

    cfg = load_config()
    hist = load_history()
    tz = ZoneInfo(cfg["timezone"])
    now = datetime.now(timezone.utc)
    today = now.astimezone(tz).date()

    if not args.dry_run and not cfg.get("live", False):
        log("NOT LIVE: set 'live: true' in config.yaml to allow real posts. Nothing posted.")
        return
    if not args.dry_run and not args.slot and cfg["targets"].get("tiktok", {}).get("enabled") \
            and not cfg["targets"].get("instagram", {}).get("enabled"):
        if os.environ.get("GITHUB_ACTIONS") == "true":      # the queue: goes out by itself, or from your phone
            from . import phonequeue
            phonequeue.run(cfg, hist, now_count=args.count if args.now else 0)
            return
    hist.setdefault("post_slots", [])
    run_slot = None
    plan = planned.load()
    forced = datetime.fromisoformat(args.slot) if args.slot else None
    from .pcsync import iso as _iso
    if forced and _iso(forced) in {_iso(datetime.fromisoformat(x)) for x in hist["post_slots"]}:
        log(f"slot {forced:%d/%m %H:%M} already posted"); return
    if args.planned:
        entry = planned.due(plan, forced) if forced else planned.next_due(plan, now)
        if not entry:
            log("nothing planned for this hour"); return
        run_slot = planned.at(entry)
        today = run_slot.astimezone(tz).date()
        log(f"this run is for the planned {run_slot:%d/%m %H:%M} post: {entry['title']}")
    elif forced:
        run_slot = forced
        today = run_slot.astimezone(tz).date()
        log(f"this run is for the {run_slot:%H:%M} slot")
    elif not args.now and not args.dry_run:
        run_slot, why = campaign.next_slot(cfg, now, hist["post_slots"])
        if not run_slot:
            log(f"nothing to do: {why}"); return
        today = run_slot.date()
        log(f"this run is for the {run_slot:%H:%M} slot")

    if run_slot and os.environ.get("GITHUB_ACTIONS") == "true":
        if not github_backup_turn(cfg, run_slot):
            return
        from . import pcsync
        remote = _origin_json("data/history.json")          # the PC may have posted meanwhile
        if remote:
            hist = pcsync.merge_history(remote, hist); save_history(hist)
        if _iso(run_slot) in {_iso(datetime.fromisoformat(x)) for x in hist.get("post_slots", [])}:
            log(f"slot {run_slot:%d/%m %H:%M} already posted by another run"); return
        remote_plan = _origin_json("data/planned.json")
        if remote_plan:
            plan = pcsync.merge_planned(remote_plan, plan)

    missing = missing_secrets(cfg, posting=not args.dry_run or args.upload_test)
    if missing:
        log("not set up yet, skipping. Missing GitHub secrets: " + ", ".join(missing))
        return

    # The 2-week test starts on the first real posting day, never on a dry run.
    if not args.dry_run:
        if not hist["campaign_start"]:
            hist["campaign_start"] = today.isoformat()
        if not checkpoint_gate(cfg, hist, today):
            save_history(hist); return

    try:
        learn_from_instagram(cfg)
    except Exception as e:
        log(f"could not learn from Instagram: {e}")
    if cfg["caption"].get("hashtags") == "auto":
        cfg["caption"]["hashtags"] = []
    # --now = catch up one missed slot right away (one clip); dry runs preview the whole day
    slots = [run_slot] if run_slot else ([now + timedelta(minutes=k) for k in range(max(1, min(args.count, 5)))]
                                         if args.now and not args.dry_run else campaign.slot_times(cfg, today))
    queued = []
    from .posters import instagram as _ig
    for q in manual.ready_queue(hist):
        if len(queued) >= len(slots):
            break
        if args.dry_run or _ig.container_ok(q["container_id"], cfg["targets"]["instagram"]):
            queued.append(q)
        else:
            log(f"queued {q['key']} can't be published any more (expired or old code): a searched clip takes its slot")
    for q in queued:
        q.setdefault("label", "manual"); q.setdefault("fit_score", None)
        log(f"from your PC queue: {q['key']} - {q.get('title', '')}")
    entry = planned.due(plan, run_slot) if run_slot else None
    clips = []
    if entry and entry.get("url"):
        try:
            pc = planned.prepare(entry, WORK)
            d = cfg["dedupe"]
            dup = dedupe.is_duplicate(pc["hashes"], hist["posted"], d["frame_distance"], d["matching_frames"])
            why = variety.check(cfg, pc, hist["posted"], [])
            if variety.official(cfg, pc):                       # never official content, even planned
                log("planned clip is official Warhammer / publisher content: never reposted; a searched clip takes the slot")
                entry["skipped"] = "official content"
            elif dup or (why and why.startswith("same title")):   # never a recycled post, even planned
                log(f"planned clip already on the account ({dup['key'] if dup else why}): a searched clip takes the slot")
                entry["skipped"] = "already posted"
            else:
                clips = [pc]
                log(f"planned clip for this slot: {entry['title']} ({entry['url']})")
        except Exception as e:
            log(f"planned clip could not be prepared ({e}); a searched clip takes the slot")
    if not clips:
        if entry:
            log("planned slot: the bot searches a clip that differs from the rest of the day")
        clips = queued + pick_clips(cfg, hist, len(slots) - len(queued),
                                    extra=manual.as_history_entries() + planned.history_entries(plan, entry),
                                    exclude=planned.keys(plan))
    save_history(hist)
    if args.dry_run:
        title = "Upload test (nothing published)" if args.upload_test else "Dry run"
        lines = [f"# {title} {datetime.now(tz):%d/%m/%Y %H:%M}", "",
                 f"Rejected so far (all runs): {len(hist['rejected'])}", ""]
        for c in clips:
            if c.get("container_id"):
                lines += [f"## (from your PC) {c.get('title','')}", "", f"- Source: {c.get('url','')}",
                          "- Already uploaded from your PC, will be published at the next slot", "",
                          "```", c.get("caption", ""), "```", ""]
                continue
            if args.upload_test:
                from .posters import instagram
                try:
                    path = media.make_vertical(c["path"])
                    v = media.probe(path)
                    res = instagram.post(path, build_caption(cfg, c)[1], cfg["targets"]["instagram"], publish=False)
                    c["upload_test"] = f"OK - {res} - video {v['width']}x{v['height']}, {v['duration']:.0f}s"
                    if cfg["targets"]["instagram"].get("also_story"):
                        try:
                            sres = instagram.post_story(path, cfg["targets"]["instagram"], publish=False)
                            c["upload_test"] += f" | story: OK ({sres})"
                        except Exception as e:
                            c["upload_test"] += f" | story: FAILED - {str(e)[:250]}"
                except Exception as e:
                    c["upload_test"] = f"FAILED - {str(e)[:400]}"
                log(f"UPLOAD TEST {c['key']}: {c['upload_test']}")
            log(f"WOULD POST {c['key']} fit={c['fit_score']} [{c['label']}] '{build_caption(cfg, c)[1]}'")
            lines += [f"## {c['title']}", "", f"- Source: {c['url']}", f"- Creator: {c['uploader']}",
                      f"- Score: {c['fit_score']} ({c['reason']})"]
            if c.get("upload_test"):
                lines.append(f"- **Instagram upload test: {c['upload_test']}**")
            lines += ["", "```", build_caption(cfg, c)[1], "```", ""]
        if not clips:
            lines.append("No clip picked. See the 'Run bot' log for download errors.")
        (ROOT / "reports").mkdir(exist_ok=True)
        name = "last-upload-test.md" if args.upload_test else "last-dry-run.md"
        (ROOT / "reports" / name).write_text("\n".join(lines) + "\n")
        shutil.rmtree(WORK, ignore_errors=True)
        return
    if not clips:
        log("no suitable new clips found today"); save_history(hist); sys.exit(1)   # red run = you get an email
    if len(clips) < len(slots):
        log(f"only found {len(clips)} clip(s) today")

    failed_slots = 0
    last_error = ""
    for i, clip in enumerate(clips):
        sl = slots[i] if i < len(slots) and slots[i] else datetime.now(tz)
        upcoming = [x for x in slots_for_page(cfg, plan, tz) if x > sl]
        status.update(sl, "pending", clip.get("caption") or clip.get("title", ""), clip.get("uploader", ""),
                      upcoming=upcoming)
        if not args.now:
            sleep_until(slots[i])
        elif i > 0:
            time.sleep(60)
        status.update(sl, "working", clip.get("caption") or clip.get("title", ""), clip.get("uploader", ""))
        out = publish(cfg, clip)
        tries = waits = 0
        seen_errors = []
        # the slot is a success as soon as the MAIN target worked: Instagram if it is on, else TikTok
        main_t = "instagram" if cfg["targets"].get("instagram", {}).get("enabled") else "tiktok"
        while not out["results"].get(main_t) and not clip.get("container_id"):
            err = str(out["errors"])
            seen_errors.append(err)
            if ("2207085" in err or "ProcessingFailedError" in err) and waits < 5:
                # Meta's servers are failing (not the clip): another clip would fail the same way,
                # so wait and retry the same clip, for up to ~2 hours, instead of giving up the slot
                waits += 1
                log(f"Instagram servers are failing (Meta-side error); retrying in 20 min ({waits}/5)")
                status.update(sl, "retrying", detail=f"Meta refuse la publication (erreur 2207085) - nouvel essai {waits}/5 dans 20 min")
                time.sleep(20 * 60)
                out = publish(cfg, clip)
                continue
            if tries >= 2 or not CLIP_FAULT.search(err):
                if "spam_risk" in err or "pending" in err.lower():
                    log("TikTok limit reached (too many drafts waiting in your inbox): publish or delete them")
                elif not CLIP_FAULT.search(err):
                    log("the error does not come from the video (login, limit or network): clip kept")
                break
            # this video was refused: never lose the slot, take another clip right away
            tries += 1
            hist["rejected"][clip["key"]] = f"{main_t} refused the video: {err[:150]}"
            log(f"{main_t} refused {clip['key']}; picking a replacement ({tries}/2)")
            done_today = [p for p in hist["posted"] if p.get("posted_at", "")[:10] == today.isoformat()]
            later = [c for c in clips if c is not clip]          # clips already planned for later slots
            repl = pick_clips(cfg, hist, 1, extra=manual.as_history_entries() + done_today + later + planned.history_entries(plan, entry),
                              exclude={c["key"] for c in clips} | planned.keys(plan))
            save_history(hist)
            if not repl:
                break
            clip = repl[0]
            out = publish(cfg, clip)
        for err in dict.fromkeys(seen_errors):            # problem -> diagnosis -> resolution -> recorded
            inc = incidents.record(main_t, err, "resolved" if out["results"].get(main_t) else "unresolved")
            log(f"problem: {inc['diagnosis']} -> {inc['resolution']}")
        for k in ("instagram_story", "tiktok"):
            if out["errors"].get(k):
                incidents.record(k, out["errors"][k], "unresolved")
        if not out["results"].get(main_t):
            log(f"nothing could be posted for slot {i + 1}")
            failed_slots += 1
            last_error = seen_errors[-1] if seen_errors else str(out["errors"])
            status.update(sl, "failed", detail=incidents.diagnose(last_error)[1])
            continue
        if main_t == "tiktok":
            status.update(sl, "posted", clip.get("caption") or clip.get("title", ""), clip.get("uploader", ""),
                          detail="dans tes brouillons TikTok : touche Publier")
        elif not clip.get("container_id"):
            status.update(sl, "confirming", clip.get("caption") or clip.get("title", ""), clip.get("uploader", ""),
                          detail="publié, vérification sur ton compte...")
            from .posters import instagram as _igc
            link = _igc.confirm(out["results"]["instagram"], cfg["targets"]["instagram"])
            status.update(sl, "posted" if link else "failed", link=link or "",
                          detail="" if link else "publié selon Meta mais introuvable sur le compte")
            log(f"confirmed on the account: {link}" if link else "WARNING: not found on the account")
        hist["posted"].append({
            "key": clip["key"], "url": clip["url"],
            "title": clip["title"] if clip.get("container_id") else (clip.get("caption") or clip["title"]),
            "uploader": clip["uploader"], "label": clip["label"], "fit_score": clip["fit_score"],
            "hashes": clip["hashes"], "posted_at": datetime.now(tz).isoformat(timespec="seconds"),
            **out,
        })
        save_history(hist)

    if entry:
        entry["done"] = True; entry["result"] = "posted" if not failed_slots else "failed"
        planned.save(plan)
    if run_slot and os.environ.get("GITHUB_ACTIONS") == "true":   # tell your PC what GitHub did
        last = hist["posted"][-1] if hist["posted"] and not failed_slots else {}
        _github_report(run_slot, "failed" if failed_slots else "posted", last.get("title", ""),
                       last.get("uploader", ""), incidents.diagnose(last_error)[1] if failed_slots else "")
    if run_slot and not failed_slots:          # a failed slot stays open for the next run
        hist["post_slots"].append(run_slot.isoformat())
    if today.isoformat() not in hist["post_days"]:
        hist["post_days"].append(today.isoformat())
    save_history(hist)
    shutil.rmtree(WORK, ignore_errors=True)
    if failed_slots or any(p.get("errors") for p in hist["posted"][-len(clips):]):
        sys.exit(1)  # makes the GitHub run show red so you notice


if __name__ == "__main__":
    main()
