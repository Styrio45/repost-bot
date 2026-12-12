"""Post a video via the TikTok Content Posting API (Direct Post, file upload)."""
import math
import os
import time

import requests

API = "https://open.tiktokapis.com/v2"
MB = 1024 * 1024


def _access_token() -> str:
    r = requests.post(f"{API}/oauth/token/", data={
        "client_key": os.environ["TIKTOK_CLIENT_KEY"].strip(),
        "client_secret": os.environ["TIKTOK_CLIENT_SECRET"].strip(),
        "grant_type": "refresh_token",
        "refresh_token": os.environ["TIKTOK_REFRESH_TOKEN"].strip(),
    }, timeout=30)
    r.raise_for_status()
    j = r.json()
    if "access_token" not in j:
        raise RuntimeError(f"TikTok token refresh failed: {j}")
    if j.get("refresh_token") and j["refresh_token"] != os.environ["TIKTOK_REFRESH_TOKEN"].strip():
        print("[tiktok] NOTE: TikTok issued a new refresh token; update the TIKTOK_REFRESH_TOKEN secret "
              "before the old one expires (run scripts/tiktok_auth.py again).")
    return j["access_token"]


def _check(r: requests.Response) -> dict:
    j = r.json()
    err = j.get("error", {})
    if r.status_code >= 400 or (err.get("code") not in (None, "ok")):
        raise RuntimeError(f"TikTok API error {r.status_code}: {j}")
    return j.get("data", {})


def post(path: str, caption: str, tcfg: dict) -> str:
    """mode 'draft' (default): the video lands in your TikTok inbox, you tap Post in the app.
    mode 'direct': posted directly (private until TikTok approves the app)."""
    token = _access_token()
    h = {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"}
    if tcfg.get("mode", "draft") == "draft":
        return _upload(path, h, f"{API}/post/publish/inbox/video/init/", {}, caption)

    info = _check(requests.post(f"{API}/post/publish/creator_info/query/", headers=h, timeout=30))
    privacy = tcfg.get("privacy", "PUBLIC_TO_EVERYONE")
    options = info.get("privacy_level_options") or []
    if options and privacy not in options:
        print(f"[tiktok] privacy {privacy} not allowed for this account/app, using {options[-1]}")
        privacy = options[-1]

    size = os.path.getsize(path)
    if size <= 64 * MB:
        chunk, count = size, 1
    else:
        chunk = 10 * MB
        count = size // chunk          # last chunk takes the remainder
    init = _check(requests.post(f"{API}/post/publish/video/init/", headers=h, timeout=30, json={
        "post_info": {"title": caption[:2200], "privacy_level": privacy,
                      "disable_duet": False, "disable_comment": False, "disable_stitch": False,
                      "video_cover_timestamp_ms": 1000},
        "source_info": {"source": "FILE_UPLOAD", "video_size": size,
                        "chunk_size": chunk, "total_chunk_count": count},
    }))
    publish_id, upload_url = init["publish_id"], init["upload_url"]

    with open(path, "rb") as f:
        for i in range(count):
            start = i * chunk
            end = size - 1 if i == count - 1 else start + chunk - 1
            f.seek(start)
            data = f.read(end - start + 1)
            r = requests.put(upload_url, data=data, timeout=300, headers={
                "Content-Type": "video/mp4", "Content-Length": str(len(data)),
                "Content-Range": f"bytes {start}-{end}/{size}"})
            if r.status_code not in (200, 201, 206):
                raise RuntimeError(f"TikTok upload chunk {i} failed: {r.status_code} {r.text[:300]}")

    # Wait (briefly) for TikTok to accept it; processing can continue after we return.
    for _ in range(20):
        time.sleep(3)
        st = _check(requests.post(f"{API}/post/publish/status/fetch/", headers=h, timeout=30,
                                  json={"publish_id": publish_id}))
        status = st.get("status")
        if status == "PUBLISH_COMPLETE":
            break
        if status == "FAILED":
            raise RuntimeError(f"TikTok publish failed: {st}")
    return publish_id


def _upload(path: str, h: dict, init_url: str, extra: dict, caption: str = "") -> str:
    """Upload a file to TikTok (drafts: caption is not sent, you add it in the app)."""
    size = os.path.getsize(path)
    if size <= 64 * MB:
        chunk, count = size, 1
    else:
        chunk = 10 * MB
        count = size // chunk
    init = _check(requests.post(init_url, headers=h, timeout=30, json={
        **extra, "source_info": {"source": "FILE_UPLOAD", "video_size": size,
                                 "chunk_size": chunk, "total_chunk_count": count}}))
    publish_id, upload_url = init["publish_id"], init["upload_url"]
    with open(path, "rb") as f:
        for i in range(count):
            start = i * chunk
            end = size - 1 if i == count - 1 else start + chunk - 1
            f.seek(start)
            data = f.read(end - start + 1)
            r = requests.put(upload_url, data=data, timeout=300, headers={
                "Content-Type": "video/mp4", "Content-Length": str(len(data)),
                "Content-Range": f"bytes {start}-{end}/{size}"})
            if r.status_code not in (200, 201, 206):
                raise RuntimeError(f"TikTok upload chunk {i} failed: {r.status_code} {r.text[:300]}")
    if caption:
        print(f"[tiktok] sent to your TikTok drafts/inbox. Caption to paste:\n{caption}")
    return publish_id
