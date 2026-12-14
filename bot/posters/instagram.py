"""Post a Reel via the Instagram API with Instagram Login (Business/Creator account).

Flow: create a REELS container with resumable upload -> upload the file ->
wait until processed -> publish.
"""
import os
import subprocess
import time

import requests

GRAPH = "https://graph.instagram.com"
RUPLOAD = "https://rupload.facebook.com/ig-api-upload"


def _is_facebook_token(token: str) -> bool:
    """Instagram-login tokens start with "IG" and use graph.instagram.com.
    Every other token (unified login / Facebook, usually "EA...") uses graph.facebook.com."""
    return not token.strip().startswith("IG")


def _graph(token: str) -> str:
    return "https://graph.facebook.com" if _is_facebook_token(token) else GRAPH


def _token() -> str:
    """Instagram-login tokens last 60 days: refresh each run. System-user tokens never expire."""
    token = os.environ["IG_ACCESS_TOKEN"].strip()
    if _is_facebook_token(token):
        return token
    try:
        r = requests.get(f"{GRAPH}/refresh_access_token",
                         params={"grant_type": "ig_refresh_token", "access_token": token}, timeout=30)
        new = r.json().get("access_token")
        if new and new != token:
            pat = os.environ.get("GH_SECRET_PAT")
            if pat:
                subprocess.run(["gh", "secret", "set", "IG_ACCESS_TOKEN", "--body", new],
                               env=os.environ | {"GH_TOKEN": pat}, check=True, capture_output=True)
                print("[instagram] token refreshed and saved to the IG_ACCESS_TOKEN secret")
            else:
                print("[instagram] token refreshed for this run only; add GH_SECRET_PAT so it is saved "
                      "automatically, or re-run scripts/instagram_auth.py every ~50 days")
            return new
    except Exception as e:
        print(f"[instagram] token refresh skipped: {e}")
    return token


def _check(r: requests.Response) -> dict:
    j = r.json()
    if r.status_code >= 400 or "error" in j:
        raise RuntimeError(f"Instagram API error {r.status_code}: {j}")
    return j


