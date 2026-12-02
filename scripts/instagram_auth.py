"""Run ONCE on your own computer to connect Instagram (no password is shared with the bot).

1. Switch your Instagram account to Professional (Creator or Business) in the app:
   Settings -> Account type and tools -> Switch to professional account.
2. developers.facebook.com -> My Apps -> Create app -> use case
   "Manage messaging & content on Instagram" -> "API setup with Instagram login".
3. Under "Set up Instagram business login" add a redirect URL you control,
   e.g. https://example.com/callback (it doesn't need to load; you copy ?code=...).
4. Add your Instagram account as an Instagram tester under App roles and accept the invite
   in Instagram (Settings -> Apps and websites -> Tester invites).
5. python scripts/instagram_auth.py INSTAGRAM_APP_ID INSTAGRAM_APP_SECRET REDIRECT_URL
"""
import sys
import urllib.parse

import requests

app_id, secret, redirect = sys.argv[1:4]
url = "https://www.instagram.com/oauth/authorize?" + urllib.parse.urlencode({
    "client_id": app_id, "redirect_uri": redirect, "response_type": "code",
    "scope": "instagram_business_basic,instagram_business_content_publish"})
print("Open this, log in to the Instagram account that will post, and allow:\n\n" + url + "\n")
back = input("Paste the full URL you were redirected to: ").strip()
code = urllib.parse.parse_qs(urllib.parse.urlparse(back).query)["code"][0].removesuffix("#_")

short = requests.post("https://api.instagram.com/oauth/access_token", data={
    "client_id": app_id, "client_secret": secret, "grant_type": "authorization_code",
    "redirect_uri": redirect, "code": code}, timeout=30).json()
if "access_token" not in short:
    sys.exit(f"Failed: {short}")
long = requests.get("https://graph.instagram.com/access_token", params={
    "grant_type": "ig_exchange_token", "client_secret": secret,
    "access_token": short["access_token"]}, timeout=30).json()
if "access_token" not in long:
    sys.exit(f"Failed: {long}")
me = requests.get("https://graph.instagram.com/v23.0/me", params={
    "fields": "user_id,username", "access_token": long["access_token"]}, timeout=30).json()
print(f"\nConnected @{me.get('username')}. Add these as GitHub repository secrets:\n")
print("IG_USER_ID      =", me.get("user_id") or short.get("user_id"))
print("IG_ACCESS_TOKEN =", long["access_token"])
