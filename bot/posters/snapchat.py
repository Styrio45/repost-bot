"""Snapchat through our own tool: Snap's official Public Profile API, free, without a middleman.

Each account is linked once, on Snapchat's own login page (docs/snapchat.html). Then the bot gives
Snapchat its videos with a date, and Snapchat publishes them itself on Spotlight at that minute.
Snap first has to open this API to our app. Needs the SNAP_KEYS secret: the app's client ID and
its client secret, one under the other.
Formats: https://developers.snap.com/marketing-api/Public-Profile-API/ProfileAssetManagement
"""
import base64
import json
import os
import re
import time
from datetime import datetime, timezone

import requests
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from .. import vault
from ..state import ROOT

LOGIN = "https://accounts.snapchat.com/login/oauth2/access_token"
API = "https://businessapi.snapchat.com"
PAGE = "https://styrio45.github.io/repost-bot/snapchat.html"    # the redirect URI of our app
STATE = ROOT / "data" / "snap_state.enc"                        # the token of each account
PART = 30 * 1024 * 1024                                         # they take at most 32 MB at a time
DESCRIPTION = 160
CUT = "Snapchat a coupé l'accès à ce compte : relie-le de nouveau"
CLIENT_ID = re.compile(r"\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b", re.I)


class Stopped(RuntimeError):
    """Nothing goes out until somebody does something (these messages are shown in the app).
    step: which step it is about, "given" (our keys), "approved" (Snap) or "linked" (this account)."""
    def __init__(self, why: str, step: str):
        super().__init__(why)
        self.step = step


class Refused(RuntimeError):
    """Snapchat said no to this request."""
    def __init__(self, code: str, why: str):
        super().__init__(f"{code}: {why}" if why else code)
        self.code = code


class Unsure(RuntimeError):
    """No answer to a request that may have worked: it must not simply be sent again."""


def keys() -> tuple[str, str]:
    """The client ID and the client secret: other text pasted with them does not matter."""
    text = os.environ.get("SNAP_KEYS", "")
    app = CLIENT_ID.search(text)
    words = [w for w in re.findall(r"[\w+/=.~-]{16,}", text.replace(app.group(), " "), re.ASCII)
             if "github.io" not in w and "snapchat.com" not in w] if app else []
    if not words:
        raise Stopped("il faut l'identifiant client et la clé secrète dans SNAP_KEYS, l'un sous l'autre", "given")
    return app.group(), max(words, key=len)


def login(**form) -> dict:
    """A new access token (one hour), for the code of an account or for its refresh token."""
    app, secret = keys()
    r = requests.post(LOGIN, data={"client_id": app, "client_secret": secret, **form}, timeout=60)
    try:
        j = r.json()
    except ValueError:                                          # a page of its network: only for a while
        raise RuntimeError(f"Snapchat's login answered HTTP {r.status_code}")
    if r.status_code < 400 and j.get("access_token"):
        return j
    why = str(j.get("error") or r.status_code)
    if why in ("invalid_client", "unauthorized_client"):
        raise Stopped("Snapchat refuse nos clés : recopie l'identifiant client et la clé secrète dans SNAP_KEYS", "given")
    raise Refused(why, str(j.get("error_description") or "")[:200])


def test_keys() -> None:
    """Raises Stopped if Snapchat does not know our keys: with a token that cannot be right, it
    complains about the token when they are good and about the client when they are not."""
    try:
        login(grant_type="refresh_token", refresh_token="check")
    except Refused as e:
        print(f"our keys: accepted ({e.code})")


def tokens() -> dict:
    return json.loads(vault.load(STATE, keys()[1]) or "{}")


def remember(account: str, **what) -> None:
    known = tokens()
    known[account] = {**known.get(account, {}), **what}
    vault.save(STATE, keys()[1], json.dumps(known))


