"""Post a video via the TikTok Content Posting API (Direct Post, file upload)."""
import math
import os
import time

import requests

API = "https://open.tiktokapis.com/v2"
MB = 1024 * 1024


STATE = os.path.join(os.path.dirname(__file__), "..", "..", "data", "tiktok_state.enc")


def _fernet():
    """Encryption key derived from the TikTok client secret (a GitHub secret): the saved
    token in the public repo is unreadable without it."""
    import base64
    import hashlib
    from cryptography.fernet import Fernet
    key = hashlib.sha256(("repost-bot:" + os.environ["TIKTOK_CLIENT_SECRET"].strip()).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def _saved_refresh_token() -> str | None:
    try:
        with open(STATE, "rb") as f:
            return _fernet().decrypt(f.read()).decode()
    except Exception:
        return None


def _save_refresh_token(tok: str) -> None:
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "wb") as f:
        f.write(_fernet().encrypt(tok.encode()))


def _access_token() -> str:
    """TikTok gives a new refresh token on each refresh; the newest one is kept (encrypted)
    in data/tiktok_state.enc, so the GitHub secret never has to be updated by hand."""
    candidates = [t for t in (_saved_refresh_token(), os.environ.get("TIKTOK_REFRESH_TOKEN", "").strip()) if t]
    last = None
    for rt in dict.fromkeys(candidates):
        r = requests.post(f"{API}/oauth/token/", data={
            "client_key": os.environ["TIKTOK_CLIENT_KEY"].strip(),
            "client_secret": os.environ["TIKTOK_CLIENT_SECRET"].strip(),
            "grant_type": "refresh_token", "refresh_token": rt}, timeout=30)
        j = r.json()
        if "access_token" in j:
            if j.get("refresh_token"):
                _save_refresh_token(j["refresh_token"])
            return j["access_token"]
        last = j
    raise RuntimeError(f"TikTok token refresh failed: {last}. Run scripts/tiktok_auth.py again "
                       "and update the TIKTOK_REFRESH_TOKEN secret.")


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
    mode = tcfg.get("mode", "auto")
    if mode == "auto":
        # Direct post carries the full caption (title, @credit, hashtags). An app TikTok has not
        # audited yet may only post privately: then you just switch the post to public.
        try:
            return post(path, caption, dict(tcfg, mode="direct"))
        except Exception as e:
            print(f"[tiktok] direct post not possible ({str(e)[:200]}); sending to your drafts instead")
            mode = "draft"
    if mode == "draft":
        try:   # some TikTok versions pre-fill the caption of an inbox draft
            return _upload(path, h, f"{API}/post/publish/inbox/video/init/",
                           {"post_info": {"title": caption[:2200]}}, caption)
        except RuntimeError as e:
            if "upload chunk" in str(e):
                raise
            print(f"[tiktok] draft with caption refused ({str(e)[:160]}); draft without caption")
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
    print(f"[tiktok] direct post as {privacy} with caption:\n{caption}")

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
    if "inbox" in init_url:
        # Check that TikTok really delivered it to the inbox (a publish_id alone proves nothing)
        st = {}
        for _ in range(40):
            time.sleep(5)
            st = _check(requests.post(f"{API}/post/publish/status/fetch/", headers=h, timeout=30,
                                      json={"publish_id": publish_id}))
            if st.get("status") in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE", "FAILED"):
                break
        print(f"[tiktok] TikTok status for {publish_id}: {st}")
        if st.get("status") == "FAILED":
            raise RuntimeError(f"TikTok refused the draft: {st.get('fail_reason') or st}")
        if st.get("status") not in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE"):
            print("[tiktok] WARNING: TikTok has not confirmed the delivery yet")
    if caption:
        print(f"[tiktok] sent to your TikTok drafts/inbox. Caption to paste:\n{caption}")
    return publish_id


def account(h: dict | None = None) -> dict:
    """Which TikTok account the saved authorization belongs to. The result goes to a public
    log, so any other account's name is shortened."""
    h = h or {"Authorization": f"Bearer {_access_token()}"}

    def short(name):
        name = name or ""
        if not name or name.lower().startswith("astraquantinutum"):
            return name
        return f"{name[:4]}…{name[-2:]} ({len(name)} caractères)"

    out = {}
    try:
        j = requests.get(f"{API}/user/info/", headers=h, timeout=30,
                         params={"fields": "display_name"}).json()
        out["display_name"] = short((j.get("data") or {}).get("user", {}).get("display_name"))
        out["profile_error"] = (j.get("error") or {}).get("code")
        j = requests.post(f"{API}/post/publish/creator_info/query/", timeout=30,
                          headers=dict(h, **{"Content-Type": "application/json; charset=UTF-8"})).json()
        data = j.get("data") or {}
        out["username"] = short(data.get("creator_username"))
        out["nickname"] = short(data.get("creator_nickname"))
        out["privacy_options"] = data.get("privacy_level_options")
        out["creator_error"] = (j.get("error") or {}).get("code")
    except Exception as e:
        out["error"] = str(e)[:200]
    return out


def status(publish_id: str, h: dict | None = None) -> dict:
    h = h or {"Authorization": f"Bearer {_access_token()}"}
    return requests.post(f"{API}/post/publish/status/fetch/", headers=h, timeout=30,
                         json={"publish_id": publish_id}).json()
