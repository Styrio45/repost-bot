"""Post history, stored in data/history.json and committed back to the repo."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HISTORY = ROOT / "data" / "history.json"
CONFIG = ROOT / "config.yaml"


def load_config() -> dict:
    import yaml
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))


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
