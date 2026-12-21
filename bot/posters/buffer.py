"""TikTok through Buffer (free plan).

TikTok only lets an app it has audited post publicly. Buffer is one, and its free plan has an
API: the bot gives it each video with a date and Buffer publishes it itself at that time.
Needs the BUFFER_API_KEY secret (publish.buffer.com/settings/api, with posts and assets rights).
Request formats taken from Buffer's official CLI (@bufferapp/cli 3.1.0).
"""
import base64
import os
import re
import time
from datetime import datetime, timezone
from urllib.parse import urljoin

import requests

API = "https://api.buffer.com"
UPLOADS = "https://uploads.buffer.com/uploads"
CHUNK = 8 * 1024 * 1024


def enabled() -> bool:
    return bool(os.environ.get("BUFFER_API_KEY", "").strip())


def _auth() -> dict:
    return {"Authorization": f"Bearer {os.environ['BUFFER_API_KEY'].strip()}"}


def gql(query: str, variables: dict | None = None) -> dict:
    for attempt in range(3):
        r = requests.post(API, headers=_auth(), json={"query": query, "variables": variables or {}}, timeout=60)
        if r.status_code != 429 or attempt == 2:
            break
        time.sleep(min(int(r.headers.get("Retry-After") or 30), 120))
    try:
        j = r.json()
    except ValueError:
        raise RuntimeError(f"Buffer answered HTTP {r.status_code}: {r.text[:300]}")
    if r.status_code >= 400 or j.get("errors"):
        raise RuntimeError(f"Buffer error {r.status_code}: {str(j.get('errors') or j)[:300]}")
    return j["data"]


def channels() -> list[dict]:
    """Every channel the key can use, with its organization id."""
    out = []
    for org in gql("query { account { organizations { id } } }")["account"]["organizations"]:
        data = gql("query Channels($input: ChannelsInput!) { channels(input: $input) "
                   "{ id name displayName service isDisconnected isQueuePaused } }",
                   {"input": {"organizationId": org["id"]}})
        out += [dict(c, organizationId=org["id"]) for c in data["channels"]]
    return out


def _norm(name) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name or "").lower())


def short(name) -> str:
    """Account names end up in a public log: any other account than yours is shortened."""
    name = str(name or "")
    if not name or _norm(name).startswith("astraquantinutum"):
        return name
    return f"{name[:4]}…{name[-2:]}"


def tiktok_channel(wanted: str) -> dict:
    """The TikTok channel of `wanted` (your account): never post on another one by mistake."""
    tiktoks = [c for c in channels() if str(c.get("service")).lower() == "tiktok"]
    if not tiktoks:
        raise RuntimeError("no TikTok channel in Buffer yet (publish.buffer.com/settings/channels)")
    for c in tiktoks:
        if not wanted or _norm(wanted) in (_norm(c.get("name")), _norm(c.get("displayName"))):
            if c.get("isDisconnected"):
                raise RuntimeError("the TikTok channel is disconnected in Buffer: reconnect it")
            return c
    raise RuntimeError(f"Buffer is not connected to @{wanted} but to: "
                       + ", ".join(short(c.get("name")) for c in tiktoks))


def posts(org_id: str, channel_id: str, statuses: list[str], pages: int = 3) -> list[dict]:
    query = ("query Posts($after: String, $first: Int, $input: PostsInput!) "
             "{ posts(after: $after, first: $first, input: $input) "
             "{ edges { node { id status dueAt sentAt externalLink error { message rawError } } } "
             "pageInfo { hasNextPage endCursor } } }")
    out, after = [], None
    for _ in range(pages):
        data = gql(query, {"first": 50, "after": after, "input": {
            "organizationId": org_id, "filter": {"channelIds": [channel_id], "status": statuses}}})["posts"]
        out += [e["node"] for e in data["edges"]]
        if not data["pageInfo"]["hasNextPage"]:
            break
        after = data["pageInfo"]["endCursor"]
    return out


def upload(path: str, org_id: str) -> str:
    """Send the file into Buffer's own storage (tus protocol); returns the asset id."""
    size = os.path.getsize(path)
    meta = ",".join(f"{k} {base64.b64encode(v.encode()).decode()}"
                    for k, v in (("filename", os.path.basename(path)), ("organizationId", org_id)))
    tus = _auth() | {"Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream"}
    with open(path, "rb") as f:
        r = requests.post(UPLOADS, data=f.read(CHUNK), timeout=600,
                          headers=tus | {"Upload-Length": str(size), "Upload-Metadata": meta})
        if r.status_code not in (200, 201):
            raise RuntimeError(f"Buffer upload refused {r.status_code}: {r.text[:300]}")
        location = urljoin(UPLOADS, r.headers.get("Location", ""))
        offset = int(r.headers.get("Upload-Offset") or 0)
        while offset < size:
            f.seek(offset)
            r = requests.patch(location, data=f.read(CHUNK), timeout=600,
                               headers=tus | {"Upload-Offset": str(offset)})
            if r.status_code not in (200, 204):
                raise RuntimeError(f"Buffer upload stopped at {offset}: {r.status_code} {r.text[:300]}")
            offset = int(r.headers["Upload-Offset"])
    try:
        return r.json()["id"]
    except (ValueError, KeyError, TypeError):
        raise RuntimeError(f"Buffer upload finished without a file id: {r.status_code} {r.text[:200]}")


def schedule(channel_id: str, asset_id: str, text: str, due: datetime) -> str:
    """Buffer publishes it itself at `due`, public. Returns the Buffer post id."""
    query = ("mutation CreatePost($input: CreatePostInput!) { createPost(input: $input) { __typename "
             "... on PostActionSuccess { post { id status dueAt } } "
             + " ".join(f"... on {t} {{ message }}" for t in
                        ("InvalidInputError", "LimitReachedError", "NotFoundError",
                         "RestProxyError", "UnauthorizedError", "UnexpectedError"))
             + " } }")
    res = gql(query, {"input": {
        "channelId": channel_id, "text": text, "schedulingType": "automatic", "mode": "customScheduled",
        "dueAt": due.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "assets": [{"video": {"id": asset_id}}]}})["createPost"]
    if res.get("__typename") != "PostActionSuccess":
        raise RuntimeError(f"Buffer refused the post ({res.get('__typename')}): {res.get('message')}")
    return res["post"]["id"]
