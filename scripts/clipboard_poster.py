"""Télécharge automatiquement les vidéos dont le lien est copié dans le presse-papiers,
puis les passe au bot :
  - Astartes II (événement)  -> partie la plus dynamique publiée tout de suite sur Instagram
  - tout le reste            -> vérifié (doublon, anglais, variété), envoyé à Instagram sans
                                publier, et publié par le bot au prochain créneau 12h00 / 12h01

À lancer sur TON PC :  python scripts/clipboard_poster.py
Mets BOT_ACTIF = False pour retrouver le simple téléchargeur.
"""
import os
import queue
import re
import shutil
import sys
import threading
import time
from datetime import datetime
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import pyperclip
from yt_dlp import YoutubeDL
from yt_dlp.extractor import gen_extractor_classes
from yt_dlp.networking.impersonate import ImpersonateTarget
from yt_dlp.utils import DownloadError

try:
    import winsound  # bip à la fin d'un téléchargement (Windows uniquement)
except ImportError:
    winsound = None

# Se faire passer pour Chrome : nécessaire pour TikTok (pip install curl_cffi)
try:
    import curl_cffi  # noqa: F401
    HAS_CURL_CFFI = True
except ImportError:
    HAS_CURL_CFFI = False

# ---------------------------------------------------------------- Réglages
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(SCRIPT_DIR)          # dossier du bot (config.yaml, bot/...)
sys.path.insert(0, REPO_DIR)
os.chdir(SCRIPT_DIR)  # évite de travailler dans System32

DOWNLOAD_DIR = os.path.join(os.environ.get("USERPROFILE", os.path.expanduser("~")), "Downloads", "MP4")
COOKIES_TXT = os.path.join(SCRIPT_DIR, "cookies.txt")             # YouTube et autres
COOKIES_TIKTOK = os.path.join(SCRIPT_DIR, "cookies_tiktok.txt")   # ton compte TikTok
ARCHIVE = os.path.join(SCRIPT_DIR, "deja_telecharges.txt")        # évite les doublons

BOT_ACTIF = True                 # passe chaque vidéo téléchargée au bot Instagram
SITES_RECONNUS_SEULEMENT = True  # ignore les liens que yt-dlp ne sait pas traiter
BIP_FIN = True                   # petit son quand un téléchargement se termine
POLL_SECONDS = 0.5               # fréquence de lecture du presse-papiers

# Paramètres de pistage retirés des liens copiés
TRACKING_PARAMS = ("is_from_webapp", "sender_device", "web_id", "si", "feature",
                   "utm_", "fbclid", "igshid", "pp")

URL_RE = re.compile(r"https?://[^\s<>\"']+")

BASE_OPTS = {
    "outtmpl": os.path.join(DOWNLOAD_DIR, "%(title).100s [%(id)s].%(ext)s"),
    "noplaylist": True,
    "format": "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b",
    "merge_output_format": "mp4",
    "windowsfilenames": True,
    "download_archive": ARCHIVE,
    "concurrent_fragment_downloads": 4,  # plusieurs morceaux en parallèle = plus rapide
    "retries": 5,
    "fragment_retries": 5,
    "extractor_retries": 3,
    "socket_timeout": 30,
}

# Extracteurs spécialisés (sans "Generic", qui accepte n'importe quelle URL)
EXTRACTORS = [ie for ie in gen_extractor_classes() if ie.ie_key() != "Generic"]


# ---------------------------------------------------------------- Outils
def log(msg):
    print(f"[{datetime.now():%H:%M:%S}] {msg}")


def clean_url(url):
    parts = urlparse(url)
    query = parse_qsl(parts.query, keep_blank_values=True)
    kept = [(k, v) for k, v in query if not k.startswith(TRACKING_PARAMS)]
    if len(kept) == len(query):
        return url  # rien à retirer : on ne touche pas au lien
    return urlunparse(parts._replace(query=urlencode(kept)))


def find_urls(text):
    """Toutes les URL d'un texte copié (ex. « Regarde ça ! https://vm.tiktok.com/... »)."""
    return [u.rstrip(").,;:!?]}»") for u in URL_RE.findall(text)]


def is_supported(url):
    return any(ie.suitable(url) for ie in EXTRACTORS)


def is_tiktok(url):
    host = urlparse(url).netloc.lower()
    return host == "tiktok.com" or host.endswith(".tiktok.com")


def build_opts(url):
    opts = dict(BASE_OPTS)
    tiktok = is_tiktok(url)
    cookies = COOKIES_TIKTOK if tiktok and os.path.exists(COOKIES_TIKTOK) else COOKIES_TXT
    if os.path.exists(cookies):
        opts["cookiefile"] = cookies
    if tiktok and HAS_CURL_CFFI:
        opts["impersonate"] = ImpersonateTarget.from_str("chrome")
    return opts


