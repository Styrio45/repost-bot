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

API = "https://api.buffer.com/graphql"
UPLOADS = "https://uploads.buffer.com/uploads"
CHUNK = 8 * 1024 * 1024
LEFT: dict = {}         # what Buffer said last: "n" requests left in these 30 days, which end in "seconds"
RIGHTS = re.compile(r"scope|permission|forbidden|unauthori[sz]ed|unauthenticated|token is not valid", re.I)
BAD_KEY = "Buffer refuse la clé : crées-en une nouvelle, avec toutes les permissions"


class Stopped(RuntimeError):
    """Buffer cannot publish until you repair something (these messages are shown in the app).
    step: which of your steps it is about, "key" or "tiktok"."""
    def __init__(self, why: str, step: str = "key"):
        super().__init__(why)
        self.step = step


def enabled() -> bool:
    return bool(os.environ.get("BUFFER_API_KEY", "").strip())


def _auth() -> dict:
    """The key is the long word of the secret: other text pasted with it does not matter."""
    words = re.findall(r"[\w-]{30,}", os.environ["BUFFER_API_KEY"], re.ASCII)
    if not words:
        raise Stopped("il n'y a pas de clé dans BUFFER_API_KEY : colle seulement la clé de Buffer", "given")
    return {"Authorization": f"Bearer {max(words, key=len)}"}


def _send(method, url: str, **options):
    """Buffer says 429 when it wants fewer requests or files a minute, and how long to wait."""
    for attempt in range(3):
        r = method(url, **options)
        if r.status_code != 429 or attempt == 2:
            return r
        wait = str(r.headers.get("Retry-After") or "")
        time.sleep(min(int(wait) if wait.isdigit() else 30, 90))


def gql(query: str, variables: dict | None = None) -> dict:
    r = _send(requests.post, API, headers=_auth(), json={"query": query, "variables": variables or {}}, timeout=60)
    left = re.search(r'"30d";\s*r=(\d+);\s*t=(\d+)', str(r.headers.get("RateLimit") or ""))
    if left:
        LEFT.update(n=int(left.group(1)), seconds=int(left.group(2)))
    try:
        j = r.json()
    except ValueError:                                      # a page of its network: only for a while
        raise RuntimeError(f"Buffer answered HTTP {r.status_code}: {r.text[:300]}")
    if r.status_code >= 400 or j.get("errors"):
        why = f"Buffer error {r.status_code}: {str(j.get('errors') or j)[:300]}"
        if r.status_code in (401, 403) or RIGHTS.search(why):
            print(why)
            raise Stopped(BAD_KEY)
        raise RuntimeError(why)
    return j["data"]


def channels(org: str = "") -> list[dict]:
    """Every channel the key can use, with its organization id. org: only this one (one request less)."""
    out = []
    for one in [org] if org else [o["id"] for o in gql("query { account { organizations { id } } }")["account"]["organizations"]]:
        data = gql("query Channels($input: ChannelsInput!) { channels(input: $input) "
                   "{ id name displayName externalLink service isDisconnected isLocked isQueuePaused } }",
                   {"input": {"organizationId": one}})
        out += [dict(c, organizationId=one) for c in data["channels"]]
    return out


def _norm(name) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name or "").lower())


def short(name) -> str:
    """Account names end up in a public log: any other account than yours is shortened."""
    name = str(name or "")
    if not name or _norm(name).startswith("astraquantinutum"):
        return name
    return f"{name[:4]}…{name[-2:]}"


def tiktok_channel(wanted: str, org: str = "") -> dict:
    """The TikTok channel of `wanted` (your account): never post on another one by mistake.
    org: the organization it was in last time."""
    if org:
        try:
            return _yours(wanted, channels(org))
        except RuntimeError:                                # not there any more, or a problem: the long way says which
            pass
    return _yours(wanted, channels())


def _yours(wanted: str, found: list[dict]) -> dict:
    tiktoks = [c for c in found if str(c.get("service")).lower() == "tiktok"]
    if not tiktoks:
        raise Stopped("TikTok n'est pas encore ajouté dans Buffer", "tiktok")
    for c in tiktoks:
        page = str(c.get("externalLink") or "").split("?")[0].rstrip("/").rsplit("/", 1)[-1]    # tiktok.com/@name
        if not wanted or _norm(wanted) in (_norm(c.get("name")), _norm(c.get("displayName")), _norm(page)):
            if c.get("isDisconnected") or c.get("isLocked"):
                raise Stopped("TikTok est déconnecté dans Buffer : reconnecte-le", "tiktok")
            return c
    raise Stopped("Buffer est relié à @" + ", @".join(short(c.get("name")) for c in tiktoks)
                  + f" et pas à @{wanted}", "tiktok")


POSTS = ("posts(after: $after, first: $first, input: $input) "
         "{ edges { node { id status text dueAt sentAt externalLink error { message rawError } } } "
         "pageInfo { hasNextPage endCursor } }")
COMMENTS = ("engagementInboxByChannelIds(after: $next, first: 100, input: $inbox) "
            "{ edges { node { id isOwnEngagement parentId publicUrl publishedAt text author { username } } } "
            "pageInfo { hasNextPage endCursor } }")


