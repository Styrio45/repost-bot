"""Snapchat: your accounts, published by our own tool (bot/posters/snapchat.py).

    python -m bot.snap check      are the keys right, are the accounts still linked? (ticks your steps)
    python -m bot.snap link       answers your issue: links the account whose code docs/snapchat.html
                                  just sent, checks the keys ("Vérifier" in the app), notes that a creator
                                  said yes ("Il a dit oui") or that you posted a video yourself ("Je l'ai postée")
    python -m bot.snap publish    gives Snapchat the next videos, and looks at what became of the others

The accounts are in config.yaml: a new one is one more line. docs/data/snap.json is what the app
shows: the steps that are done, and each account with the videos that were used ("items"). They come
from docs/data/snapstock.json (bot/snapstock.py), get a time there ("ready"), are "given" once Snapchat
has them (they go out by themselves at their time), then "live" or "refused". "posted": by you.
"hand": Snapchat has not opened this account to our tool, so the app on your phone tells you when it is
time and opens Snapchat with the video; whether you publish it or not, it is never used again.
Their "creator" must have said yes ("" for a video of your own): Snapchat's terms ask for it.
"""
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import variety
from .posters import snapchat
from .posters.snapchat import Refused, Stopped, Unsure
from .state import ROOT, load_config
from .storage import fetch

FILE = ROOT / "docs" / "data" / "snap.json"
STOCK = FILE.with_name("snapstock.json")
WORK = ROOT / "work"
APART = timedelta(minutes=45)           # between two videos of an account, when one is late
SETTLED = timedelta(minutes=30)         # after its time, a video must be on the profile
KEEP = timedelta(days=30)               # how long the app shows what was published
LATE = timedelta(days=2)                # how long a video you publish yourself stays on your phone after its time


def load(cfg: dict) -> dict:
    d = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
    known = {a["id"]: a for a in d.get("accounts", [])}
    d["accounts"] = [{"name": "", "linked": False, "items": [], **known.get(a["id"], {}), **a}
                     for a in cfg["snapchat"]["accounts"]]
    for a in d["accounts"]:
        if "creators" in a:                                 # nobody from the blacklist (bot/leftout.py), even if they had said yes
            a["creators"] = [c for c in a["creators"] if not variety.left_out(cfg, c["name"])]
    d.setdefault("setup", {})
    return d


