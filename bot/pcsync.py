"""Keeps your PC and GitHub in step, so a slot is never posted twice and never lost.

- The shared files (history, planned posts, learned profile, TikTok token...) live in the
  GitHub repo. The PC downloads them before each slot and sends its changes back after.
- data/pc_status.json says whether the PC is alive and which slot it is handling.
  GitHub (the backup) only posts a slot when the PC is off, or when the PC gave up on it.
"""
import base64
import json
import os
import time
from datetime import datetime, timedelta, timezone

import requests

API = "https://api.github.com"
STATUS = "data/pc_status.json"
SHARED = ["data/history.json", "data/planned.json", "data/account_profile.json",
          "data/discovered_creators.json", "data/tiktok_state.enc", "data/manual.json",
          "data/tiktok_creators.json", "data/tiktok_repost_ids.txt", "data/pool.json", "data/incidents.json"]
ALIVE_MIN = 20          # PC seen less than this ago = alive
BEAT_MIN = 15           # PC handling a slot sends a heartbeat at least this often


def utcnow():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


# ---------- merging (pure functions, used on both sides) ----------

def merge_history(remote: dict, local: dict) -> dict:
    """Union of both sides: nothing posted or learned on either side is ever lost."""
    out = dict(remote)
    seen = {(p.get("key"), str(p.get("posted_at", ""))[:16]) for p in remote.get("posted", [])}
    out["posted"] = list(remote.get("posted", [])) + [
        p for p in local.get("posted", []) if (p.get("key"), str(p.get("posted_at", ""))[:16]) not in seen]
    # Buffer: keep the "published" news learned by this run, and forget posts that never went out
    sent = {p["buffer"]["id"]: p for p in local.get("posted", []) if (p.get("buffer") or {}).get("status") == "sent"}
    gone = set(remote.get("unpublished", [])) | set(local.get("unpublished", []))
    out["posted"] = [sent.get((p.get("buffer") or {}).get("id"), p) for p in out["posted"]
                     if (p.get("buffer") or {}).get("id") not in gone or not p.get("buffer")]
    if gone:
        out["unpublished"] = sorted(gone)
    out["posted"].sort(key=lambda p: str(p.get("posted_at", "")))
    out["rejected"] = {**remote.get("rejected", {}), **local.get("rejected", {})}
    for k in ("post_days", "post_slots", "checkpoints_done", "replacements"):
        out[k] = sorted(set(remote.get(k, [])) | set(local.get(k, [])))
    out["campaign_start"] = remote.get("campaign_start") or local.get("campaign_start")
    for k, v in local.items():          # any other key only the PC knows
        out.setdefault(k, v)
    return out


def merge_planned(remote: list, local: list) -> list:
    by_at = {e["at"]: dict(e) for e in remote}
    for e in local:
        r = by_at.get(e["at"])
        if r is None:
            by_at[e["at"]] = dict(e)
        elif e.get("done") and not r.get("done"):
            r.update({k: v for k, v in e.items() if k in ("done", "result", "skipped")})
    return sorted(by_at.values(), key=lambda e: e["at"])


# ---------- GitHub contents API (PC side) ----------

class Remote:
    def __init__(self, repo: str, token: str):
        self.repo = repo
        self.h = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                  "X-GitHub-Api-Version": "2022-11-28"}

    def _url(self, path):
        return f"{API}/repos/{self.repo}/contents/{path}"

    def sha(self, path, ref=None):
        r = requests.get(self._url(path), headers=self.h, timeout=60, params={"ref": ref} if ref else None)
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.json()["sha"]

    def get(self, path, ref=None) -> bytes | None:
        r = requests.get(self._url(path), timeout=120, params={"ref": ref} if ref else None,
                         headers=self.h | {"Accept": "application/vnd.github.raw+json"})
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.content

    def put(self, path, data: bytes, message: str, merge=None, branch=None) -> None:
        """Write a file; if GitHub changed it meanwhile, merge (or retry) instead of overwriting."""
        for attempt in range(5):
            sha = self.sha(path, branch)
            body = data
            if merge and sha:
                current = self.get(path, branch)
                body = merge(current) if current is not None else data
            req = {"message": message, "content": base64.b64encode(body).decode()}
            if sha:
                req["sha"] = sha
            if branch:
                req["branch"] = branch
            r = requests.put(self._url(path), headers=self.h, json=req, timeout=120)
            if r.status_code in (200, 201):
                return
            if r.status_code in (409, 422):       # changed at the same moment: read again
                time.sleep(3 + attempt * 3)
                continue
            r.raise_for_status()
        raise RuntimeError(f"could not save {path} on GitHub")

    def ensure_branch(self, branch: str) -> None:
        r = requests.get(f"{API}/repos/{self.repo}/git/ref/heads/{branch}", headers=self.h, timeout=60)
        if r.status_code == 200:
            return
        r = requests.post(f"{API}/repos/{self.repo}/git/refs", headers=self.h, timeout=60,
                          json={"ref": f"refs/heads/{branch}", "sha": self.head_sha()})
        if r.status_code not in (201, 422):      # 422 = created at the same moment
            r.raise_for_status()

    def head_sha(self) -> str:
        r = requests.get(f"{API}/repos/{self.repo}/commits/main", timeout=60,
                         headers=self.h | {"Accept": "application/vnd.github.sha"})
        r.raise_for_status()
        return r.text.strip()

    def zipball(self) -> bytes:
        r = requests.get(f"{API}/repos/{self.repo}/zipball/main", headers=self.h, timeout=300)
        r.raise_for_status()
        return r.content


