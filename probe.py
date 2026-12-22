"""Does Buffer answer GitHub, at which address, and how does it refuse a wrong key? (no real key here)"""
import os, tempfile, requests
from datetime import datetime, timezone, timedelta
os.environ["BUFFER_API_KEY"] = "not-a-real-key"
from bot.posters import buffer
def show(what, r):
    keep = {k: v for k, v in r.headers.items() if k.lower() in ("server", "content-type", "www-authenticate", "location", "cf-mitigated", "allow") or "ratelimit" in k.lower()}
    print(f"--- {what}: HTTP {r.status_code} {keep}\n    {r.text[:500]!r}")
q = {"query": "query { account { organizations { id } } }", "variables": {}}
key = {"Authorization": "Bearer not-a-real-key"}
for url in ("https://api.buffer.com", "https://api.buffer.com/graphql"):
    show(f"{url} wrong key", requests.post(url, headers=key, json=q, timeout=30))
    show(f"{url} no key", requests.post(url, json=q, timeout=30))
    show(f"{url} bad field, wrong key", requests.post(url, headers=key, json={"query": "query { account { nonsense } }"}, timeout=30))
    show(f"{url} schema, no key", requests.post(url, json={"query": "{ __type(name: \"CreatePostInput\") { inputFields { name type { name kind ofType { name } } } } }"}, timeout=30))
tus = key | {"Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream", "Upload-Length": "10",
             "Upload-Metadata": "filename dC5tcDQ=,organizationId eA=="}
show("uploads wrong key", requests.post(buffer.UPLOADS, headers=tus, data=b"0123456789", timeout=30))
show("uploads options", requests.options(buffer.UPLOADS, timeout=30))
f = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False); f.write(b"0123456789"); f.close()
now = datetime.now(timezone.utc)
for name, call in (("channels", lambda: buffer.channels()), ("posts", lambda: buffer.posts("x", "y", now - timedelta(days=3))),
                   ("upload", lambda: buffer.upload(f.name, "x")), ("schedule", lambda: buffer.schedule("y", "z", "text", now))):
    try: print(name, "->", call())
    except Exception as e: print(name, "->", type(e).__name__, str(e)[:600])