def _posts(org_id: str, channel_id: str, since: datetime, after: str | None = None) -> dict:
    return {"first": 50, "after": after, "input": {
        "organizationId": org_id, "sort": [{"field": "dueAt", "direction": "desc"}],
        "filter": {"channelIds": [channel_id], "status": ["scheduled", "sending", "sent", "error"],
                   "dueAt": {"start": _time(since)}}}}


def _inbox(org_id: str, channel_id: str, since: datetime, after: str | None = None) -> dict:
    return {"next": after, "inbox": {"organizationId": org_id, "channelIds": [channel_id], "engagementType": "comment",
                                     "filters": {"publishedAt": {"from": _time(since)}}}}


def _pages(ask, data: dict | None, pages: int) -> list[dict]:
    """Every node, from page to page. data: the first page, if it is already there."""
    out = []
    for n in range(pages):
        data = data or ask(None)
        out += [e["node"] for e in data["edges"]]
        if not data["pageInfo"]["hasNextPage"] or n + 1 == pages:
            break
        data = ask(data["pageInfo"]["endCursor"])
    return out


def posts(org_id: str, channel_id: str, since: datetime, pages: int = 3, first: dict | None = None) -> list[dict]:
    """The channel's posts due after `since`: waiting, sent or refused."""
    query = f"query Posts($after: String, $first: Int, $input: PostsInput!) {{ {POSTS} }}"
    return _pages(lambda after: gql(query, _posts(org_id, channel_id, since, after))["posts"], first, pages)


def comments(org_id: str, channel_id: str, since: datetime, pages: int = 5, first: dict | None = None) -> list[dict]:
    """The comments under the videos that Buffer published, newest first, those that TikTok hides too."""
    query = f"query Comments($next: String, $inbox: EngagementInboxByChannelIdsInput!) {{ {COMMENTS} }}"
    return _pages(lambda after: gql(query, _inbox(org_id, channel_id, since, after))["engagementInboxByChannelIds"], first, pages)


def look(org_id: str, channel_id: str, posts_since: datetime, comments_since: datetime | None) -> tuple[list, list | None]:
    """Posts and comments in one request. No comments (None) if Buffer does not give them: publishing goes on."""
    data, said = {}, None
    if comments_since:
        try:
            data = gql(f"query Look($after: String, $first: Int, $input: PostsInput!, $next: String, $inbox: "
                       f"EngagementInboxByChannelIdsInput!) {{ {POSTS} {COMMENTS} }}",
                       _posts(org_id, channel_id, posts_since) | _inbox(org_id, channel_id, comments_since))
            said = comments(org_id, channel_id, comments_since, first=data["engagementInboxByChannelIds"])
        except Exception as e:
            print(f"::warning::comments not read: {str(e)[:200]}")
    return posts(org_id, channel_id, posts_since, first=data.get("posts")), said


def _time(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def upload(path: str, org_id: str) -> str:
    """Send the file into Buffer's own storage (tus protocol); returns the asset id."""
    size = os.path.getsize(path)
    meta = ",".join(f"{k} {base64.b64encode(v.encode()).decode()}"
                    for k, v in (("filename", os.path.basename(path)), ("organizationId", org_id)))
    tus = _auth() | {"Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream"}
    with open(path, "rb") as f:
        r = _send(requests.post, UPLOADS, data=f.read(CHUNK), timeout=600,
                  headers=tus | {"Upload-Length": str(size), "Upload-Metadata": meta})
        if r.status_code not in (200, 201):
            why = f"Buffer upload refused {r.status_code}: {r.text[:300]}"
            if r.status_code == 401 or RIGHTS.search(why + str(r.headers.get("WWW-Authenticate"))):
                print(why)
                raise Stopped(BAD_KEY)
            raise RuntimeError(why)
        location = urljoin(UPLOADS, r.headers.get("Location", ""))
        offset = int(r.headers.get("Upload-Offset") or 0)
        while offset < size:
            f.seek(offset)
            r = _send(requests.patch, location, data=f.read(CHUNK), timeout=600,
                      headers=tus | {"Upload-Offset": str(offset)})
            if r.status_code not in (200, 204):
                raise RuntimeError(f"Buffer upload stopped at {offset}: {r.status_code} {r.text[:300]}")
            offset = int(r.headers["Upload-Offset"])
    try:
        return r.json()["id"]
    except (ValueError, KeyError, TypeError):
        raise RuntimeError(f"Buffer upload finished without a file id: {r.status_code} {r.text[:200]}")


def delete(post_id: str) -> None:
    """Takes back a post that has not gone out yet."""
    res = gql("mutation DeletePost($input: DeletePostInput!) { deletePost(input: $input) { __typename "
              "... on DeletePostSuccess { id } ... on VoidMutationError { message } } }",
              {"input": {"id": post_id}})["deletePost"]
    if res.get("__typename") != "DeletePostSuccess":
        raise RuntimeError(f"Buffer kept the post: {res.get('message')}")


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
        "dueAt": _time(due),
        "assets": [{"video": {"id": asset_id}}]}})["createPost"]
    if res.get("__typename") == "UnauthorizedError":
        print(f"Buffer refused the post: {res.get('message')}")
        raise Stopped(BAD_KEY)
    if res.get("__typename") != "PostActionSuccess":
        raise RuntimeError(f"Buffer refused the post ({res.get('__typename')}): {res.get('message')}")
    return res["post"]["id"]
