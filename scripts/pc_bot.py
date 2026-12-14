"""LE BOT SUR TON PC - il tourne en continu et poste tout seul, aux heures prévues.

Lance-le avec  demarrer_bot.bat  (ou  installer_bot.bat  pour qu'il démarre avec Windows).

À chaque créneau (16:00, 22:00 et les posts programmés de data/planned.json) :
  1. récupère l'historique et les réglages partagés depuis GitHub
  2. relit ton compte Instagram (vues, posts récents) : il s'améliore à chaque passage
  3. cherche sur TikTok ET YouTube (YouTube marche depuis chez toi), choisit un clip
     varié, jamais déjà posté, en anglais, et poste le Reel + la Story + le brouillon TikTok
  4. renvoie l'historique sur GitHub
GitHub reste en secours : si ton PC est éteint, GitHub poste à sa place. Jamais de doublon.
Le programme se met à jour tout seul quand le code change sur GitHub.
"""
import ctypes
import io
import json
import os
import subprocess
import sys
import threading
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bot import campaign, incidents, pcsync, planned, pool  # noqa: E402
from bot.state import load_config, load_history  # noqa: E402

SECRETS = ROOT / "local_secrets.env"
VERSION = ROOT / ".version"
# never overwritten by an update: your keys, cookies, downloads list, and the shared data
KEEP = ("local_secrets.env", "demarrer_bot.bat", "installer_bot.bat", "scripts/cookies.txt", "scripts/cookies_tiktok.txt", "cookies.txt",
        "cookies_tiktok.txt", "scripts/deja_telecharges.txt", ".version")
START_BEFORE_MIN = 20        # start the run this long before the slot (search + download)

NEEDED = [
    ("IG_ACCESS_TOKEN", "ton jeton Instagram (celui qui commence par EAG, le secret IG_ACCESS_TOKEN)"),
    ("IG_USER_ID", "l'identifiant de ton compte Instagram (le secret IG_USER_ID sur GitHub)"),
    ("GITHUB_TOKEN", "ton jeton GitHub (accès Contents en lecture/écriture au dépôt repost-bot)"),
    ("TIKTOK_CLIENT_KEY", "la Client key de ton appli TikTok (developers.tiktok.com)"),
    ("TIKTOK_CLIENT_SECRET", "le Client secret de ton appli TikTok"),
]


def say(msg: str) -> None:
    now = datetime.now(ZoneInfo("Europe/Paris"))
    print(f"[{now:%d/%m %H:%M}] {msg}", flush=True)


def popup(text: str) -> None:
    """Windows message box that does not block the bot."""
    if os.name == "nt":
        threading.Thread(target=lambda: ctypes.windll.user32.MessageBoxW(0, text, "Repost bot", 0x40 | 0x1000),
                         daemon=True).start()


def keep_awake() -> None:
    """Stop Windows from going to sleep while the bot runs (the screen can still turn off)."""
    if os.name == "nt":
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)


def setup_secrets() -> None:
    """Read local_secrets.env; ask for what is missing (once) and save it."""
    have = {}
    if SECRETS.exists():
        for line in SECRETS.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                have[k.strip()] = v.strip()
    missing = [(k, d) for k, d in NEEDED if not have.get(k)]
    if missing:
        print("\nIl me manque quelques informations (à donner une seule fois, elles restent sur ton PC) :\n")
        for k, d in missing:
            if k == "IG_USER_ID" and have.get("IG_ACCESS_TOKEN"):
                have[k] = find_ig_user_id(have["IG_ACCESS_TOKEN"]) or ""
                if have[k]:
                    print(f"  IG_USER_ID trouvé tout seul à partir du jeton : {have[k]}")
            while not have.get(k):
                have[k] = input(f"  {d}\n  {k} = ").strip()
        SECRETS.write_text("".join(f"{k}={v}\n" for k, v in have.items()), encoding="utf-8")
        print(f"\nEnregistré dans {SECRETS.name} (ce fichier n'est jamais envoyé sur GitHub).\n")
    for k, v in have.items():
        os.environ[k] = v