def post(path: str, caption: str, tcfg: dict, publish: bool = True, story: bool = False) -> str:
    """Upload a Reel (or a Story with story=True). publish=False stops right before
    publishing (invisible test / queue): the unpublished container expires after 24 h."""
    global LAST_VARIANT
    LAST_VARIANT = None
    token = _token()
    v = tcfg.get("api_version", "v23.0")
    user = os.environ["IG_USER_ID"]
    auth = {"Authorization": f"Bearer {token}"}

    graph = _graph(token)
    fields = ({"media_type": "STORIES", "upload_type": "resumable"} if story else
              {"media_type": "REELS", "upload_type": "resumable", "caption": caption[:2200],
               "share_to_feed": "true" if tcfg.get("share_to_feed", True) else "false"})
    size = os.path.getsize(path)
    kind = "facebook" if _is_facebook_token(token) else "instagram"
    print(f"[instagram] token kind: {kind} ({token[:4]}...), api host: {graph}, file {size} bytes")
    data = open(path, "rb").read()

    def make_container(flds, ver, tok=None, host=None, uid=None):
        tok, host, uid = tok or token, host or graph, uid or user
        hdr = {"Authorization": f"Bearer {tok}"}
        # A failed upload "burns" its container, so every retry starts with a FRESH container.
        attempts = [("Bearer", {}), ("OAuth", {}), ("Bearer", {}), ("OAuth", {"Content-Type": "application/octet-stream"})]
        last = None
        for n, (scheme, extra) in enumerate(attempts):
            if n:
                time.sleep(10)
            cid = _check(requests.post(f"{host}/{ver}/{uid}/media", headers=hdr, timeout=60, data=flds))["id"]
            r = requests.post(f"{RUPLOAD}/{ver}/{cid}", data=data, timeout=600, headers={
                "Authorization": f"{scheme} {tok}", "offset": "0", "file_size": str(size), **extra})
            if r.status_code < 400:
                if n:
                    print(f"[instagram] upload worked on attempt {n + 1} ('{scheme}' {extra or ''})")
                break
            last = f"{r.status_code} {r.text[:300]}"
            print(f"[instagram] upload attempt {n + 1} ('{scheme}' {extra or ''}) failed: {last}")
        else:
            raise RuntimeError(f"Instagram upload failed after {len(attempts)} attempts: {last}")
        for _ in range(60):  # up to ~5 min of processing
            time.sleep(5)
            st = _check(requests.get(f"{host}/{ver}/{cid}", headers=hdr, timeout=30,
                                     params={"fields": "status_code,status"}))
            if st.get("status_code") == "FINISHED":
                return cid
            if st.get("status_code") in ("ERROR", "EXPIRED"):
                raise RuntimeError(f"Instagram processing failed: {st}")
        raise RuntimeError("Instagram processing timed out")

    def publish_it(cid, ver):
        return requests.post(f"{graph}/{ver}/{user}/media_publish", headers=auth, timeout=60,
                             data={"creation_id": cid})

    def via_public_url(tok=None, host=None, uid=None):
        tok, host, uid = tok or token, host or graph, uid or user
        hdr = {"Authorization": f"Bearer {tok}"}
        url, cleanup = _host_publicly(path)
        if not url:
            raise RuntimeError("no public hosting outside GitHub")
        try:
            flds = ({"media_type": "STORIES", "video_url": url} if story else
                    {"media_type": "REELS", "video_url": url, "caption": caption[:2200],
                     "share_to_feed": "true" if tcfg.get("share_to_feed", True) else "false"})
            cid = _check(requests.post(f"{host}/{v}/{uid}/media", headers=hdr, timeout=60, data=flds))["id"]
            for _ in range(60):
                time.sleep(5)
                st = _check(requests.get(f"{host}/{v}/{cid}", headers=hdr, timeout=30, params={"fields": "status_code,status"}))
                if st.get("status_code") == "FINISHED":
                    break
                if st.get("status_code") in ("ERROR", "EXPIRED"):
                    raise RuntimeError(f"processing failed: {st}")
            return requests.post(f"{host}/{v}/{uid}/media_publish", headers=hdr, timeout=60, data={"creation_id": cid})
        finally:
            try:
                cleanup()
            except Exception:
                pass
    # A second authorization (secret IG_LOGIN_TOKEN): an Instagram-login token ("IGAA...",
    # graph.instagram.com) or a fresh Facebook-login token ("EAA...", graph.facebook.com).
    # Meta refuses every publish made with the main token since 13 Dec, so this one goes first.
    alt = os.environ.get("IG_LOGIN_TOKEN", "").strip()
    if publish and alt:
        try:
            if _is_facebook_token(alt):
                ahost, auid, kind2 = "https://graph.facebook.com", user, "Facebook login"
            else:
                ahost, kind2 = GRAPH, "Instagram login"
                me = _check(requests.get(f"{ahost}/{v}/me", params={"fields": "user_id,username", "access_token": alt}, timeout=30))
                auid = str(me.get("user_id") or me["id"])
            print(f"[instagram] trying the second token ({kind2}, {alt[:4]}...)")
            for how in ("public link", "file upload"):
                try:
                    if how == "public link":
                        r = via_public_url(alt, ahost, auid)
                    else:
                        cid = make_container(fields, v, tok=alt, host=ahost, uid=auid)
                        r = requests.post(f"{ahost}/{v}/{auid}/media_publish", timeout=60,
                                          headers={"Authorization": f"Bearer {alt}"}, data={"creation_id": cid})
                except Exception as e:
                    print(f"[instagram] second token, {how}: failed: {str(e)[:200]}")
                    continue
                if r.status_code < 400:
                    LAST_VARIANT = f"second token ({kind2}), {how}"
                    print(f"[instagram] PUBLISHED with the second token ({kind2}, {how})")
                    return r.json()["id"]
                print(f"[instagram] second token, {how}: refused: {r.text[:200]}")
        except Exception as e:
            print(f"[instagram] second token unusable: {str(e)[:200]}")

    # Since 14 Dec 2026 Meta's file-upload server (rupload) refuses most videos at random
    # ("ProcessingFailedError"), while a container made from a public link always worked in tests.
    # So the public link is tried FIRST; the file upload stays as the fallback.
    if publish and tcfg.get("public_url_first", True):
        try:
            r = via_public_url()
            if r.status_code < 400:
                LAST_VARIANT = "public URL"
                print("[instagram] PUBLISHED via public link")
                return r.json()["id"]
            print(f"[instagram] public-link publish refused: {r.text[:200]}; trying the file upload")
        except Exception as e:
            print(f"[instagram] public-link route failed: {str(e)[:200]}; trying the file upload")

    try:
        container = make_container(fields, v)
    except RuntimeError as e:
        # Since 14 Dec 2026 Meta also refuses the file upload itself ("ProcessingFailedError").
        # A Reel can still be sent another way: Meta downloading the video from a public link.
        if not publish or "ProcessingFailedError" not in str(e):
            raise
        print("[instagram] file upload refused by Meta; trying the other ways to send the video")
        container, r = None, None
        last_error = str(e)
    else:
        if not publish:
            return f"container {container} ready (not published)"
        r = publish_it(container, v)
        if r.status_code < 400 or story or "2207085" not in r.text:
            return _check(r)["id"]
        # The video is ready but Meta refuses the final publish ("Fatal" 2207085, seen since 12 Dec 2026).
        # Try the variants that can get around it, and log which one works.
        print(f"[instagram] publish refused by Meta ({r.text[:160]}); trying publish variants")
        last_error = r.text[:300]
    no_feed = {k: x for k, x in fields.items() if k != "share_to_feed"}
    no_tags = dict(no_feed, caption="\n".join(l for l in caption.splitlines() if not l.strip().startswith("#"))[:2200])
    variants = ([("same video, newer API (v27.0)", lambda: (container, "v27.0"))] if container else []) + [
                ("new container without share_to_feed (v27.0)", lambda: (make_container(no_feed, "v27.0"), "v27.0")),
                ("new container, caption without hashtags (v27.0)", lambda: (make_container(no_tags, "v27.0"), "v27.0"))]
    if story or container is None:      # a fresh file upload would only be refused again
        variants = []
    variants.insert(0, ("public URL (Meta downloads the video itself)", "PUBLICURL"))
    for name, make in variants:
        try:
            if make == "PUBLICURL":
                r = via_public_url()
            else:
                cid, ver = make()
                r = publish_it(cid, ver)
        except Exception as e:
            last_error = f"{name}: {str(e)[:250]}"
            print(f"[instagram] variant '{name}' failed: {str(e)[:200]}")
            continue
        if r.status_code < 400:
            print(f"[instagram] PUBLISHED with variant: {name}")
            LAST_VARIANT = name
            return r.json()["id"]
        last_error = f"{name}: {r.text[:250]}"
        print(f"[instagram] variant '{name}' refused: {r.text[:200]}")
    raise RuntimeError(f"Instagram refused every way of posting (ProcessingFailedError / 2207085); last: {last_error}")


