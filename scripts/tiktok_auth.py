"""Run ONCE on your own computer to connect your TikTok pro account (no password shared).

Setup in developers.tiktok.com (your app, Sandbox):
  - Login Kit -> Desktop -> Redirect URI:  http://localhost:8765/callback
  - Content Posting API added; scopes user.info.basic, video.upload, video.publish
  - Your TikTok pro account added as a Sandbox target user

Then:  python scripts/tiktok_auth.py CLIENT_KEY CLIENT_SECRET
Your browser opens, you log in to TikTok and approve; this script catches the answer on
localhost and prints the 3 values to put in GitHub secrets.
"""
import hashlib
import http.server
import secrets
import sys
import threading
import urllib.parse
import webbrowser

import requests

REDIRECT = "http://localhost:8765/callback"


def main():
    if len(sys.argv) >= 3:
        key, secret = sys.argv[1].strip(), sys.argv[2].strip()
    else:
        print("Colle tes clés TikTok (onglet Sandbox > App details > Credentials), puis Entrée.\n")
        key = input("Client key    : ").strip()
        secret = input("Client secret : ").strip()
    if not key or not secret:
        raise SystemExit("Il manque une clé.")
    verifier = secrets.token_urlsafe(64)[:64]
    challenge = hashlib.sha256(verifier.encode()).hexdigest()   # TikTok desktop: hex SHA-256
    state = secrets.token_urlsafe(8)
    url = "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
        "client_key": key, "scope": "user.info.basic,video.upload,video.publish",
        "response_type": "code", "redirect_uri": REDIRECT, "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256"})

    got = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            got.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("<h2>C'est bon, tu peux fermer cet onglet et revenir à la fenêtre noire.</h2>"
                             .encode())

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("localhost", 8765), Handler)
    threading.Thread(target=srv.handle_request, daemon=True).start()
    print("Le navigateur va s'ouvrir : connecte-toi à ton TikTok PRO et accepte.\n")
    print("S'il ne s'ouvre pas, copie ce lien dans le navigateur :\n" + url + "\n")
    webbrowser.open(url)
    while "code" not in got and "error" not in got:
        threading.Event().wait(0.5)
    srv.server_close()
    if "error" in got:
        raise SystemExit(f"TikTok a refusé : {got}")

    r = requests.post("https://open.tiktokapis.com/v2/oauth/token/", timeout=30, data={
        "client_key": key, "client_secret": secret, "code": got["code"],
        "grant_type": "authorization_code", "redirect_uri": REDIRECT, "code_verifier": verifier})
    j = r.json()
    if "refresh_token" not in j:
        raise SystemExit(f"Échec : {j}")
    print("\nAjoute ces 3 secrets dans GitHub (Settings > Secrets and variables > Actions) :\n")
    print("TIKTOK_CLIENT_KEY     =", key)
    print("TIKTOK_CLIENT_SECRET  =", secret)
    print("TIKTOK_REFRESH_TOKEN  =", j["refresh_token"])
    print(f"\n(le refresh token expire dans {j.get('refresh_expires_in', 0) // 86400} jours)")


if __name__ == "__main__":
    main()