def find_ig_user_id(token: str) -> str | None:
    """The Instagram account id, read from the token (no need to look for it)."""
    import requests
    try:
        r = requests.get("https://graph.facebook.com/v23.0/me/accounts", timeout=30, params={
            "fields": "instagram_business_account{id,username}", "access_token": token.strip()}).json()
        accts = [p["instagram_business_account"] for p in r.get("data", []) if p.get("instagram_business_account")]
        best = [a for a in accts if a.get("username") == "astraquantinutum40k"] or accts
        return best[0]["id"] if best else None
    except Exception:
        return None


def env_for_bot() -> dict:
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", IMPORT_LIMIT="30")
    env.setdefault("TIKTOK_REFRESH_TOKEN", "")
    for c in (ROOT / "scripts" / "cookies.txt", ROOT / "cookies.txt"):
        if c.exists():
            env["YTDLP_COOKIES_FILE"] = str(c)
            break
    return env


def self_update(remote) -> bool:
    """Download the latest code from GitHub when it changed. True = restart needed."""
    sha = remote.head_sha()
    if VERSION.exists() and VERSION.read_text(encoding="utf-8").strip() == sha:
        return False
    z = zipfile.ZipFile(io.BytesIO(remote.zipball()))
    for m in z.infolist():
        rel = m.filename.split("/", 1)[1] if "/" in m.filename else ""
        if not rel or m.is_dir() or rel in KEEP or rel.startswith(("data/", "work/", "reports/")):
            continue
        dest = ROOT / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(z.read(m))
    VERSION.write_text(sha, encoding="utf-8")
    return True


def slots_around(cfg, plan, now):
    """Every posting time from yesterday to tomorrow: your daily times + the planned posts."""
    tz = ZoneInfo(cfg["timezone"])
    day = now.astimezone(tz).date()
    daily = set()
    for d in (day - timedelta(days=1), day, day + timedelta(days=1)):
        daily |= set(campaign.slot_times(cfg, d))
    extra = {planned.at(e) for e in plan if not e.get("done")}
    return sorted(daily | extra), daily


def next_job(cfg, plan, hist, now, skip=frozenset()):
    """(slot, mode) to start now, or (None, next slot) if nothing is due yet.
    `skip`: slots GitHub took (the PC leaves them alone)."""
    all_slots, daily = slots_around(cfg, plan, now)
    done = {pcsync.iso(datetime.fromisoformat(s)) for s in hist.get("post_slots", [])} | set(skip)
    upcoming = None
    for s in all_slots:
        if pcsync.iso(s) in done:
            continue
        delta = (s - now).total_seconds() / 60
        if -90 <= delta <= START_BEFORE_MIN:
            return s, ("scheduled" if s in daily else "planned")
        if delta > START_BEFORE_MIN and upcoming is None:
            upcoming = s
    return None, upcoming


def run_with_heartbeat(remote, slot, args) -> int:
    proc = subprocess.Popen([sys.executable, *args], cwd=ROOT, env=env_for_bot())
    while proc.poll() is None:
        try:
            pcsync.set_status(remote, slot=pcsync.iso(slot), state="posting", beat=pcsync.iso(pcsync.utcnow()))
        except Exception as e:
            say(f"(statut non envoyé : {e})")
        for _ in range(60):                 # heartbeat every 5 min
            if proc.poll() is not None:
                break
            time.sleep(5)
    return proc.returncode