# ---------------------------------------------------------------- Téléchargement
def send_to_bot(path, info, url):
    if not BOT_ACTIF or not path or not os.path.exists(path):
        return
    try:
        from bot.local import handle
        handle(path, info, url)
    except SystemExit as e:
        log(str(e))
    except Exception as e:  # le bot ne doit jamais arrêter le téléchargeur
        log(f"Bot : erreur {e!r}")


def download(url):
    tiktok = is_tiktok(url)
    try:
        with YoutubeDL(build_opts(url)) as ydl:
            info = ydl.extract_info(url, download=False)
            if info is None or ydl.in_download_archive(info):   # yt-dlp returns None for archived links
                log(f"Déjà téléchargé : {(info or {}).get('title', url)} "
                    f"(retire la ligne de {os.path.basename(ARCHIVE)} pour le refaire)")
                return
            info = ydl.process_ie_result(info, download=True)
        files = [d.get("filepath") for d in info.get("requested_downloads") or []]
        name = os.path.basename(files[0]) if files and files[0] else info.get("title")
        log(f"OK : {name}")
        if BIP_FIN and winsound:
            winsound.MessageBeep()
        send_to_bot(files[0] if files else None, info, url)
    except DownloadError as e:
        # yt-dlp a déjà affiché l'erreur détaillée juste au-dessus
        if tiktok and "log in" in str(e).lower():
            if os.path.exists(COOKIES_TIKTOK):
                log("Échec : TikTok refuse encore. Tes cookies TikTok ont sans doute expiré :\n"
                    "   reconnecte-toi sur tiktok.com et réexporte cookies_tiktok.txt.")
            else:
                log("Échec : vidéo réservée aux comptes connectés (majeurs).\n"
                    f"   Exporte les cookies de ton compte TikTok dans : {COOKIES_TIKTOK}")
        else:
            log("Échec du téléchargement (détail ci-dessus).")
        print("   Pour réessayer : copie autre chose, puis recopie le lien.")
    except Exception as e:  # ne jamais laisser une erreur arrêter la surveillance
        log(f"Erreur inattendue : {e!r}")


jobs = queue.Queue()
pending = set()
pending_lock = threading.Lock()


def worker():
    while True:
        url = jobs.get()
        try:
            download(url)
        finally:
            with pending_lock:
                pending.discard(url)
            left = jobs.qsize()
            if left:
                log(f"{left} lien(s) encore en attente.")
            jobs.task_done()


def enqueue(url):
    with pending_lock:
        if url in pending:
            return
        pending.add(url)
    busy = jobs.unfinished_tasks > 0
    jobs.put(url)
    log(f"{'Ajouté à la file' if busy else 'Téléchargement'} : {url}")


def read_clipboard():
    try:
        return pyperclip.paste() or ""
    except pyperclip.PyperclipException:
        return ""  # presse-papiers occupé par une autre appli : on réessaiera


# ---------------------------------------------------------------- Programme
def main():
    if not shutil.which("ffmpeg"):
        raise SystemExit("FFmpeg introuvable (il faut l'installer et l'ajouter au PATH).")
    if not HAS_CURL_CFFI:
        print("Info : curl_cffi absent, TikTok risque d'échouer (pip install curl_cffi).")
    if BOT_ACTIF:
        from bot.local import load_secrets
        load_secrets()  # vérifie tout de suite que local_secrets.env existe
        print("Bot Instagram actif : chaque vidéo téléchargée est vérifiée puis mise en file "
              "(ou publiée tout de suite si c'est l'événement).")
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)

    threading.Thread(target=worker, daemon=True).start()
    print(f"Copie un lien pour le télécharger dans {DOWNLOAD_DIR} (Ctrl+C pour arrêter)")
    print("Tu peux copier d'autres liens pendant un téléchargement : ils sont mis en file.")

    last = read_clipboard().strip()  # ignore ce qui était déjà copié au lancement
    try:
        while True:
            clip = read_clipboard().strip()
            if clip and clip != last:
                last = clip  # mémorisé : pas relancé, même en cas d'échec
                for url in find_urls(clip):
                    url = clean_url(url)
                    if SITES_RECONNUS_SEULEMENT and not is_supported(url):
                        continue
                    enqueue(url)
            time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        left = jobs.unfinished_tasks
        print(f"\nArrêt.{f' {left} téléchargement(s) interrompu(s) ou non lancé(s).' if left else ''}")


if __name__ == "__main__":
    main()
