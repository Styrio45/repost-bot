"""Buffer's real schema (public), to check the bot's requests against it."""
import base64, json, requests, zlib
from graphql import get_introspection_query
r = requests.post("https://api.buffer.com/graphql", json={"query": get_introspection_query(descriptions=True, input_value_deprecation=True)}, timeout=60)
print("HTTP", r.status_code, len(r.content))
j = r.json()
if "data" not in j:
    print(r.text[:1500]); raise SystemExit(1)
data = base64.b85encode(zlib.compress(json.dumps(j["data"], separators=(",", ":")).encode(), 9)).decode()
print("SIZE", len(data))
for k in range(0, len(data), 6000):
    print("SCHEMA|" + data[k:k + 6000] + "|")
