"""Run ONCE on your own computer to get the TikTok refresh token (valid ~1 year).

1. developers.tiktok.com -> create an app -> add "Login Kit" and "Content Posting API"
   (enable Direct Post), scopes: user.info.basic, video.publish
2. Add a redirect URI you control, e.g. https://example.com/callback  (the page
   doesn't need to work; you only copy the ?code=... from the address bar)
3. python scripts/tiktok_auth.py CLIENT_KEY CLIENT_SECRET REDIRECT_URI
"""
import secrets
import sys
import urllib.parse

import requests

key, secret, redirect = sys.argv[1:4]
state = secrets.token_urlsafe(8)
url = "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
    "client_key": key, "scope": "user.info.basic,video.publish", "response_type": "code",
    "redirect_uri": redirect, "state": state})
print("Open this, log in with the account that will post, and approve:\n\n" + url + "\n")
back = input("Paste the full URL you were redirected to: ").strip()
code = urllib.parse.parse_qs(urllib.parse.urlparse(back).query)["code"][0]
r = requests.post("https://open.tiktokapis.com/v2/oauth/token/", data={
    "client_key": key, "client_secret": secret, "code": code,
    "grant_type": "authorization_code", "redirect_uri": redirect}, timeout=30)
j = r.json()
if "refresh_token" not in j:
    sys.exit(f"Failed: {j}")
print("\nAdd these as GitHub repository secrets:\n")
print("TIKTOK_CLIENT_KEY     =", key)
print("TIKTOK_CLIENT_SECRET  =", secret)
print("TIKTOK_REFRESH_TOKEN  =", j["refresh_token"])
print(f"\n(refresh token expires in {j.get('refresh_expires_in', 0)//86400} days)")
