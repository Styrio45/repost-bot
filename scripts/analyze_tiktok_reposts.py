"""Find the Warhammer 40k creators you repost most on your personal TikTok.

Reads data/tiktok_repost_ids.txt (from your TikTok data export), looks up each
video's public info with yt-dlp (no download), keeps the Warhammer ones and
writes reports/tiktok-reposts.md + data/tiktok_creators.json.
Runs on GitHub Actions ("Analyse TikTok reposts").
"""
import json
import os
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from yt_dlp import YoutubeDL

ROOT = Path(__file__).resolve().parent.parent
LIMIT = int(os.environ.get("LIMIT", "1500"))
WH = re.compile(r"\b(" + "|".join([
    r"warhammer\w*", r"40k", r"wh40k", r"40000", r"horus heresy", r"heresy", r"primarchs?", r"astartes",
    r"space ?marines?", r"custodes", r"custodian", r"emperor of mankind", r"god ?emperor", r"imperium",
    r"chaos (?:gods?|space marines?|undivided)", r"khorne", r"nurgle", r"tzeentch", r"slaanesh", r"sanguinius", r"angron", r"konrad",
    r"curze", r"night ?lords?", r"perturabo", r"fulgrim", r"guilliman", r"lorgar", r"mortarion",
    r"alpharius", r"omegon", r"vulkan", r"ferrus", r"corax", r"jaghatai", r"leman russ", r"rogal dorn",
    r"magnus the red", r"lion el'?jonson", r"abaddon", r"kharn", r"tyranids?", r"necrons?", r"aeldari",
    r"eldar", r"orks?", r"waaagh", r"inquisitor", r"sororitas", r"mechanicus", r"tech ?priests?",
    r"ultramarines?", r"blood angels?", r"dark angels?", r"space wolves", r"black templars?",
    r"world eaters?", r"iron warriors?", r"death guard", r"thousand sons", r"word bearers?",
    r"grey knights?", r"death korps", r"krieg", r"cadian", r"astra militarum", r"titus", r"darktide",
    r"grimdark", r"servitor", r"ciaphas cain", r"eisenhorn"]) + r")\b", re.I)


def info(vid: str) -> dict | None:
    opts = {"quiet": True, "no_warnings": True, "skip_download": True, "ignoreerrors": True}
    try:
        with YoutubeDL(opts) as y:
            i = y.extract_info(f"https://www.tiktok.com/@/video/{vid}", download=False)
    except Exception:
        return None
    if not i:
        return None
    return {"id": vid, "uploader": i.get("uploader") or "", "channel_id": i.get("channel_id") or "",
            "title": (i.get("title") or "")[:200], "description": (i.get("description") or "")[:400],
            "views": i.get("view_count") or 0, "likes": i.get("like_count") or 0,
            "duration": i.get("duration") or 0, "tags": i.get("tags") or []}


def main():
    ids = [l.strip() for l in (ROOT / "data/tiktok_repost_ids.txt").read_text().split() if l.strip()][:LIMIT]
    with ThreadPoolExecutor(8) as ex:
        found = [r for r in ex.map(info, ids) if r]
    print(f"looked up {len(ids)} reposts, {len(found)} still online")
    wh = []
    for r in found:
        text = " ".join([r["title"], r["description"], " ".join(r["tags"])])
        hits = sorted({h.lower() for h in WH.findall(text)})
        if hits:
            r["hits"] = hits
            wh.append(r)
    by = defaultdict(list)
    for r in wh:
        by[r["uploader"]].append(r)
    creators = sorted(by.items(), key=lambda kv: (-len(kv[1]), -sum(x["views"] for x in kv[1])))
    topics = Counter(h for r in wh for h in r["hits"])
    tags = Counter(t.lower() for r in wh for t in r["tags"])

    L = ["# Tes reposts TikTok (compte perso)", "",
         f"- Reposts regardés : {len(ids)} (les plus récents) · encore en ligne : {len(found)}",
         f"- **Warhammer 40k : {len(wh)}** ({len(wh) * 100 // max(len(found), 1)} %)",
         f"- Durée moyenne des vidéos WH40k : {sum(r['duration'] for r in wh) / max(len(wh), 1):.0f} s", "",
         "## Créateurs WH40k que tu repostes le plus", "",
         "| créateur | reposts | vues totales | exemple |", "|---|---|---|---|"]
    for name, rs in creators[:40]:
        ex = rs[0]["title"].replace("|", "/").replace("\n", " ")[:70]
        L.append(f"| @{name} | {len(rs)} | {sum(x['views'] for x in rs):,} | {ex} |")
    L += ["", "## Sujets", ""] + [f"- {t} : {n}" for t, n in topics.most_common(30)]
    L += ["", "## Hashtags des vidéos WH40k", ""] + [f"- #{t} : {n}" for t, n in tags.most_common(30)]
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports/tiktok-reposts.md").write_text("\n".join(L) + "\n")
    (ROOT / "data/tiktok_creators.json").write_text(json.dumps(
        [{"uploader": n, "channel_id": rs[0]["channel_id"], "reposts": len(rs),
          "views": sum(x["views"] for x in rs)} for n, rs in creators], indent=1))
    print("\n".join(L[:12]))


if __name__ == "__main__":
    main()
