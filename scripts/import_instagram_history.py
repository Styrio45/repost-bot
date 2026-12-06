"""Import your existing Instagram reels into data/history.json so the bot never
reposts a clip you already posted by hand. Downloads each reel once, hashes 5
frames, deletes the file. Runs on GitHub Actions ("Import Instagram history").
"""
import os
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot import dedupe, media  # noqa: E402
from bot.posters.instagram import _graph  # noqa: E402
from bot.state import load_history, save_history  # noqa: E402

LIMIT = int(os.environ.get("IMPORT_LIMIT", "1000"))


def credited(caption: str) -> str:
    m = re.search(r"credits?\s+(?:to\s+)?@?([^\n#]+)", caption or "", re.I)
    return m.group(1).strip() if m else ""


def main():
    if not os.environ.get("IG_ACCESS_TOKEN") or not os.environ.get("IG_USER_ID"):
        print("Instagram secrets not set, skipping import")
        return
    token, user = os.environ["IG_ACCESS_TOKEN"].strip(), os.environ["IG_USER_ID"].strip()
    base = _graph(token)
    hist = load_history()
    known = {p["key"] for p in hist["posted"]}
    # reels the bot published itself are already in history under their source key
    known |= {f"instagram:{p['results']['instagram']}" for p in hist["posted"]
              if p.get("results", {}).get("instagram")}
    url = f"{base}/v23.0/{user}/media"
    params = {"fields": "id,caption,media_type,media_url,permalink,timestamp", "limit": 50, "access_token": token}
    items = []
    while url and len(items) < LIMIT:
        j = requests.get(url, params=params, timeout=60).json()
        if "error" in j:
            sys.exit(f"Instagram API error: {j['error']}")
        items += j.get("data", [])
        url, params = j.get("paging", {}).get("next"), None
    items = [i for i in items[:LIMIT] if i.get("media_type") == "VIDEO" and f"instagram:{i['id']}" not in known]
    print(f"{len(items)} reels to import")

    imported = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for n, it in enumerate(items, 1):
            if not it.get("media_url"):
                continue
            f = tmp / f"{it['id']}.mp4"
            try:
                with requests.get(it["media_url"], stream=True, timeout=120) as r:
                    r.raise_for_status()
                    with open(f, "wb") as out:
                        for chunk in r.iter_content(1 << 20):
                            out.write(chunk)
                hashes = dedupe.frame_hashes(media.frames(str(f), tmp / "frames"))
            except Exception as e:
                print(f"skip {it['id']}: {e}")
                continue
            finally:
                f.unlink(missing_ok=True)
                for x in (tmp / "frames").glob("*"):
                    x.unlink()
            cap = it.get("caption") or ""
            imported.append({
                "key": f"instagram:{it['id']}", "url": it.get("permalink", ""),
                "title": cap.split("\n")[0][:120], "uploader": credited(cap), "label": "imported",
                "fit_score": None, "hashes": hashes,
                "posted_at": datetime.fromisoformat(it["timestamp"].replace("+0000", "+00:00")).isoformat(),
                "results": {"instagram": it["id"]}, "errors": {},
            })
            if n % 25 == 0:
                print(f"{n}/{len(items)}")
    # oldest first, before the bot's own posts
    imported.sort(key=lambda p: p["posted_at"])
    hist["posted"] = sorted(hist["posted"] + imported, key=lambda p: p["posted_at"])
    save_history(hist)
    print(f"imported {len(imported)} reels; history now has {len(hist['posted'])} posts")


if __name__ == "__main__":
    main()
