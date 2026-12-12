"""Links you send from your PC (scripts/clipboard_poster.py).

Your PC writes them to data/manual.json:
- status "posted": already published from your PC (e.g. Astartes II)
- status "queued": uploaded to Instagram but NOT published; the daily run publishes
  it at the next 12:00 / 12:01 slot instead of a searched clip.
Instagram deletes unpublished uploads after 24 h, so a queued item must be used
within that time (the PC only queues for the next day's 2 slots).
"""
import json
from datetime import datetime, timedelta, timezone

from .state import ROOT

MANUAL = ROOT / "data" / "manual.json"
MAX_AGE = timedelta(hours=23, minutes=30)


def load() -> list[dict]:
    if MANUAL.exists():
        return json.loads(MANUAL.read_text()).get("items", [])
    return []


def ready_queue(hist: dict, now: datetime | None = None) -> list[dict]:
    now = now or datetime.now(timezone.utc)
    items = load()
    done = {p["key"] for p in hist["posted"]} | {i["key"] for i in items if i.get("status") == "posted"}
    out = []
    for it in items:
        if it.get("status") != "queued" or it["key"] in done:
            continue
        up = datetime.fromisoformat(it["uploaded_at"])
        if now - up > MAX_AGE:
            continue
        out.append(it)
    return sorted(out, key=lambda it: it["uploaded_at"])


def as_history_entries() -> list[dict]:
    """Everything sent from the PC counts for duplicate and variety checks."""
    return [{"key": it["key"], "url": it.get("url", ""), "title": it.get("title", ""),
             "uploader": it.get("uploader", ""), "hashes": it.get("hashes", []),
             "posted_at": it.get("posted_at") or it.get("uploaded_at")} for it in load()]
