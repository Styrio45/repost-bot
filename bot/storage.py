"""Reading back the videos of the bot's own storage (the files of its GitHub releases)."""
import hashlib

import requests


def fetch(i: dict, folder) -> str:
    """The clip's video, from the bot's own storage (the same file as the phone's)."""
    r = requests.get(i["video"], timeout=300)
    r.raise_for_status()
    if i.get("sha256") and hashlib.sha256(r.content).hexdigest() != i["sha256"]:
        raise RuntimeError("the stored video is damaged")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{i['id']}.mp4"
    path.write_bytes(r.content)
    return str(path)
