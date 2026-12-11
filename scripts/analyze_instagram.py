"""Analyse your own Instagram posts and write reports/instagram-analysis.md.

Runs on GitHub Actions with the IG_USER_ID / IG_ACCESS_TOKEN secrets
(workflow "Analyse Instagram"). Reads only your own account.
"""
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot.posters.instagram import _graph  # noqa: E402

TZ = ZoneInfo("Europe/Paris")
DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
FIELDS = "id,caption,media_type,media_product_type,like_count,comments_count,timestamp,permalink"


def fetch(token, user, version="v23.0", limit=int(os.environ.get("LIMIT", "2000"))):
    base = _graph(token)
    prof = requests.get(f"{base}/{version}/{user}", timeout=30, params={
        "fields": "username,followers_count,follows_count,media_count,biography",
        "access_token": token}).json()
    if "error" in prof:
        sys.exit(f"Instagram API error: {prof['error']}")
    posts, url = [], f"{base}/{version}/{user}/media"
    params = {"fields": FIELDS, "limit": 50, "access_token": token}
    while url and len(posts) < limit:
        j = requests.get(url, params=params, timeout=30).json()
        if "error" in j:
            sys.exit(f"Instagram API error: {j['error']}")
        posts += j.get("data", [])
        url, params = j.get("paging", {}).get("next"), None
    return prof, posts[:limit]