def post_slot(remote, cfg, slot, mode):
    tz = ZoneInfo(cfg["timezone"])
    say(f"créneau de {slot.astimezone(tz):%H:%M} : je m'en occupe ({'post programmé' if mode == 'planned' else 'post du jour'})")
    pcsync.set_status(remote, slot=pcsync.iso(slot), state="posting", beat=pcsync.iso(pcsync.utcnow()))
    for script in ("scripts/import_instagram_history.py", "scripts/analyze_instagram.py"):
        subprocess.run([sys.executable, script], cwd=ROOT, env=env_for_bot(),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    rc = run_with_heartbeat(remote, slot, ["-m", "bot.main", "--slot", slot.isoformat()]
                            + (["--planned"] if mode == "planned" else []))
    hist = load_history()
    ok = pcsync.iso(slot) in {pcsync.iso(datetime.fromisoformat(s)) for s in hist.get("post_slots", [])} and any(
        datetime.fromisoformat(p["posted_at"]) >= slot - timedelta(minutes=5)
        for p in hist["posted"][-3:] if p.get("posted_at"))
    last = hist["posted"][-1] if hist["posted"] else {}
    return ok, rc, last


def single_instance():
    """Only one bot at a time on this PC (else two windows would post twice)."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", 47653))
    except OSError:
        print("Le bot tourne déjà sur ce PC (une autre fenêtre). Rien à faire ici.")
        time.sleep(5)
        sys.exit(4)
    return s


def github_news(remote, shown: set) -> None:
    """Show what GitHub did (each event once): posted, failed, or left the slot to the PC."""
    try:
        raw = remote.get(pcsync.GITHUB_STATUS, pcsync.STATUS_BRANCH)
    except Exception:
        return
    if not raw:
        return
    g = json.loads(raw)
    if not g.get("at") or g["at"] in shown:
        return
    shown.add(g["at"])
    if g.get("result") == "left-to-pc":
        return
    hh = datetime.fromisoformat(g["slot"]).astimezone(ZoneInfo("Europe/Paris")).strftime("%d/%m %H:%M")
    if g.get("result") == "posted":
        say(f"GitHub a posté le créneau de {hh} (ton PC était éteint) : {g.get('title', '')} ({g.get('creator', '')})")
    else:
        say(f"GitHub n'a pas pu poster le créneau de {hh} : {g.get('why', '')}")
        popup(f"Le post de {hh} n'a pas pu être publié (ni par le PC ni par GitHub).\n{g.get('why', '')}")


def search_if_due(remote, cfg, upcoming, before) -> None:
    """Keep the reserve full: search again every few hours, when no post is close."""
    pc = cfg.get("pool") or {}
    if pool.age_hours(pool.load()) < pc.get("refresh_hours", 3):
        return
    if upcoming and (upcoming - pcsync.utcnow()).total_seconds() < 45 * 60:
        return                                 # a post is close: search later
    say("je cherche de nouveaux clips (TikTok + YouTube)...")
    subprocess.run([sys.executable, "-m", "bot.pool"], cwd=ROOT, env=env_for_bot(),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    p = pool.load()
    n = sum(1 for i in p["items"].values() if i.get("status") == "waiting")
    say(f"réserve : {n} clips prêts à poster (détail : reports/pool.md)")
    pcsync.sync_up(remote, ROOT, before, "reserve refreshed")


def disable_on_this_pc() -> None:
    """Automatic posting from the PC is off: remove it from Windows startup, tell GitHub, stop."""
    startup = Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs/Startup/repost-bot.bat"
    try:
        if startup.exists():
            startup.unlink()
    except Exception:
        pass
    try:
        setup_secrets_quiet()
        remote = pcsync.Remote(load_config()["local"]["github_repo"], os.environ["GITHUB_TOKEN"])
        remote.put(pcsync.STATUS, (json.dumps({"state": "disabled", "last_seen": "2026-01-01T00:00:00+00:00"},
                                              indent=2) + "\n").encode(), "PC: automatic posting off",
                   branch=pcsync.STATUS_BRANCH)
    except Exception:
        pass
    print("\nLe bot automatique sur ton PC est désactivé : il ne poste plus rien tout seul.\n"
          "C'est GitHub (déclenché par cron-job.org) qui poste à 16h, 19h et 22h.\n"
          "Il ne démarre plus avec Windows. Tu peux fermer cette fenêtre.\n")
    time.sleep(15)


def setup_secrets_quiet() -> None:
    if SECRETS.exists():
        for line in SECRETS.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def main() -> None:
    if not sys.flags.utf8_mode:            # Windows writes files in cp1252 by default: emojis/accents crash
        sys.exit(subprocess.run([sys.executable, "-X", "utf8", *sys.argv]).returncode)
    if not (load_config().get("pc") or {}).get("auto_post", False):
        disable_on_this_pc()
        sys.exit(4)                        # demarrer_bot.bat stops for good
    lock = single_instance()  # noqa: F841  (kept open while the bot runs)
    print(__doc__)
    setup_secrets()
    keep_awake()
    remote = pcsync.Remote(load_config()["local"]["github_repo"], os.environ["GITHUB_TOKEN"])
    last_update = 0.0
    skipped = set()          # slots GitHub took while the PC was off
    shown = set()            # GitHub news already shown
    while True:
        try:
            if time.time() - last_update > 3600:
                last_update = time.time()
                if self_update(remote):
                    say("nouvelle version du bot téléchargée : redémarrage")
                    sys.exit(3)                    # demarrer_bot.bat restarts it right away
            before = pcsync.sync_down(remote, ROOT)
            cfg, plan, hist = load_config(), planned.load(), load_history()
            now = pcsync.utcnow()
            slot, what = next_job(cfg, plan, hist, now, skipped)
            if slot and pcsync.github_claimed(remote, slot):
                say(f"le créneau de {slot.astimezone(ZoneInfo(cfg['timezone'])):%H:%M} est déjà pris par GitHub (ton PC était éteint) : je le laisse")
                skipped.add(pcsync.iso(slot))
                slot, what = next_job(cfg, plan, hist, now, skipped)   # what = the next slot (a time)
            if slot:
                ok, rc, last = post_slot(remote, cfg, slot, what)
                sent = pcsync.sync_up(remote, ROOT, before, f"slot {slot.astimezone(ZoneInfo(cfg['timezone'])):%d/%m %H:%M}")
                pcsync.set_status(remote, slot=pcsync.iso(slot), state="done" if ok else "failed",
                                  beat=pcsync.iso(pcsync.utcnow()))
                hh = f"{slot.astimezone(ZoneInfo(cfg['timezone'])):%H:%M}"
                if ok:
                    say(f"posté à {hh} : {last.get('title', '')} (crédit {last.get('uploader', '')})")
                else:
                    say(f"ÉCHEC du créneau de {hh} (code {rc}) - GitHub va essayer à son tour. Détails ci-dessus.")
                    popup(f"Le post de {hh} n'a pas pu être publié.\nGitHub prend le relais.\nDétails dans la fenêtre du bot.")
                say(f"historique envoyé sur GitHub ({len(sent)} fichier(s))")
                continue
            pcsync.set_status(remote, state="idle")
            github_news(remote, shown)
            search_if_due(remote, cfg, what, before)
            if what:
                wait = (what - now).total_seconds() / 60 - START_BEFORE_MIN
                say(f"prochain post à {what.astimezone(ZoneInfo(cfg['timezone'])):%d/%m %H:%M} "
                    f"(je me lance {START_BEFORE_MIN} min avant)")
                time.sleep(max(30, min(600, wait * 60)))
            else:
                time.sleep(600)
        except KeyboardInterrupt:
            say("arrêt demandé")
            return
        except Exception as e:
            try:
                inc = incidents.record("pc", str(e), "handled")
            except Exception:
                inc = {"diagnosis": "problème", "resolution": "nouvel essai", "new": False}
            say(f"souci : {inc['diagnosis']} ({str(e)[:120]}) -> {inc['resolution']} ; je réessaie dans 2 min")
            if inc["new"]:
                popup(f"Problème inconnu sur le bot :\n{str(e)[:300]}\nIl est noté ; envoie une capture à Claude.")
            time.sleep(120)


if __name__ == "__main__":
    main()