def save(d: dict) -> None:
    old = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
    if {**old, "updated": ""} == {**d, "updated": ""}:
        return                                              # nothing new: no commit, no new page
    d["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    FILE.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def stock() -> dict[str, list[dict]]:
    """The videos that are ready, for each account (bot/snapstock.py)."""
    return json.loads(STOCK.read_text(encoding="utf-8"))["accounts"] if STOCK.exists() else {}


def when(text: str) -> datetime:
    return datetime.fromisoformat(text)


def stopped(d: dict, e: Stopped, a: dict | None = None) -> None:
    """Tells you, in the app, which step is to do again."""
    print(f"::warning::Snapchat{' ' + a['id'] if a else ''}: {e}")
    if e.step == "given" and not os.environ.get("SNAP_KEYS") and not d["setup"].get("given"):
        return                                              # you have not come to this step yet: nothing is wrong
    if e.step == "linked" and a:
        a.update(linked=False, problem=str(e))
    else:
        d["setup"].update({e.step: False, "problem": e.step})
        d["stopped"] = str(e)


def describe_account(a: dict, me: dict) -> None:
    a.update(name=me.get("snap_user_name") or a["name"], linked=True)
    if str(me.get("subscriber_count") or "").isdigit():
        a["followers"] = int(me["subscriber_count"])
    a.pop("problem", None)


def check(d: dict) -> None:
    d["setup"].pop("problem", None)
    d.pop("stopped", None)
    d["client_id"] = snapchat.keys()[0]                     # public: it is in the link you tap to link an account
    snapchat.test_keys()
    d["setup"].update(pro=True, app=True, given=True)
    for a in d["accounts"]:
        if a["linked"]:
            try:
                describe_account(a, snapchat.Account(a["id"]).who())
            except Stopped as e:
                stopped(d, e, a)


def link(d: dict, title: str, body: str) -> str:
    """Turns the code of an account into its access. Returns what to tell you."""
    a = next((a for a in d["accounts"] if re.search(rf":\s*{re.escape(a['id'])}\s*$", title)), None)
    code = re.search(r"```\s*(\S+)\s*```", body)
    if not a or not code:
        raise Refused("lien", "il manque le compte ou le code : recommence avec le bouton « Relier » de l'application")
    try:
        j = snapchat.login(grant_type="authorization_code", code=code.group(1), redirect_uri=snapchat.PAGE)
    except Refused as e:
        print(f"code refused: {e}")
        raise Refused("lien", "ce code ne marche plus (il ne dure que quelques minutes) : appuie de nouveau sur « Relier »")
    acc = snapchat.Account(a["id"], access=j["access_token"])
    me = acc.who()
    name = str(me.get("snap_user_name") or "")
    if a["name"] and name and a["name"].lower().lstrip("@") != name.lower():
        raise Refused("lien", f"Snapchat est ouvert sur @{name}, et pas sur @{a['name'].lstrip('@')} : change de compte sur "
                              "accounts.snapchat.com, puis appuie de nouveau sur « Relier »")
    if any(known.get("profile") == acc.profile for ident, known in snapchat.tokens().items() if ident != a["id"]):
        raise Refused("lien", f"@{name} est déjà relié : change de compte sur accounts.snapchat.com, puis recommence")
    snapchat.remember(a["id"], token=j["refresh_token"], profile=acc.profile)
    describe_account(a, me)
    d["setup"].update(pro=True, app=True, given=True, asked=True, approved=True)
    d["setup"].pop("problem", None)
    d.pop("stopped", None)
    return f"@{a['name']} est relié ✅ Le bot peut publier dessus."


def agree(cfg: dict, d: dict, ident: str, name: str) -> str:
    """A creator told you yes: their videos may go out on this account."""
    a = next((a for a in d["accounts"] if a["id"] == ident), None)
    if not a:
        raise Refused("lien", "ce compte n'existe pas : recommence avec le bouton de l'application")
    if variety.left_out(cfg, name):
        raise Refused("lien", "cet accord ne peut pas être noté, demande à Claude pourquoi")      # (this answer is public)
    known = a.setdefault("creators", [])
    c = next((c for c in known if c["name"].lower() == name.lower()), None)
    if not c:
        known.append(c := {"name": name, "link": f"https://www.tiktok.com/@{name}"})
    c["state"] = "yes"
    return f"C'est noté ✅ @{c['name']} est d'accord pour {a['title']}. Garde sa réponse dans tes messages TikTok."


def posted(d: dict, ident: str, video: str) -> str:
    """You published a video of the stock yourself: the bot never will."""
    a = next((a for a in d["accounts"] if a["id"] == ident), {"items": []})
    known = next((i for i in a["items"] if i["id"] == video), None)
    i = known or next((i for i in stock().get(ident, []) if i["id"] == video), None)
    if not a.get("id") or not i:
        raise Refused("lien", "cette vidéo n'attend plus")
    if not known:
        a["items"].append(i := dict(i))
    if not known or known["state"] == "hand":
        i.update(state="posted", at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    return f"C'est noté ✅ « {i['title']} » ne sera pas publiée une deuxième fois sur {a['title']}."


def allowed(a: dict, i: dict) -> bool:
    """Is this video yours, or did its creator say yes?"""
    who = i.get("creator", "?").lower()
    return not who or any(c["name"].lower() == who and c.get("state") == "yes" for c in a.get("creators", []))


def _words(text) -> str:
    """A description without its hashtags, which Snapchat keeps apart."""
    return " ".join(re.sub(r"#\S+", " ", str(text or "")).lower().split())


def follow(acc, a: dict, now: datetime) -> None:
    """What became of the videos Snapchat has."""
    due = [i for i in a["items"] if i["state"] == "given" and when(i["at"]) <= now]
    here = acc.spotlights() if any(not i.get("spotlight") for i in due) else []
    for i in due:
        late = now - when(i["at"])
        if not i.get("spotlight"):                          # we never got its number: is it there?
            x = next((x for x in here if _words(x.get("title") or x.get("caption")) == _words(i["caption"])
                      and when(x["created_at"]) > when(i["at"]) - SETTLED), None)
            if not x:
                if late > SETTLED:
                    print(f"{a['id']}: {i['id']} never arrived, to give again")
                    i["state"] = "ready"
                continue
            i["spotlight"] = x["id"]
        try:
            x = acc.spotlight(i["spotlight"])
        except Refused as e:                                # you deleted it, for example
            x = {"status": f"unknown ({e})"}
            if late > SETTLED:
                i.update(state="refused", why="introuvable sur le profil")
        if x.get("status") == "LIVE":
            i.update(state="live", link=f"https://www.snapchat.com/spotlight/{i['spotlight']}")
            i.pop("why", None)
        elif x.get("status") == "REJECTED":
            i.update(state="refused", why="refusée par Snapchat")
        elif x.get("status") == "SUBMITTED" and late > SETTLED:
            i["why"] = "encore en vérification chez Snapchat"
        print(f"{a['id']}: {i['id']} {x.get('status')}")
    numbers = acc.numbers() if any(i["state"] == "live" for i in a["items"]) else {}
    for i in a["items"]:
        i.update(numbers.get(i.get("spotlight"), {}))
    here = {i["id"] for i in stock().get(a["id"], [])}      # still in the list: never to be used again
    a["items"] = [i for i in a["items"] if i["state"] in ("ready", "given") or i["id"] in here or now - when(i["at"]) < KEEP]


def moment(a: dict, i: dict, now: datetime) -> datetime:
    """Its time, or once that has passed the next moment far enough from every other video."""
    at = when(i["at"])
    if at > now:
        return at
    at = now
    for x in sorted(when(j["at"]) for j in a["items"] if j is not i):
        if abs(x - at) < APART:
            at = x + APART
    return at


def following(a: dict) -> dict | None:
    """The next video: two reposts, then a quiz, and quizzes alone while no creator said yes."""
    used = {i["id"] for i in a["items"]}
    wait = [i for i in stock().get(a["id"], []) if i["id"] not in used and allowed(a, i)]
    before = [i.get("creator", "").lower() for i in sorted(a["items"], key=lambda i: when(i["at"]))]
    ours, theirs = [i for i in wait if not i["creator"]], [i for i in wait if i["creator"]]
    if ours and (not theirs or len(before) > 1 and all(before[-2:])):
        return ours[0]
    return next((i for i in theirs if i["creator"].lower() not in before[-3:]), next(iter(theirs), None))


def plan(cfg: dict, a: dict, now: datetime, state: str = "ready") -> None:
    """Gives a video to every coming posting time that has none."""
    tz, times = ZoneInfo(cfg["timezone"]), cfg["snapchat"].get("times", [])
    today, until = now.astimezone(tz).date(), now + timedelta(hours=cfg["snapchat"]["ahead_hours"])
    for day in (today, today + timedelta(days=1)):
        for t in times:
            at = datetime.combine(day, datetime.strptime(t, "%H:%M").time(), tz)
            taken = [when(i["at"]).astimezone(tz) for i in a["items"]]
            if not now + timedelta(minutes=5) < at <= until or any(abs(x - at) < APART for x in taken) \
                    or sum(x.date() == day for x in taken) >= len(times):       # three a day at most, yours included
                continue
            if i := following(a):
                a["items"].append({**i, "state": state, "at": at.isoformat(), "ts": int(at.timestamp())})


def by_hand(cfg: dict, a: dict, now: datetime) -> None:
    """The videos you publish yourself from your phone, as long as this account is not linked."""
    here = {i["id"] for i in stock().get(a["id"], [])}      # still in the list: never to be used again
    a["items"] = [i for i in a["items"] if i["state"] != "hand" or i["id"] in here or now - when(i["at"]) < LATE]
    if cfg["snapchat"].get("by_hand") and a["name"] and not a["linked"]:
        plan(cfg, a, now, "hand")


def give(cfg: dict, d: dict, acc, a: dict, now: datetime) -> None:
    """Snapchat gets each video a day ahead: a late or missed run changes nothing."""
    until, tz = now + timedelta(hours=cfg["snapchat"]["ahead_hours"]), ZoneInfo(cfg["timezone"])
    for i in sorted((i for i in a["items"] if i["state"] == "ready" and allowed(a, i)), key=lambda i: when(i["at"])):
        at = moment(a, i, now)
        if at > until:
            break
        try:
            media = acc.upload(fetch(i, WORK))
            later = at if at > datetime.now(timezone.utc) + timedelta(minutes=2) else None
            i["spotlight"] = acc.publish(media, i["caption"], later, cfg["snapchat"]["locale"])
        except Unsure as e:                                 # perhaps taken: looked for after its time, never sent twice
            print(f"{a['id']}: {i['id']}: {e}")
            i["spotlight"] = ""
        except Refused as e:
            print(f"::warning::{a['id']}: {i['id']} refused: {e}")
            i.update(state="refused", why=str(e)[:200])
            save(d)
            continue
        i.update(state="given", at=at.astimezone(tz).isoformat(timespec="seconds"))
        save(d)                                             # an interrupted run knows what Snapchat has
        print(f"{a['id']}: goes out by itself {at.astimezone(tz):%d/%m %H:%M}: {i['id']}")


def publish(cfg: dict, d: dict, now: datetime) -> None:
    for a in d["accounts"]:
        by_hand(cfg, a, now)
    if not any(a["linked"] for a in d["accounts"]):
        return
    d["setup"].pop("problem", None)
    d.pop("stopped", None)
    for a in d["accounts"]:
        if not a["linked"]:
            continue
        try:
            acc = snapchat.Account(a["id"])
            follow(acc, a, now)
            plan(cfg, a, now)
            give(cfg, d, acc, a, now)
        except Stopped as e:
            stopped(d, e, a)
        except Exception as e:                              # the other accounts go on
            print(f"::warning::Snapchat {a['id']}: {type(e).__name__}: {str(e)[:300]}")
        save(d)


def main(what: str) -> tuple[str, bool]:
    """Returns what to tell you, and whether it went well."""
    cfg = load_config()
    d, said, ok = load(cfg), "", True
    try:
        title = os.environ.get("TITLE", "")
        if what == "check":
            check(d)
        elif what == "link" and re.search(r":\s*clés\s*$", title):
            check(d)
            said = "Les deux clés sont bonnes ✅ Reviens dans l'application dans une minute : l'étape sera cochée."
        elif what == "link" and (yes := re.search(r":\s*accord ([a-z][a-z0-9-]*) @?([\w.]{2,24})\s*$", title)):
            said = agree(cfg, d, *yes.groups())
        elif what == "link" and (done := re.search(r":\s*postée ([a-z][a-z0-9-]*) ([\w-]{2,60})\s*$", title)):
            said = posted(d, *done.groups())
        elif what == "link":
            said = link(d, title, os.environ.get("BODY", ""))
        else:
            publish(cfg, d, datetime.now(timezone.utc))
    except Stopped as e:
        stopped(d, e)
        said = f"Pas encore : {e}."
    except Refused as e:
        said = f"Pas encore : {str(e).split(': ', 1)[-1]}."
    except Exception as e:
        print(f"::error::Snapchat: {type(e).__name__}: {str(e)[:300]}")
        said, ok = "Snapchat n'a pas répondu : réessaie dans quelques minutes.", False
    save(d)
    return said, ok


if __name__ == "__main__":
    said, ok = main(sys.argv[1] if len(sys.argv) > 1 else "check")
    print(said)
    if answer := os.environ.get("ANSWER"):                  # the workflow posts it under your issue
        with open(answer, "w", encoding="utf-8") as f:
            f.write(re.sub(r"@[\w.]+", r"`\g<0>`", said))   # a bare @name would write to whoever has it on GitHub
    sys.exit(0 if ok else 1)