def main():
    token, user = os.environ["IG_ACCESS_TOKEN"].strip(), os.environ["IG_USER_ID"].strip()
    prof, posts = fetch(token, user)
    for p in posts:
        p["dt"] = datetime.fromisoformat(p["timestamp"].replace("+0000", "+00:00")).astimezone(TZ)
        p["likes"] = p.get("like_count") or 0
        p["comments"] = p.get("comments_count") or 0
        p["tags"] = [t.lower() for t in re.findall(r"#\w+", p.get("caption") or "")]
        p["mentions"] = re.findall(r"@[\w.]+", p.get("caption") or "")

    L = [f"# Analyse Instagram @{prof.get('username')}", "",
         f"Généré le {datetime.now(TZ):%d/%m/%Y %H:%M} · {len(posts)} posts analysés", "",
         f"- Abonnés : {prof.get('followers_count')} · abonnements : {prof.get('follows_count')} · "
         f"posts au total : {prof.get('media_count')}",
         f"- Bio : {(prof.get('biography') or '').replace(chr(10), ' / ')}", ""]
    if not posts:
        L.append("Aucun post trouvé.")
    else:
        span = max((posts[0]["dt"] - posts[-1]["dt"]).days, 1)
        L += [f"- Rythme : {len(posts) / span * 7:.1f} posts/semaine "
              f"(du {posts[-1]['dt']:%d/%m/%Y} au {posts[0]['dt']:%d/%m/%Y})",
              f"- Likes moyens : {mean(p['likes'] for p in posts):.0f} · commentaires moyens : "
              f"{mean(p['comments'] for p in posts):.1f}", ""]

        types = Counter(p.get("media_product_type") or p.get("media_type") for p in posts)
        L += ["## Types de posts", ""] + [f"- {k} : {v}" for k, v in types.most_common()] + [""]

        def avg_by(key):
            groups = {}
            for p in posts:
                groups.setdefault(key(p), []).append(p["likes"])
            return sorted(((k, mean(v), len(v)) for k, v in groups.items()), key=lambda x: -x[1])
        L += ["## Likes moyens par jour (heure de Paris)", ""]
        L += [f"- {DAYS[k]} : {m:.0f} ({n} posts)" for k, m, n in avg_by(lambda p: p["dt"].weekday())] + [""]
        L += ["## Likes moyens par heure de publication", ""]
        L += [f"- {k:02d}h : {m:.0f} ({n} posts)" for k, m, n in avg_by(lambda p: p["dt"].hour)] + [""]

        tagc = Counter(t for p in posts for t in p["tags"])
        L += ["## Hashtags les plus utilisés", ""]
        L += [f"- {t} : {n} fois" for t, n in tagc.most_common(25)] + [""]
        tag_likes = {}
        for p in posts:
            for t in set(p["tags"]):
                tag_likes.setdefault(t, []).append(p["likes"])
        good = sorted(((t, mean(v), len(v)) for t, v in tag_likes.items() if len(v) >= 3), key=lambda x: -x[1])
        L += ["## Hashtags avec le plus de likes (utilisés 3 fois ou plus)", ""]
        L += [f"- {t} : {m:.0f} likes en moyenne ({n} posts)" for t, m, n in good[:15]] + [""]

        credits = Counter(m.lower() for p in posts for m in p["mentions"])
        L += ["## Comptes mentionnés / crédités", ""]
        L += [f"- {m} : {n} fois" for m, n in credits.most_common(20)] + [""]

        # ---- what each post is about (from its caption) ----
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from bot.state import load_config
        from bot import variety
        cfg = load_config()
        STYLES = [("meme", r"meme|dub|lol|lmao|😂|🤣|funny|be like|when you|pov"),
                  ("animation", r"animat|episode|short film|cgi|blender|3d"),
                  ("lore", r"lore|explain|story|book|history|why |who is|did you know"),
                  ("edit", r"edit|4k|cinematic|tribute|amv|music|song")]
        def style(cap):
            for name, rx in STYLES:
                if re.search(rx, cap or "", re.I):
                    return name
            return "autre / citation"
        for p in posts:
            cap = p.get("caption") or ""
            p["topic"] = variety.topic(cfg, cap.split("\n")[0]) or variety.topic(cfg, cap) or "général"
            p["style"] = style(cap)
            m = re.search(r"credits?\s+(?:to\s+)?@?([^\n#]+)", cap, re.I)
            p["credit"] = (m.group(1).strip().lower() if m else "")[:40]
            first = cap.split("\n")[0]
            p["caplen"] = "courte (≤ 4 mots)" if len(first.split()) <= 4 else "longue (5+ mots)"
        avg_all = mean(x["likes"] for x in posts)

        def table(title, key, min_n=3, top=25):
            groups = {}
            for p in posts:
                groups.setdefault(p[key], []).append(p["likes"])
            rows = sorted(((k, mean(v), len(v)) for k, v in groups.items() if len(v) >= min_n and k),
                          key=lambda r: -r[1])[:top]
            out = [f"## {title}", "", f"(moyenne du compte : {avg_all:.0f} likes ; seulement les groupes de {min_n}+ posts)", "",
                   "| | likes moyens | vs moyenne | posts |", "|---|---|---|---|"]
            out += [f"| {k} | {m:.0f} | {m / avg_all * 100 - 100:+.0f} % | {n} |" for k, m, n in rows]
            return out + [""]
        L += table("Par style de contenu", "style", 3)
        L += table("Par sujet (personnage / faction)", "topic", 3)
        L += table("Par créateur crédité", "credit", 3)
        L += table("Par longueur de légende", "caplen", 3)
        for p in posts:
            p["month"] = f"{p['dt']:%Y-%m}"
        groups = {}
        for p in posts:
            groups.setdefault(p["month"], []).append(p["likes"])
        L += ["## Évolution mois par mois", "", "| mois | posts | likes moyens |", "|---|---|---|"]
        L += [f"| {k} | {len(v)} | {mean(v):.0f} |" for k, v in sorted(groups.items())] + [""]

        # ---- insights (views, reach, saves, shares) if the token allows it ----
        base = _graph(token)
        probe = requests.get(f"{base}/v23.0/{posts[0]['id']}/insights", timeout=30,
                             params={"metric": "reach,saved,shares,views", "access_token": token}).json()
        if "error" in probe:
            L += ["## Vues / portée / enregistrements / partages", "",
                  "Non disponibles : le code Instagram n'a pas l'autorisation « instagram_manage_insights ».",
                  f"(réponse : {probe['error'].get('message', '')[:150]})", ""]
        else:
            L += ["## Vues / portée / enregistrements / partages", "", "Autorisation présente : à exploiter.", ""]

        L += ["## Top 15 posts (likes)", "", "| date | likes | comm. | légende | lien |", "|---|---|---|---|---|"]
        for p in sorted(posts, key=lambda p: -p["likes"])[:15]:
            cap = (p.get("caption") or "").replace("\n", " ").replace("|", "/")[:90]
            L.append(f"| {p['dt']:%d/%m/%y %Hh} | {p['likes']} | {p['comments']} | {cap} | {p.get('permalink','')} |")
        L += ["", "## 30 dernières légendes (texte complet)", ""]
        for p in posts[:30]:
            L += [f"### {p['dt']:%d/%m/%Y %H:%M} · {p['likes']} likes", "", "```", p.get("caption") or "(vide)", "```", ""]

    out = Path("reports/instagram-analysis.md")
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(L) + "\n")
    print("\n".join(L[:12]))


if __name__ == "__main__":
    main()
