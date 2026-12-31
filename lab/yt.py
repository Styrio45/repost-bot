"""Lab (temporary): what the lists of YouTube say, page by page."""
import json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
PAGES = ["https://www.youtube.com/results?search_query=warhammer+40k+book+voice+over&sp=EgIIBA%253D%253D", "https://www.youtube.com/results?search_query=warhammer+40k+book+voice+over&sp=CAI%253D",
         "https://www.youtube.com/results?search_query=warhammer+40k+book+voice+over&sp=EgIIBQ%253D%253D", "https://www.youtube.com/results?search_query=warhammer+40k+edit+%23shorts&sp=EgIIBA%253D%253D",
         "https://www.youtube.com/@RufusJuice/shorts", "https://www.youtube.com/@RufusJuice/videos", "https://www.youtube.com/@Alpharegon/shorts", "https://www.youtube.com/@Alpharegon/videos"]
def read(url):
    r = subprocess.run([sys.executable, "-m", "yt_dlp", "-J", "--flat-playlist", "--playlist-end", "25", url], capture_output=True, text=True, timeout=120)
    try: return url, json.loads(r.stdout), r.stderr
    except ValueError: return url, {}, r.stderr
with ThreadPoolExecutor(8) as ex:
    for url, d, err in ex.map(read, PAGES):
        e = d.get("entries") or []; print("=====", url, len(e), {k: d.get(k) for k in ("uploader_id", "uploader", "channel")}, err[-300:])
        for x in e[:25]: print(json.dumps({k: x.get(k) for k in ("id", "title", "url", "duration", "view_count", "uploader", "uploader_id", "channel", "timestamp")}, ensure_ascii=False)[:330])
