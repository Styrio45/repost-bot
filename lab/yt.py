"""Lab (temporary): which pages of YouTube give the recent short videos, with their length and their views."""
import base64, json, subprocess, sys, urllib.parse
from concurrent.futures import ThreadPoolExecutor
sp = lambda *b: urllib.parse.quote(base64.b64encode(bytes(b)).decode(), safe="")
F = {"month+video+short": sp(18, 6, 8, 4, 16, 1, 24, 1), "month+shorts": sp(18, 4, 8, 4, 16, 9), "month+video+short+views": sp(8, 3, 18, 6, 8, 4, 16, 1, 24, 1),
     "month+short": sp(18, 4, 8, 4, 24, 1), "shorts": sp(18, 2, 16, 9)}
Q = {"book": "warhammer 40k voice acting", "lore": "warhammer 40k lore", "animation": "warhammer 40k animation", "edit": "warhammer 40k edit"}
PAGES = [(f"{f} | {q}", f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(Q[q])}&sp={F[f]}") for f, q in
         [("month+video+short", "book"), ("month+video+short", "lore"), ("month+video+short", "animation"), ("month+video+short", "edit"), ("month+shorts", "edit"), ("month+shorts", "book"),
          ("month+video+short+views", "book"), ("month+video+short+views", "edit"), ("month+short", "edit"), ("shorts", "edit")]] + [("plain", "ytsearch15:warhammer 40k edit 2026")]
def read(p):
    r = subprocess.run([sys.executable, "-m", "yt_dlp", "-J", "--flat-playlist", "--playlist-end", "25", p[1]], capture_output=True, text=True, timeout=120)
    try: return p, json.loads(r.stdout), r.stderr
    except ValueError: return p, {}, r.stderr
with ThreadPoolExecutor(8) as ex:
    for (name, url), d, err in ex.map(read, PAGES):
        e = d.get("entries") or []; print("=====", name, url, "|", len(e), "videos,", sum(bool(x.get("duration")) for x in e), "with a length,", sum(x.get("view_count") is not None for x in e), "with views", err[-200:])
        for x in e[:9]: print("  ", x.get("duration"), x.get("view_count"), (x.get("uploader") or "")[:20], "|", (x.get("title") or "")[:80], "|", x.get("url"))