LAST_VARIANT = None


def _host_publicly(path: str):
    """Put the video at a public URL (a GitHub release asset) so Meta can download it itself.
    Returns (url, cleanup) or (None, None) outside GitHub Actions."""
    tok, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not (tok and repo):
        return None, None
    h = {"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"}
    api = f"https://api.github.com/repos/{repo}"
    r = requests.get(f"{api}/releases/tags/video-hosting", headers=h, timeout=30)
    if r.status_code == 404:
        r = requests.post(f"{api}/releases", headers=h, timeout=30, json={
            "tag_name": "video-hosting", "target_commitish": "main", "name": "Temporary video hosting (bot)",
            "body": "Videos are put here for a few minutes so Instagram can download them, then deleted.",
            "prerelease": True})
    rel = r.json()
    name = f"{int(time.time())}_{os.path.basename(path)}"
    up = requests.post(f"https://uploads.github.com/repos/{repo}/releases/{rel['id']}/assets", params={"name": name},
                       headers={**h, "Content-Type": "video/mp4"}, data=open(path, "rb").read(), timeout=600)
    up.raise_for_status()
    asset = up.json()
    return asset["browser_download_url"], lambda: requests.delete(f"{api}/releases/assets/{asset['id']}", headers=h, timeout=30)


def confirm(media_id: str, tcfg: dict) -> str | None:
    """Check the post really is on the account: returns its link, or None."""
    token = _token()
    graph = _graph(token)
    v = tcfg.get("api_version", "v23.0")
    for _ in range(6):
        try:
            r = requests.get(f"{graph}/{v}/{media_id}", timeout=30, headers={"Authorization": f"Bearer {token}"},
                             params={"fields": "permalink,timestamp"})
            if r.status_code < 400 and r.json().get("permalink"):
                return r.json()["permalink"]
        except Exception:
            pass
        time.sleep(10)
    return None


