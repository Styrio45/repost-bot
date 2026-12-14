"""What exactly does Meta refuse? Runs every step of a post separately, NEVER publishes.

    python scripts/diagnose_instagram.py <test.mp4>

1. token (valid? permissions? app?)      2. account + publishing quota
3. image container (image pipeline)      4. Reel by upload, several API versions
5. Reel by URL (Meta downloads it)       6. Story by upload
Each container is only created and checked (status), never published: nothing appears.
"""
import json
import os
import sys
import time

import requests

TOKEN = os.environ["IG_ACCESS_TOKEN"].strip()
UID = os.environ["IG_USER_ID"].strip()
G = "https://graph.facebook.com"
RUP = "https://rupload.facebook.com/ig-api-upload"
VIDEO = sys.argv[1]
RESULTS = []


def show(r):
    try:
        return json.dumps(r.json())[:600]
    except Exception:
        return f"HTTP {r.status_code} {r.text[:300]}"


def res(name, ok, detail):
    RESULTS.append((name, ok, detail))
    print(f"\n### {name}: {'OK' if ok else 'FAILED'}\n{detail}\n", flush=True)


def get(path, v="v23.0", **p):
    return requests.get(f"{G}/{v}/{path}", params=p | {"access_token": TOKEN}, timeout=60)


def post(path, v="v23.0", **d):
    return requests.post(f"{G}/{v}/{path}", data=d | {"access_token": TOKEN}, timeout=120)


def wait_status(cid, v, seconds=180):
    last = None
    for _ in range(seconds // 6):
        r = get(cid, v, fields="status_code,status")
        last = r.json()
        if last.get("status_code") in ("FINISHED", "ERROR", "EXPIRED"):
            break
        time.sleep(6)
    return last


def chunked_upload(v, chunk_mb):
    """Same upload, sent in pieces (offset header), as Meta allows to resume an upload."""
    r = post(f"{UID}/media", v, media_type="REELS", upload_type="resumable",
             caption="diagnostic - never published", share_to_feed="false")
    if "id" not in r.json():
        return False, f"container creation refused: {show(r)}"
    cid = r.json()["id"]
    data = open(VIDEO, "rb").read()
    step, off, last = int(chunk_mb * 1024 * 1024), 0, None
    while off < len(data):
        u = requests.post(f"{RUP}/{v}/{cid}", data=data[off:off + step], timeout=300, headers={
            "Authorization": f"OAuth {TOKEN}", "offset": str(off), "file_size": str(len(data))})
        last = u
        if u.status_code != 200:
            return False, f"container {cid}; piece at offset {off} refused: {show(u)}"
        off += step
    st = wait_status(cid, v)
    return st.get("status_code") == "FINISHED", f"container {cid}; {len(data)} bytes in pieces of {chunk_mb} MB {show(last)}; status: {json.dumps(st)}"


def reel_upload(v, scheme, story=False):
    fields = {"media_type": "STORIES" if story else "REELS", "upload_type": "resumable"}
    if not story:
        fields |= {"caption": "diagnostic - never published", "share_to_feed": "false"}
    r = post(f"{UID}/media", v, **fields)
    if "id" not in r.json():
        return False, f"container creation refused: {show(r)}"
    cid = r.json()["id"]
    data = open(VIDEO, "rb").read()
    u = requests.post(f"{RUP}/{v}/{cid}", data=data, timeout=300, headers={
        "Authorization": f"{scheme} {TOKEN}", "offset": "0", "file_size": str(len(data))})
    if u.status_code != 200:
        return False, f"container {cid} created; UPLOAD refused: {show(u)}"
    st = wait_status(cid, v)
    return st.get("status_code") == "FINISHED", f"container {cid}; upload OK {show(u)}; status: {json.dumps(st)}"


def main():
    # 1. token
    r = requests.get(f"{G}/v23.0/debug_token", params={"input_token": TOKEN, "access_token": TOKEN}, timeout=60)
    d = r.json().get("data", {})
    res("1. Token", bool(d.get("is_valid")),
        f"valid={d.get('is_valid')} type={d.get('type')} app={d.get('application')} ({d.get('app_id')}) "
        f"expires={d.get('expires_at')} scopes={d.get('scopes')} error={d.get('error')}")
    print("API version Meta answered with:", r.headers.get("facebook-api-version"))

    # 2. account + quota
    r = get(UID, fields="id,username,media_count")
    res("2a. Account", "username" in r.json(), show(r))
    r = get(f"{UID}/content_publishing_limit", fields="config,quota_usage")
    res("2b. Publishing quota (posts in the last 24 h / limit)", "data" in r.json(), show(r))

    # 3. image pipeline
    img = "https://raw.githubusercontent.com/Styrio45/repost-bot/main/reports/profile-picture.jpg"
    r = post(f"{UID}/media", image_url=img, caption="diagnostic - never published")
    if "id" in r.json():
        st = wait_status(r.json()["id"], "v23.0", 60)
        res("3. Image container", st.get("status_code") == "FINISHED", json.dumps(st))
    else:
        res("3. Image container", False, show(r))

    # 4. Reel by upload (the bot's method), current and newer API versions
    for v in ("v23.0", "v24.0", "v25.0"):
        for scheme in ("OAuth", "Bearer"):
            ok, det = reel_upload(v, scheme)
            res(f"4. Reel upload {v} {scheme}", ok, det)
            if "container creation refused" in det and "version" in det.lower():
                break

    # 4b. the same upload sent in pieces
    for mb in (4, 1):
        ok, det = chunked_upload("v23.0", mb)
        res(f"4b. Reel upload in {mb} MB pieces", ok, det)

    # 5. Reel by URL (Meta downloads the file itself)
    url = os.environ.get("TEST_VIDEO_URL", "")
    if url:
        r = post(f"{UID}/media", media_type="REELS", video_url=url, caption="diagnostic - never published",
                 share_to_feed="false")
        if "id" in r.json():
            st = wait_status(r.json()["id"], "v23.0")
            res("5. Reel by URL", st.get("status_code") == "FINISHED", f"{url}\nstatus: {json.dumps(st)}")
        else:
            res("5. Reel by URL", False, show(r))

    # 6. Story by upload
    ok, det = reel_upload("v23.0", "OAuth", story=True)
    res("6. Story upload", ok, det)

    print("\n================ SUMMARY ================")
    for name, ok, det in RESULTS:
        print(f"{'OK    ' if ok else 'FAILED'} {name}")


if __name__ == "__main__":
    main()
