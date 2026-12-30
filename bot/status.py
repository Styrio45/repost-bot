"""Live status of every post, for the colour page (docs/status.html).

States: pending (orange), working (orange blinking), confirming (green blinking),
posted (green), retrying (red blinking), failed (red).
Written to data/slots.json on the pc-status branch (no commit noise on main), only on GitHub.
"""
import json
import os
from datetime import datetime, timezone

PATH = "data/slots.json"
BRANCH = "pc-status"


def _remote():
    if not (os.environ.get("GITHUB_TOKEN") and os.environ.get("GITHUB_REPOSITORY")):
        return None
    from .pcsync import Remote
    r = Remote(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"])
    r.ensure_branch(BRANCH)
    return r


def clear(slot) -> None:
    """Forget one entry (a warning that is no longer true). Never raises."""
    try:
        r = _remote()
        if r is None:
            return
        key = slot.isoformat()

        def without(cur: bytes) -> bytes:
            data = json.loads(cur) if cur else {"slots": {}}
            data["slots"].pop(key, None)
            return (json.dumps(data, indent=1, ensure_ascii=False) + "\n").encode()

        cur = r.get(PATH, BRANCH)
        if cur and key in json.loads(cur).get("slots", {}):
            r.put(PATH, without(cur), "status: warning over", merge=without, branch=BRANCH)
    except Exception as e:
        print(f"[status] not updated: {e}")


def update(slot, state: str, title: str = "", creator: str = "", detail: str = "", link: str = "",
           upcoming: list | None = None, head: str = "") -> None:
    """Set the state of one slot (and add today's upcoming slots as pending). Never raises.
    head: the first line of the notification on your phone, when it is not about a publication."""
    try:
        r = _remote()
        if r is None:
            return
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        key = slot.isoformat() if hasattr(slot, "isoformat") else str(slot)

        def merge(cur: bytes) -> bytes:
            data = json.loads(cur) if cur else {"slots": {}}
            slots = data.setdefault("slots", {})
            for u in upcoming or []:
                k = u.isoformat()
                slots.setdefault(k, {"state": "pending", "updated": now})
            e = slots.setdefault(key, {})
            e.update({"state": state, "updated": now})
            for f, v in (("title", title), ("creator", creator), ("detail", detail), ("link", link), ("head", head)):
                if v:
                    e[f] = v
            if state in ("working", "pending") and not detail:
                e.pop("detail", None)
            data["slots"] = dict(sorted(slots.items())[-60:])          # ten days of clips, and the last days
            data["updated"] = now
            return (json.dumps(data, indent=1, ensure_ascii=False) + "\n").encode()

        cur = r.get(PATH, BRANCH)
        r.put(PATH, merge(cur), f"status: {state}", merge=merge, branch=BRANCH)
    except Exception as e:
        print(f"[status] not updated: {e}")
