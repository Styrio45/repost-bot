"""News about Meta that matters for the bot (docs/meta-news.json, shown in the app's "Meta" tab).

Sources, each optional (a source that fails is skipped and noted):
  1. Meta for Developers blog (RSS)              - announcements
  2. Instagram Platform changelog                - API changes (publishing, Reels, permissions)
  3. Graph API changelog                         - new versions / deprecations
  4. GitHub issues from other developers         - live reports of errors like ours (2207085...)
  5. Your own bot (data/incidents.json)          - what Meta does to YOUR posts right now
Only items about Instagram / publishing / API / automation are kept.
"""
import html
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

OUT = Path("docs/meta-news.json")
UA = {"User-Agent": "Mozilla/5.0 (repost-bot news reader)"}
KEY = re.compile(r"instagram|reels?\b|content publishing|media_publish|graph api|marketing api|deprecat|"
                 r"rate limit|permission|app review|business login|webhook|2207|access token|creator", re.I)
IMPORTANT = re.compile(r"instagram|reels?|content publishing|media_publish|deprecat|breaking|2207|removed|"
                       r"no longer|required|must", re.I)
NOW = datetime.now(timezone.utc)
notes = []


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def item(date, source, title, url, summary=""):
    t = f"{title} {summary}"
    return {"date": date, "source": source, "title": text(title)[:160], "url": url,
            "summary": text(summary)[:400], "important": bool(IMPORTANT.search(t))}


def blog():
    r = requests.get("https://developers.facebook.com/blog/feed/", headers=UA, timeout=30)
    r.raise_for_status()
    out = []
    for it in ET.fromstring(r.content).iter("item"):
        title, link = it.findtext("title") or "", it.findtext("link") or ""
        desc = it.findtext("description") or ""
        try:
            d = datetime.strptime((it.findtext("pubDate") or "")[:25].strip(), "%a, %d %b %Y %H:%M:%S")
        except ValueError:
            d = NOW
        if KEY.search(f"{title} {desc}"):
            out.append(item(d.strftime("%Y-%m-%d"), "Blog Meta for Developers", title, link, desc))
    return out


def changelog(url, source):
    r = requests.get(url, headers=UA, timeout=30)
    r.raise_for_status()
    page = r.text
    out = []
    # entries look like a date heading followed by text; keep the ones that mention our topics
    for m in re.finditer(r"(?:<h[23][^>]*>)([^<]{3,120})</h[23]>(.{0,1500}?)(?=<h[23])", page, re.S):
        head, body = text(m.group(1)), text(m.group(2))
        dm = re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December)"
                       r"\s+\d{1,2},\s+20\d\d", f"{head} {body}")
        if not dm or not KEY.search(f"{head} {body}"):
            continue
        d = datetime.strptime(dm.group(0), "%B %d, %Y")
        if NOW.replace(tzinfo=None) - d > timedelta(days=400):
            continue
        out.append(item(d.strftime("%Y-%m-%d"), source, head, url, body))
    return out[:15]


def github_reports():
    tok = os.environ.get("GITHUB_TOKEN", "")
    since = (NOW - timedelta(days=30)).strftime("%Y-%m-%d")
    out = []
    for q in ('"2207085"', '"ProcessingFailedError" instagram', 'instagram reels "media_publish" error'):
        r = requests.get("https://api.github.com/search/issues", timeout=30,
                         params={"q": f"{q} created:>={since}", "sort": "created", "per_page": 10},
                         headers={"Accept": "application/vnd.github+json", **({"Authorization": f"Bearer {tok}"} if tok else {})})
        if r.status_code != 200:
            notes.append(f"recherche GitHub « {q} » : HTTP {r.status_code}")
            continue
        for i in r.json().get("items", []):
            if "Styrio45/repost-bot" in i["html_url"]:
                continue
            t = f"{i['title']} {i.get('body') or ''}"
            if not re.search(r"instagram|\big\b|reel", t, re.I) or not re.search(
                    r"2207085|ProcessingFailedError|media_publish|Request processing failed", t):
                continue                       # only reports of the same kind of refusal as ours
            x = item(i["created_at"][:10], "Même problème chez un autre développeur (GitHub)", i["title"], i["html_url"],
                     (i.get("body") or "")[:400])
            x["important"] = "2207085" in t           # exactly our error
            x["closed"] = i.get("state") == "closed"
            out.append(x)
    seen, uniq = set(), []
    for x in out:
        if x["url"] not in seen:
            seen.add(x["url"]); uniq.append(x)
    return uniq[:15]


def own_bot():
    """What Meta does to OUR posts, from the bot's own problem log."""
    f = Path("data/incidents.json")
    if not f.exists():
        return None
    db = json.loads(f.read_text(encoding="utf-8"))
    meta = db.get("meta-outage")
    if not meta:
        return {"state": "ok", "text": "Aucun refus de Meta enregistré par le bot."}
    last = meta.get("last", "")
    res = meta.get("outcomes", {})
    recent = last and NOW - datetime.fromisoformat(last) < timedelta(hours=12)
    return {"state": "blocked" if recent and not res.get("resolved") else "watch",
            "text": f"Meta a refusé {meta['count']} publication(s) du bot (dernière fois : {last[:16].replace('T', ' ')} UTC). "
                    f"{meta['resolution']}.", "first": meta.get("first", ""), "last": last}


def main():
    items = []
    for name, fn in (("Blog Meta", blog),
                     ("Changelog Instagram", lambda: changelog("https://developers.facebook.com/docs/instagram-platform/changelog/",
                                                               "Changelog API Instagram")),
                     ("Changelog Graph API", lambda: changelog("https://developers.facebook.com/docs/graph-api/changelog/",
                                                               "Changelog Graph API")),
                     ("Signalements GitHub", github_reports)):
        try:
            got = fn()
            items += got
            print(f"{name}: {len(got)} item(s)")
        except Exception as e:
            notes.append(f"{name} indisponible ({str(e)[:80]})")
            print(f"{name}: skipped ({e})")
    items.sort(key=lambda x: x["date"], reverse=True)
    out = {"generated": NOW.isoformat(timespec="minutes"), "bot": own_bot(), "items": items[:60], "notes": notes}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(items)} item(s) written; notes: {notes}")


if __name__ == "__main__":
    sys.exit(main())