def _size(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2                   # an emoji counts for two


def describe(title: str, creator: str, tags: list[str], limit: int = DESCRIPTION) -> str:
    """The title, who made the video, then as many hashtags as Snapchat's 160 characters allow."""
    title, credit = " ".join(title.split()), f"(via @{creator.lstrip('@')})" if creator else ""
    while title and _size(f"{title} {credit}") > limit:
        title = title[:-2].rstrip(" ,.;:…") + "…" if len(title) > 2 else ""
    text = f"{title} {credit}".strip()
    for tag in dict.fromkeys("#" + t.lstrip("#").lower() for t in tags if t.strip("# ")):
        if _size(f"{text} {tag}") <= limit:
            text = f"{text} {tag}".strip()
    return text


def _parts(path: str, key: bytes, iv: bytes):
    """The video encrypted like `openssl enc -aes-256-cbc -nosalt`, in parts Snapchat takes."""
    cipher, pad = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor(), padding.PKCS7(128).padder()
    with open(path, "rb") as f:
        part = f.read(PART)
        while part:
            after = f.read(PART)
            yield cipher.update(pad.update(part) + (b"" if after else pad.finalize()))
            part = after


class Account:
    """One of your accounts, already linked. id: its name in config.yaml ("anime")."""

    def __init__(self, ident: str, access: str = ""):
        self.id, self._access, self._until = ident, access, time.monotonic() + 3000
        self.profile = "" if access else tokens().get(ident, {}).get("profile", "")

    def _token(self) -> str:
        if not self._access or time.monotonic() > self._until:
            old = tokens().get(self.id, {}).get("token")
            if not old:
                raise Stopped("ce compte n'est pas encore relié", "linked")
            try:
                j = login(grant_type="refresh_token", refresh_token=old)
            except Refused as e:                                # you removed our app in Snapchat, or it expired
                print(f"{self.id}: {e}")
                raise Stopped(CUT, "linked")
            if j.get("refresh_token", old) != old:
                remember(self.id, token=j["refresh_token"])
            self._access, self._until = j["access_token"], time.monotonic() + int(j.get("expires_in") or 3600) - 300
        return self._access

    def call(self, method: str, path: str, once: bool = False, **options) -> dict:
        """once: a request that publishes. When its answer is lost it is never sent a second time."""
        for attempt in range(4):
            last = attempt == 3
            try:
                r = requests.request(method, f"{API}/{path.lstrip('/')}", timeout=300,
                                     headers={"Authorization": f"Bearer {self._token()}"}, **options)
            except requests.RequestException as e:
                if once:
                    raise Unsure(f"no answer: {type(e).__name__}")
                if last:
                    raise
                time.sleep(5 * (attempt + 1))
                continue
            if r.status_code == 401 and not last:               # the hour of this token is over
                self._access = ""
            elif r.status_code == 429 and not last:
                wait = str(r.headers.get("Retry-After") or "")
                time.sleep(min(int(wait) if wait.isdigit() else 20, 90))
            elif r.status_code >= 500 and once:
                raise Unsure(f"HTTP {r.status_code}")
            elif r.status_code >= 500 and not last:
                time.sleep(5 * (attempt + 1))
            else:
                break
        try:
            j = r.json()
        except ValueError:
            j = {}
        if r.status_code < 400 and str(j.get("request_status") or "SUCCESS").upper() != "ERROR":
            return j
        code = str(j.get("error_code") or f"HTTP {r.status_code}")
        if r.status_code >= 500 or r.status_code == 429:        # not about this video: the next run tries again
            raise RuntimeError(f"Snapchat answered {code}")
        if r.status_code == 401:
            raise Stopped(CUT, "linked")
        if r.status_code == 403 or code == "AUTHORIZATION_PERMISSION_DENIED":
            print(f"{self.id}: {code} {str(j.get('debug_message') or '')[:200]}")
            raise Stopped("Snapchat n'a pas ouvert l'accès à notre outil", "approved")
        raise Refused(code, str(j.get("display_message") or j.get("debug_message") or "")[:200])

    def who(self) -> dict:
        """This account's public profile: id, snap_user_name, display_name, subscriber_count…"""
        me = self.call("GET", "v1/public_profiles/my_profile")["public_profile"]
        self.profile = me["id"]
        try:
            more = self.call("GET", f"public/v1/public_profiles/{self.profile}")["public_profiles"][0]["public_profile"]
        except (Refused, Stopped, LookupError, RuntimeError):   # only the number of subscribers
            more = {}
        return {**more, **me}

    def upload(self, path: str) -> str:
        """Puts a video in this account's storage, where it can be used for a day. Returns its number."""
        key, iv, name = os.urandom(32), os.urandom(16), os.path.basename(path)
        j = self.call("POST", f"v1/public_profiles/{self.profile}/media", json={
            "type": "VIDEO", "name": name, "key": base64.b64encode(key).decode(), "iv": base64.b64encode(iv).decode()})
        for n, part in enumerate(_parts(path, key, iv), 1):
            self.call("POST", j["add_path"], data={"action": "ADD", "part_number": str(n)}, files={"file": (name, part)})
        self.call("POST", j["finalize_path"], files={"action": (None, "FINALIZE")})
        return j["media_id"]

    def publish(self, media: str, text: str, at: datetime | None = None, locale: str = "en_US") -> str:
        """The video goes out on Spotlight now, or by itself at `at` (30 days ahead at most). Returns its
        id, or "" if Snapchat took it without giving one."""
        body = {"media_id": media, "description": text, "locale": locale}
        if at:
            body["go_live_timestamp"] = at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return self.call("POST", f"v1/public_profiles/{self.profile}/spotlights", once=True, json=body).get("spotlight_id") or ""

    def spotlight(self, ident: str) -> dict:
        """status: SUBMITTED (being checked by Snapchat), LIVE or REJECTED."""
        return self.call("GET", f"v1/public_profiles/{self.profile}/spotlights/{ident}")["spotlights"][0].get("spotlight") or {}

    def _pages(self, path: str, name: str, most: int, **params):
        for _ in range(most):
            j = self.call("GET", f"v1/public_profiles/{self.profile}/{path}", params=params)
            yield from j.get(name) or []
            params["cursor"] = (j.get("paging") or {}).get("next_page_id")
            if not params["cursor"]:
                return

    def spotlights(self, pages: int = 1) -> list[dict]:
        """What is on the profile, newest first: title, hashtags, duration, created_at…"""
        return [x["spotlight"] for x in self._pages("spotlights", "spotlights", pages, limit=50) if x.get("spotlight")]

    def numbers(self, pages: int = 5) -> dict[str, dict]:
        """The numbers of every Spotlight since it came out: {id: {"views": 1200, "shares": 3, …}}."""
        names = {"SPOTLIGHT_VIEWS": "views", "SPOTLIGHT_SHARES": "shares", "SPOTLIGHT_FAVORITES": "favorites"}
        out = {}
        for x in self._pages("stats", "assets", pages, assetType="SPOTLIGHT", fields=",".join(names), limit=200):
            fields = [f for t in x.get("timeseries") or [] for f in t.get("fields") or []]
            out[x.get("asset_id")] = {names[f["field"]["field_name"]]: int(float(f["stats"][0]["value"]))
                                      for f in fields if f["field"]["field_name"] in names and f.get("stats")}
        return out
