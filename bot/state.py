"""Post history, stored in data/history.json and committed back to the repo."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HISTORY = ROOT / "data" / "history.json"
COMMENTS = ROOT / "data" / "comments.json"
LEFT_OUT = ROOT / "data" / "left_out.json"
CONFIG = ROOT / "config.yaml"


def load_config() -> dict:
    """config.yaml, and in "left_out" the prints of everybody on the blacklist (bot/leftout.py). It stands in two
    files: if one is damaged, the other one still counts."""
    import yaml
    out = set()
    for file, theirs in ((COMMENTS, lambda c: c.get("out", {})), (LEFT_OUT, lambda c: [x for p, w in c["who"].items() for x in (p, *w["same"])])):
        try:
            out |= set(theirs(json.loads(file.read_text(encoding="utf-8"))))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):       # nothing yet, or damaged: no reason to stop
            pass
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8")) | {"left_out": out}


def load_history() -> dict:
    if HISTORY.exists():
        h = json.loads(HISTORY.read_text(encoding="utf-8"))
    else:
        h = {}
    h.setdefault("campaign_start", None)
    h.setdefault("posted", [])        # clips actually posted
    h.setdefault("rejected", {})      # source key -> reason (never re-checked)
    h.setdefault("post_days", [])     # dates (Paris) when the daily run finished
    h.setdefault("checkpoints_done", [])
    return h


def save_history(h: dict) -> None:
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    tmp = HISTORY.with_suffix(".tmp")
    tmp.write_text(json.dumps(h, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(HISTORY)


def seen_keys(h: dict) -> set:
    return {p["key"] for p in h["posted"]} | set(h["rejected"])
