"""Analyse your own Instagram posts and write reports/instagram-analysis.md.

Runs on GitHub Actions with the IG_USER_ID / IG_ACCESS_TOKEN secrets
(workflow "Analyse Instagram"). Reads only your own account.
"""
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timedelta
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
        "fields": "username,followers_count,follows_count,media_count,biography,profile_picture_url",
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


def insights_sections(token, user, posts, avg_likes):
    """Views / reach / saves / shares per post, account views, audience age/gender/country/city."""
    from concurrent.futures import ThreadPoolExecutor
    base = _graph(token)
    V = "v23.0"
    probe = requests.get(f"{base}/{V}/{posts[0]['id']}/insights", timeout=30,
                         params={"metric": "views", "access_token": token}).json()
    if "error" in probe:
        return ["## Vues / portée / enregistrements / partages", "",
                "Non disponibles : le code Instagram n'a pas l'autorisation « instagram_manage_insights ».",
                f"(réponse : {probe['error'].get('message', '')[:150]})", ""]

    # per-post insights for EVERY post (set INSIGHTS_LIMIT to cap it)
    lim = int(os.environ.get("INSIGHTS_LIMIT", "100000"))
    chosen = {p["id"]: p for p in posts[:lim]}
    if os.environ.get("LIGHT") == "1":          # frequent refresh: only the posts of the last 45 days
        cut = datetime.now(TZ) - timedelta(days=45)
        chosen = {k: p for k, p in chosen.items() if p["dt"] >= cut}

    def get(p):
        for metrics in ("views,reach,saved,shares,total_interactions", "views,reach,saved", "views"):
            j = requests.get(f"{base}/{V}/{p['id']}/insights", timeout=30,
                             params={"metric": metrics, "access_token": token}).json()
            if "error" not in j:
                for row in j.get("data", []):
                    vals = row.get("values") or [{}]
                    p[row["name"]] = (row.get("total_value") or {}).get("value", vals[0].get("value", 0)) or 0
                return
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(get, chosen.values()))
    got = [p for p in chosen.values() if "views" in p]
    missing = len(chosen) - len(got)
    L = ["## Vues (posts analysés : %d sur %d%s)" % (len(got), len(chosen),
         f" ; {missing} sans statistiques disponibles (anciens posts / photos)" if missing else ""), ""]
    if got:
        tv = sum(p["views"] for p in got)
        L += [f"- Vues totales sur ces posts : **{tv:,}**".replace(",", " "),
              f"- Vues moyennes par post : **{tv // len(got):,}**".replace(",", " "),
              f"- Portée moyenne : {sum(p.get('reach', 0) for p in got) // len(got):,}".replace(",", " "),
              f"- Enregistrements moyens : {sum(p.get('saved', 0) for p in got) / len(got):.0f} · "
              f"partages moyens : {sum(p.get('shares', 0) for p in got) / len(got):.0f}", ""]
        recent = sorted(got, key=lambda p: p["dt"], reverse=True)
        L += ["### 15 derniers posts", "", "| date | vues | likes | partages | enreg. | légende |", "|---|---|---|---|---|---|"]
        for p in recent[:15]:
            cap = (p.get("caption") or "").split("\n")[0].replace("|", "/")[:60]
            L.append(f"| {p['dt']:%d/%m %Hh} | {p.get('views', 0):,} | {p['likes']:,} | {p.get('shares', 0)} | {p.get('saved', 0)} | {cap} |".replace(",", " "))
        L += ["", "### Top 15 en vues", "", "| date | vues | likes | légende |", "|---|---|---|---|"]
        for p in sorted(got, key=lambda p: -p["views"])[:15]:
            cap = (p.get("caption") or "").split("\n")[0].replace("|", "/")[:70]
            L.append(f"| {p['dt']:%d/%m/%y} | {p['views']:,} | {p['likes']:,} | {cap} |".replace(",", " "))
        L.append("")
        for key, title in (("style", "Vues moyennes par style"), ("topic", "Vues moyennes par sujet")):
            g = {}
            for p in got:
                g.setdefault(p.get(key) or "?", []).append(p["views"])
            rows = sorted(((k, sum(v) // len(v), len(v)) for k, v in g.items() if len(v) >= 3), key=lambda r: -r[1])
            L += [f"### {title}", "", "| | vues moyennes | posts |", "|---|---|---|"]
            L += [f"| {k} | {m:,} | {n} |".replace(",", " ") for k, m, n in rows[:20]] + [""]

    # account: views over the last 30 days
    import time as _t
    until = int(_t.time()); since = until - 29 * 86400
    j = requests.get(f"{base}/{V}/{user}/insights", timeout=30, params={
        "metric": "views,reach,accounts_engaged,total_interactions", "period": "day",
        "metric_type": "total_value", "since": since, "until": until, "access_token": token}).json()
    L += ["## Compte : 30 derniers jours", ""]
    if "error" in j:
        L += [f"(non disponible : {j['error'].get('message', '')[:120]})", ""]
    else:
        for row in j.get("data", []):
            val = (row.get("total_value") or {}).get("value", 0)
            L.append(f"- {row['name']} : **{val:,}**".replace(",", " "))
        L.append("")

    # audience demographics
    L += ["## Ton public (abonnés)", ""]
    for bd, title in (("age", "Âge"), ("gender", "Sexe"), ("country", "Pays"), ("city", "Villes")):
        j = requests.get(f"{base}/{V}/{user}/insights", timeout=30, params={
            "metric": "follower_demographics", "period": "lifetime", "metric_type": "total_value",
            "breakdown": bd, "access_token": token}).json()
        if "error" in j:
            L += [f"- {title} : non disponible ({j['error'].get('message', '')[:100]})"]
            continue
        try:
            res = j["data"][0]["total_value"]["breakdowns"][0]["results"]
        except (KeyError, IndexError):
            L += [f"- {title} : aucune donnée"]
            continue
        tot = sum(r["value"] for r in res) or 1
        res = sorted(res, key=lambda r: -r["value"])[:10]
        names = {"M": "hommes", "F": "femmes", "U": "non précisé"}
        L += [f"### {title}", ""] + [
            f"- {names.get(r['dimension_values'][0], r['dimension_values'][0])} : {r['value'] * 100 / tot:.1f} %"
            for r in res] + [""]
    return L


def write_profile(posts):
    """data/account_profile.json: what the account posts and what performs, recent posts
    weighted more (half-life 120 days). The daily bot ranks clips with it."""
    import math
    from bot import variety
    now = max(p["dt"] for p in posts)
    for p in posts:
        p["w"] = 0.5 ** ((now - p["dt"]).days / 120)
        p["vstyle"] = variety.style(p.get("caption") or "")
    # Learn from VIEWS when Instagram gives them; posts without views get an estimate
    # from their likes (median views-per-like of the account).
    with_views = [p for p in posts if p.get("views")]
    ratio = sorted(p["views"] / max(p["likes"], 1) for p in with_views)[len(with_views) // 2] if with_views else 0
    for p in posts:
        p["perf"] = p.get("views") or (p["likes"] * ratio if ratio else p["likes"])
    metric = "views" if len(with_views) >= len(posts) // 3 else "likes"
    if metric == "likes":
        for p in posts:
            p["perf"] = p["likes"]
    W = sum(p["w"] for p in posts) or 1
    avg = sum(p["perf"] * p["w"] for p in posts) / W or 1

    def groups(key, min_n, lo, hi):
        g = {}
        for p in posts:
            k = p.get(key)
            if k and k != "général":
                g.setdefault(k, []).append(p)
        out = {}
        for k, ps in g.items():
            w = sum(x["w"] for x in ps)
            m = sum(x["perf"] * x["w"] for x in ps) / (w or 1)
            score = max(lo, min(hi, 25 * math.log2(max(m, 1) / avg))) if len(ps) >= min_n else 0
            out[k] = {"posts": len(ps), "share": round(w / W, 3), f"avg_{metric}": round(m), "score": round(score, 1)}
        return out
    prof = {"generated": datetime.now(TZ).isoformat(timespec="seconds"), "posts": len(posts),
            "learned_from": metric, f"avg_{metric}_weighted": round(avg),
            "styles": groups("vstyle", 5, -15, 20), "topics": groups("topic", 3, -12, 15),
            "creators": groups("credit", 2, -10, 15)}
    Path("data").mkdir(exist_ok=True)
    Path("data/account_profile.json").write_text(json.dumps(prof, indent=1, ensure_ascii=False))
    print(f"profile: {len(prof['styles'])} styles, {len(prof['topics'])} topics, {len(prof['creators'])} creators")


def write_app_stats(prof, posts):
    """Every post with its numbers, for the stats tab of the app (docs/stats.json)."""
    import json
    old = {}
    f = Path("docs/stats.json")
    if f.exists():                               # posts not re-read keep their last known numbers
        try:
            old = {r["link"]: r for r in json.loads(f.read_text(encoding="utf-8"))["posts"] if r.get("link")}
        except Exception:
            old = {}
    for p in posts:
        o = old.get(p.get("permalink"))
        if o:
            for k in ("views", "reach", "shares", "saved"):
                if p.get(k) is None and o.get(k) is not None:
                    p[k] = o[k]
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from bot import variety
        import yaml
        cfg = yaml.safe_load(Path("config.yaml").read_text(encoding="utf-8"))
    except Exception:
        variety, cfg = None, {}
    rows = []
    for p in posts:
        cap = p.get("caption") or ""
        m = re.search(r"(?:all credits? to|credits? ?:|credit to|cr[ée]dit ?:?)\s*@?([\w.]+)", cap, re.I) or re.search(r"@([\w.]{3,30})", cap)
        first = cap.split("\n")[0]
        rows.append({"credit": (m.group(1).strip(".").lower() if m else None),
                     "style": variety.style(cap) if variety else None,
                     "topic": (variety.topic(cfg, cap) if variety else None),
                     "t": p["dt"].isoformat(timespec="minutes"), "type": p.get("media_product_type") or p.get("media_type"),
                     "likes": p.get("likes", 0), "comments": p.get("comments", 0), "views": p.get("views"),
                     "reach": p.get("reach"), "shares": p.get("shares"), "saved": p.get("saved"),
                     "title": (p.get("caption") or "").split("\n")[0][:90], "link": p.get("permalink", "")})
    out = {"generated": datetime.now(TZ).isoformat(timespec="minutes"),
           "profile": {k: prof.get(k) for k in ("username", "followers_count", "follows_count", "media_count")},
           "posts": rows}
    Path("docs").mkdir(exist_ok=True)
    Path("docs/stats.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main():
    token, user = os.environ["IG_ACCESS_TOKEN"].strip(), os.environ["IG_USER_ID"].strip()
    prof, posts = fetch(token, user)
    if prof.get("profile_picture_url"):           # keep a copy of your profile logo
        try:
            img = requests.get(prof["profile_picture_url"], timeout=30).content
            Path("reports").mkdir(exist_ok=True)
            Path("reports/profile-picture.jpg").write_bytes(img)
        except Exception as e:
            print(f"profile picture not saved: {e}")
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
        # titles you gave to untitled posts (stored in the bot's history) count as their caption
        hist_titles = {}
        hp = Path(__file__).resolve().parent.parent / "data" / "history.json"
        if hp.exists():
            for hx in json.loads(hp.read_text()).get("posted", []):
                if hx["key"].startswith("instagram:") and hx.get("title") and not hx["title"].startswith("#"):
                    hist_titles[hx["key"].split(":", 1)[1]] = hx["title"]
            for hx in json.loads(hp.read_text()).get("posted", []):   # posts made by the bot
                iid = (hx.get("results") or {}).get("instagram")
                if iid and hx.get("title"):
                    hist_titles.setdefault(str(iid), hx["title"])
        for p in posts:
            cap = p.get("caption") or ""
            if p["id"] in hist_titles and (not cap.strip() or cap.strip().startswith("#")):
                cap = hist_titles[p["id"]] + "\n" + cap
                p["caption"] = cap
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
        if os.environ.get("LIGHT") == "1":
            insights_sections(token, user, posts, avg_all)
            write_app_stats(prof, posts)
            print(f"light refresh: stats.json updated ({len(posts)} posts, {prof.get('followers_count')} followers)")
            return
        L += insights_sections(token, user, posts, avg_all)

        L += ["## Top 15 posts (likes)", "", "| date | likes | comm. | légende | lien |", "|---|---|---|---|---|"]
        for p in sorted(posts, key=lambda p: -p["likes"])[:15]:
            cap = (p.get("caption") or "").replace("\n", " ").replace("|", "/")[:90]
            L.append(f"| {p['dt']:%d/%m/%y %Hh} | {p['likes']} | {p['comments']} | {cap} | {p.get('permalink','')} |")
        L += ["", "## 30 dernières légendes (texte complet)", ""]
        for p in posts[:30]:
            L += [f"### {p['dt']:%d/%m/%Y %H:%M} · {p['likes']} likes", "", "```", p.get("caption") or "(vide)", "```", ""]

    if posts:
        write_profile(posts)
        write_app_stats(prof, posts)
    out = Path("reports/instagram-analysis.md")
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(L) + "\n")
    print("\n".join(L[:12]))


if __name__ == "__main__":
    main()
