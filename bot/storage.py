"""The bot's own storage: the files of the GitHub releases "queue" (TikTok) and "snap" (Snapchat)."""
import hashlib
import os

import requests

API = "https://api.github.com"


class Release:
    def __init__(self, tag: str = "queue", name: str = "File d'attente TikTok"):
        self.repo, token = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]
        self.h = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                  "X-GitHub-Api-Version": "2022-11-28"}
        r = requests.get(f"{API}/repos/{self.repo}/releases/tags/{tag}", headers=self.h, timeout=60)
        if r.status_code == 404:
            r = requests.post(f"{API}/repos/{self.repo}/releases", headers=self.h, timeout=60, json={
                "tag_name": tag, "name": name, "prerelease": True, "make_latest": "false",
                "body": "Vidéos en attente pour l'application Astra posts. Supprimées après publication."})
        r.raise_for_status()
        self.id = r.json()["id"]

    def assets(self) -> dict[str, int]:
        out, page = {}, 1
        while True:
            r = requests.get(f"{API}/repos/{self.repo}/releases/{self.id}/assets", headers=self.h, timeout=60,
                             params={"per_page": 100, "page": page})
            r.raise_for_status()
            out.update({a["name"]: a["id"] for a in r.json()})
            if len(r.json()) < 100:
                return out
            page += 1

    def delete(self, asset_id: int) -> None:
        requests.delete(f"{API}/repos/{self.repo}/releases/assets/{asset_id}", headers=self.h, timeout=60)

    def upload(self, path: str, name: str, kind: str) -> str:
        """Returns the public download address."""
        for attempt in range(3):
            with open(path, "rb") as f:
                r = requests.post(f"https://uploads.github.com/repos/{self.repo}/releases/{self.id}/assets",
                                  headers=self.h | {"Content-Type": kind}, params={"name": name}, data=f, timeout=600)
            if r.status_code == 201:
                return r.json()["browser_download_url"]
            old = self.assets().get(name)                   # same name: left by an interrupted run
            if old:
                self.delete(old)
        raise RuntimeError(f"video not stored on GitHub: HTTP {r.status_code} {r.text[:150]}")

    def clean(self, names: set[str]) -> None:
        """Deletes every file that is not one of these."""
        for name, asset in self.assets().items():
            if name not in names:
                self.delete(asset)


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
