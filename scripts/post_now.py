"""Publish ONE link on Instagram right now, from your PC.

    python scripts/post_now.py https://youtube.com/shorts/XXXXXXXXXXX

Uses the file already in Downloads\\MP4 if it is there (otherwise downloads it),
runs the usual checks (already posted, English, variety), then publishes immediately.
Works even if the link was queued before (the old upload is ignored).
"""
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from yt_dlp import YoutubeDL  # noqa: E402

DOWNLOAD_DIR = Path(os.environ.get("USERPROFILE", os.path.expanduser("~"))) / "Downloads" / "MP4"
COOKIES = Path(__file__).resolve().parent / "cookies.txt"


def main():
    if len(sys.argv) < 2:
        raise SystemExit("Utilisation : python scripts/post_now.py <lien de la vidéo>")
    url = sys.argv[1].strip()
    opts = {"quiet": True, "no_warnings": True, "noplaylist": True}
    if COOKIES.exists():
        opts["cookiefile"] = str(COOKIES)
    with YoutubeDL(opts) as y:
        info = y.extract_info(url, download=False)
    vid = info["id"]
    found = sorted(DOWNLOAD_DIR.glob(f"*[[]{vid}[]].mp4"))
    if found:
        path = found[0]
        print(f"Fichier déjà téléchargé : {path.name}")
    else:
        DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
        dl = opts | {"format": "bestvideo*+bestaudio/best", "format_sort": ["res", "fps", "br"], "merge_output_format": "mp4",
                     "outtmpl": str(DOWNLOAD_DIR / "%(title).100s [%(id)s].%(ext)s"), "windowsfilenames": True}
        with YoutubeDL(dl) as y:
            info = y.extract_info(url, download=True)
        path = sorted(DOWNLOAD_DIR.glob(f"*[[]{vid}[]].mp4"))[0]
        print(f"Téléchargé : {path.name}")
    from bot.local import handle
    handle(str(path), info, url, post_now=True)


if __name__ == "__main__":
    main()