def sync_down(remote: Remote, root) -> dict:
    """Download the shared files. Returns {path: bytes} as downloaded (to see what changed)."""
    got = {}
    for p in SHARED:
        b = remote.get(p)
        if b is not None:
            (root / p).parent.mkdir(parents=True, exist_ok=True)
            (root / p).write_bytes(b)
            got[p] = b
    return got


def sync_up(remote: Remote, root, before: dict, label: str) -> list[str]:
    """Send back what the PC changed. History and planned posts are merged, never overwritten."""
    sent = []
    for p in SHARED:
        f = root / p
        if not f.exists():
            continue
        data = f.read_bytes()
        if before.get(p) == data:
            continue
        merge = None
        if p == "data/history.json":
            local = json.loads(data)
            merge = lambda cur, local=local: json.dumps(
                merge_history(json.loads(cur), local), indent=2, ensure_ascii=False).encode()
        elif p == "data/planned.json":
            local = json.loads(data)
            merge = lambda cur, local=local: (json.dumps(
                merge_planned(json.loads(cur), local), indent=2, ensure_ascii=False) + "\n").encode()
        remote.put(p, data, f"PC: {label} ({p.split('/')[-1]})", merge=merge)
        sent.append(p)
    return sent


STATUS_BRANCH = "pc-status"     # heartbeats go to their own branch, so main stays clean


def set_status(remote: Remote, **fields) -> dict:
    remote.ensure_branch(STATUS_BRANCH)
    cur = remote.get(STATUS, STATUS_BRANCH)
    st = json.loads(cur) if cur else {}
    st.update(fields)
    st["last_seen"] = iso(utcnow())
    remote.put(STATUS, (json.dumps(st, indent=2) + "\n").encode(), "PC: status", branch=STATUS_BRANCH)
    return st


GITHUB_CLAIM = "data/github_claim.json"   # on the pc-status branch: "GitHub is posting this slot"
GITHUB_STATUS = "data/github_status.json"  # on the pc-status branch: what GitHub did for its last slot


def github_claimed(remote: Remote, slot: datetime) -> bool:
    raw = remote.get(GITHUB_CLAIM, STATUS_BRANCH)
    if not raw:
        return False
    c = json.loads(raw)
    return bool(c.get("slot")) and iso(datetime.fromisoformat(c["slot"])) == iso(slot) and _age_min(c.get("at")) < 180


# ---------- GitHub side: should the backup post this slot? ----------

def _age_min(stamp) -> float:
    try:
        return (utcnow() - datetime.fromisoformat(stamp)).total_seconds() / 60
    except Exception:
        return 1e9


def pc_alive(status: dict) -> bool:
    return _age_min(status.get("last_seen")) < ALIVE_MIN


def backup_decision(status: dict, history: dict, slot: datetime, now: datetime) -> str:
    """'skip' (the PC posted it), 'wait' (the PC is on it), or 'post' (GitHub posts it)."""
    if iso(slot) in {iso(datetime.fromisoformat(s)) for s in history.get("post_slots", [])}:
        return "skip"
    mine = status.get("slot") and iso(datetime.fromisoformat(status["slot"])) == iso(slot)
    if mine and status.get("state") == "done":
        return "skip"
    if mine and status.get("state") == "failed":
        return "post"
    if mine and _age_min(status.get("beat") or status.get("last_seen")) < BEAT_MIN:
        return "wait"                                   # the PC is posting / retrying it
    if pc_alive(status) and now < slot + timedelta(minutes=10):
        return "wait"                                   # the PC is on and will take it
    return "post"
