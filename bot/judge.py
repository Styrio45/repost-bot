"""'Is this my kind of content?' — Claude looks at frames + metadata and scores the fit."""
import base64
import json
from pathlib import Path

import anthropic

SCHEMA = {
    "type": "object",
    "properties": {
        "label": {"type": "string", "description": "Short content type, e.g. 'dunk highlight'"},
        "fit_score": {"type": "integer", "description": "0-100 match with the account's style"},
        "reason": {"type": "string", "description": "One sentence explaining the score"},
        "caption": {"type": "string", "description": "Short hype caption for the repost, max 90 chars, no hashtags"},
    },
    "required": ["label", "fit_score", "reason", "caption"],
    "additionalProperties": False,
}

SYSTEM = (
    "You pick clips for a social media repost account. You are given the account's "
    "style description, the clips it posted recently, and a candidate clip (frames + "
    "metadata). Score how well the candidate fits what the account has been posting "
    "lately. Score low for off-topic content, interviews, ads, low-quality or "
    "text-heavy clips, and anything unlike recent posts. Write the caption in the "
    "same tone as recent posts."
)


def _img(p: Path) -> dict:
    return {"type": "image", "source": {"type": "base64",
            "media_type": "image/png" if p.suffix.lower() == ".png" else "image/jpeg",
            "data": base64.standard_b64encode(p.read_bytes()).decode()}}


def recent_profile(history: dict, n: int) -> str:
    recent = history["posted"][-n:]
    if not recent:
        return "(no posts yet — rely on the style description)"
    return "\n".join(f"- [{p.get('label','?')}] {p.get('title','')[:100]} (from {p.get('uploader','?')})"
                     for p in reversed(recent))


def judge(client: anthropic.Anthropic, cfg: dict, history: dict, clip: dict,
          frame_paths: list[Path]) -> dict | None:
    style = cfg["style"]
    text = (
        f"ACCOUNT STYLE:\n{style['description']}\n\n"
        + (("EXAMPLE CAPTIONS FROM THIS ACCOUNT (match this tone):\n" +
            "\n".join(f"- {c}" for c in cfg["caption"]["examples"]) + "\n\n")
           if cfg["caption"].get("examples") else "")
        + f"RECENT POSTS (newest first):\n{recent_profile(history, style.get('recent_posts_to_learn_from', 30))}\n\n"
        f"CANDIDATE CLIP:\nplatform: {clip['platform']}\ntitle: {clip['title']}\n"
        f"creator: {clip['uploader']}\nduration: {clip.get('duration')} s\n"
        f"description: {clip.get('description','')[:400]}\n\n"
        "The images above are frames from the candidate clip, in order."
    )
    content = [_img(p) for p in frame_paths[:4]] + [{"type": "text", "text": text}]
    resp = client.beta.messages.create(
        model=cfg["claude"]["model"],
        max_tokens=2000,
        system=SYSTEM,
        messages=[{"role": "user", "content": content}],
        output_config={"effort": cfg["claude"].get("effort", "low"),
                       "format": {"type": "json_schema", "schema": SCHEMA}},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if resp.stop_reason == "refusal":
        print(f"[judge] {clip['key']}: declined by safety filter, skipping")
        return None
    body = next((b.text for b in resp.content if b.type == "text"), None)
    if not body:
        return None
    out = json.loads(body)
    out["fit_score"] = max(0, min(100, int(out["fit_score"])))
    return out


def judge_free(cfg: dict, clip: dict) -> dict:
    """Free mode (no AI): keyword match on title/description, caption = cleaned title."""
    import re
    style = cfg["style"]
    text = f"{clip.get('title','')} {clip.get('description','')}".lower()
    bad = [k for k in style.get("exclude_keywords", []) if k.lower() in text]
    # whole words only, and never inside an @mention ("lore" in "explore", "magnus" in "@magnus_red")
    words = re.sub(r"@[\w.]+", " ", text)
    good = [k for k in style.get("keywords", [])
            if re.search(("(?<![a-z])" if k[0].isalpha() else "") + re.escape(k.lower())
                         + r"(?:s|es|\d\w*)?(?![a-z])", words)]
    if bad:
        return {"label": "excluded", "fit_score": 0, "reason": f"contains {bad[0]!r}", "caption": ""}
    score = min(100, 60 + 20 * len(good)) if good else 0
    label = good[0] if good else "no keyword"
    caption = clean_caption(clip)
    return {"label": label, "fit_score": score,
            "reason": f"keywords: {', '.join(good) or 'none'}", "caption": caption}


def is_trusted(cfg: dict, clip: dict) -> bool:
    t = cfg.get("trusted") or {}
    src = (clip.get("source") or clip.get("url") or "").lower()
    up = (clip.get("uploader") or "").lower()
    return (any(x.lower() in src for x in t.get("sources", []))
            or any(x.lower() == up for x in t.get("uploaders", [])))


def judge_trusted(cfg: dict, clip: dict) -> dict:
    """Official channel: accept animations/cinematics, reject rules/painting/etc."""
    import re
    t = cfg["trusted"]
    text = f"{clip.get('title','')} {clip.get('description','')[:200]}".lower()
    bad = [k for k in t.get("exclude_keywords", []) if k.lower() in text]
    good = [k for k in t.get("keywords", []) if k.lower() in text]
    caption = clean_caption(clip)
    if bad or not good:
        why = f"contains {bad[0]!r}" if bad else "not an animation/cinematic"
        return {"label": "official (skipped)", "fit_score": 0, "reason": why, "caption": caption}
    return {"label": f"official {good[0]}", "fit_score": 95,
            "reason": f"official Warhammer {good[0]}", "caption": caption}


def clean_caption(clip: dict, limit: int = 120) -> str:
    """Short, clean caption from the original post.

    Keeps the first meaningful part (before '|', a new line or ' - '), drops
    hashtags, '...', and the creator's chatter ("repost cause it flopped",
    "follow for more"...). Never ends on a cut word.
    """
    import re
    title, desc = clip.get("title") or "", clip.get("description") or ""
    text = desc if (clip.get("platform") == "tiktok" or title.rstrip().endswith(("...", "…"))) and desc else title
    text = re.sub(r"#\S*", "", text)
    text = re.sub(r"\(?\s*\b(full (version|video|vid|animation)|watch (it )?(here|on \w+))\s*:?\s*(https?://|www\.)\S+", "", text, flags=re.I)
    text = re.sub(r"(https?://|www\.)\S+", "", text)          # no links in a caption
    chatter = re.compile(r"\b(repost|reposted|flopp|follow|like and|subscribe|link in bio|part \d|credit|"
                         r"sound|song|music|edit by|my edit|low effort|tiktok|fyp|bullsh)", re.I)
    parts = [p.strip(" -|·:,") for p in re.split(r"\s*\|\s*|\n+|\s+-\s+", text)]
    parts = [p for p in parts if p and not chatter.search(p)]
    text = parts[0] if parts else ""
    text = re.sub(r"(\.\.\.|…)\s*$", "", text)
    text = re.sub(r"\s+", " ", text).strip(" -|·")
    if len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0]
    return text
