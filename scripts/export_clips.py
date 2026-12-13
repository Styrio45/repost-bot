"""Download clips, make them Instagram-ready (1080x1920) and write their captions,
so you can post them yourself from your phone (used when Instagram's API is down).

    python scripts/export_clips.py <link> [<link> ...]
Output: exports/NN_<title>.mp4 and exports/captions.md
"""
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bot import media, sources  # noqa: E402
from bot.judge import clean_caption  # noqa: E402
from bot.main import WORK, build_caption  # noqa: E402
from bot.state import ROOT, load_config  # noqa: E402

OUT = ROOT / "exports"


def main(urls):
    cfg = load_config()
    if cfg["caption"].get("hashtags") == "auto":
        cfg["caption"]["hashtags"] = []
    OUT.mkdir(exist_ok=True)
    notes = ["Clips prêts à poster (1080x1920). Télécharge la vidéo, copie la légende.", ""]
    n = 0
    for url in urls:
        platform = "tiktok" if "tiktok.com" in url else "youtube"
        m = re.search(r"(?:v=|youtu\.be/|shorts/|video/)([\w-]+)", url)
        cand = {"key": f"{platform}:{m.group(1) if m else re.sub(r'\W', '', url)[-20:]}", "platform": platform,
                "url": url, "title": "", "uploader": "", "uploader_handle": "", "duration": None,
                "description": "", "source": "manual"}
        clip = sources.download(cand, WORK)
        if not clip:
            print(f"download failed: {url}: {sources.LAST_ERROR[:200]}")
            continue
        clip["caption"] = clean_caption(clip)
        caption = build_caption(cfg, clip)[1]
        n += 1
        name = f"{n:02d}_" + re.sub(r"[^\w-]+", "_", clip["caption"] or clip["key"])[:40].strip("_") + ".mp4"
        shutil.copy(media.make_vertical(clip["path"]), OUT / name)
        info = media.probe(str(OUT / name))
        notes += [f"## {n}. {name}", "", f"Source : {url} · {info['duration']:.0f} s", "",
                  "```", caption, "```", ""]
        print(f"ready: {name}")
    (OUT / "captions.md").write_text("\n".join(notes) + "\n")
    if not n:
        sys.exit("no clip exported")


if __name__ == "__main__":
    main(sys.argv[1:])
