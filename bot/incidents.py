"""Problem -> diagnosis -> resolution -> recorded (data/incidents.json, reports/incidents.md).

Every error the bot meets is matched against what it already knows. A known problem is handled
by its known fix (coded in the bot); the outcome is recorded, so you can see how often each
problem happens and whether the fix works. An unknown problem is recorded as NEW and you are
told (popup on your PC, red run on GitHub) so the fix can be added.
"""
import json
import re
from datetime import datetime, timezone

from .state import ROOT

DB = ROOT / "data" / "incidents.json"
REPORT = ROOT / "reports" / "incidents.md"

# (pattern, name, diagnosis, resolution the bot applies)
KNOWN = [
    (r"2207085|ProcessingFailedError|Request processing failed|is_transient.*True",
     "meta-outage", "Instagram (Meta) refuse les vidéos à cause d'une panne de son côté, pas à cause du clip",
     "même clip réessayé toutes les 20 min pendant ~2 h, clip gardé dans la réserve"),
    (r"Error validating access token|Session has expired|OAuthException.*\b190\b|access token.*(expired|invalid)",
     "instagram-token", "le jeton Instagram n'est plus valable",
     "impossible à régler seul : il faut un nouveau jeton (tu es prévenu)"),
    (r"not a bot|Sign in to confirm",
     "youtube-bot-check", "YouTube bloque les serveurs de GitHub",
     "YouTube ignoré sur GitHub, ton PC télécharge ces clips depuis chez toi"),
    (r"TikTok token refresh failed|invalid_grant|refresh_token",
     "tiktok-token", "le jeton TikTok a été refusé",
     "jeton sauvegardé réessayé ; sinon relancer connecter_tiktok (tu es prévenu)"),
    (r"Unable to extract|does not have any videos|account is private|HTTP Error 404",
     "source-unreadable", "une source TikTok/YouTube n'est pas lisible (compte vide, privé, changé)",
     "source ignorée cette fois, les autres continuent"),
    (r"download failed|Unable to download|HTTP Error 403",
     "download-failed", "un clip n'a pas pu être téléchargé",
     "clip suivant de la réserve"),
    (r"No space left|disk",
     "disk-full", "plus de place sur le disque", "fichiers temporaires effacés ; si ça revient, libérer de la place"),
    (r"Max retries exceeded|ConnectionError|Read timed out|Temporary failure in name resolution",
     "network", "connexion Internet coupée ou trop lente", "réessai au tour suivant"),
]


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load() -> dict:
    return json.loads(DB.read_text(encoding="utf-8")) if DB.exists() else {}


def diagnose(error: str) -> tuple[str, str, str]:
    for pat, name, diag, fix in KNOWN:
        if re.search(pat, error or "", re.I):
            return name, diag, fix
    sig = re.sub(r"\d+", "#", (error or "")[:80])
    return f"new:{sig}", "problème inconnu", "noté ; tu es prévenu pour qu'on ajoute la solution"


def record(where: str, error: str, outcome: str) -> dict:
    """outcome: 'resolved' (the fix worked), 'unresolved', or 'handled' (skipped / will retry)."""
    name, diag, fix = diagnose(error)
    db = load()
    e = db.setdefault(name, {"diagnosis": diag, "resolution": fix, "count": 0, "first": now_iso(),
                             "outcomes": {}, "examples": []})
    e["count"] += 1
    e["last"] = now_iso()
    e["outcomes"][outcome] = e["outcomes"].get(outcome, 0) + 1
    e["examples"] = (e["examples"] + [{"at": now_iso(), "where": where, "error": (error or "")[:300]}])[-5:]
    DB.parent.mkdir(parents=True, exist_ok=True)
    DB.write_text(json.dumps(db, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    write_report(db)
    return {"name": name, "diagnosis": diag, "resolution": fix, "new": name.startswith("new:")}


def write_report(db: dict | None = None) -> None:
    db = db if db is not None else load()
    lines = ["# Problèmes rencontrés et solutions", "",
             "| Problème | Fois | Dernière fois | Ce que fait le bot | Résultat |", "|---|---|---|---|---|"]
    for name, e in sorted(db.items(), key=lambda kv: kv[1].get("last", ""), reverse=True):
        res = ", ".join(f"{k} {v}" for k, v in e["outcomes"].items())
        flag = "🆕 " if name.startswith("new:") else ""
        lines.append(f"| {flag}{e['diagnosis']} | {e['count']} | {e.get('last', '')[:16]} | {e['resolution']} | {res} |")
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