STORY_MAX_SEC = 59


def story_file(path: str) -> str:
    """Stories take max 60 s: keep the most action-packed 59 s of longer clips."""
    from .. import media
    if media.probe(path)["duration"] <= STORY_MAX_SEC:
        return path
    return media.best_segment(path, STORY_MAX_SEC)


def post_story(path: str, tcfg: dict, publish: bool = True) -> str:
    """Also share the clip as a Story (the video itself; the API has no 'share this Reel' sticker)."""
    return post(story_file(path), "", tcfg, publish=publish, story=True)


def container_ok(container_id: str, tcfg: dict) -> bool:
    """True if an upload made earlier (e.g. from the PC) can still be published with the current code."""
    try:
        token = _token()
        r = requests.get(f"{_graph(token)}/{tcfg.get('api_version', 'v23.0')}/{container_id}", timeout=30,
                         headers={"Authorization": f"Bearer {token}"}, params={"fields": "status_code"})
        return r.status_code < 400 and r.json().get("status_code") == "FINISHED"
    except Exception:
        return False


def publish_container(container_id: str, tcfg: dict) -> str:
    """Publish a Reel that was uploaded earlier with publish=False (e.g. from your PC)."""
    token = _token()
    v = tcfg.get("api_version", "v23.0")
    user = os.environ["IG_USER_ID"]
    graph = _graph(token)
    auth = {"Authorization": f"Bearer {token}"}
    st = _check(requests.get(f"{graph}/{v}/{container_id}", headers=auth, timeout=30,
                             params={"fields": "status_code"}))
    if st.get("status_code") != "FINISHED":
        raise RuntimeError(f"queued upload is not publishable any more: {st}")
    return _check(requests.post(f"{graph}/{v}/{user}/media_publish", headers=auth, timeout=60,
                                data={"creation_id": container_id}))["id"]


def recent_captions(limit: int = 20, api_version: str = "v23.0") -> list[str]:
    """Captions of the account's own latest posts (read with the same token)."""
    token, user = os.environ.get("IG_ACCESS_TOKEN"), os.environ.get("IG_USER_ID")
    if not token or not user:
        return []
    r = requests.get(f"{_graph(token.strip())}/{api_version}/{user}/media", timeout=30, params={
        "fields": "caption", "limit": limit, "access_token": token})
    if r.status_code >= 400:
        print(f"[instagram] could not read your recent captions: {r.text[:200]}")
        return []
    return [m["caption"] for m in r.json().get("data", []) if m.get("caption")]
