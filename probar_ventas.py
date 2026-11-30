import os
import urllib.error
import urllib.request

token = os.environ.get("TV", "")
headers = {"Content-Type": "application/json"}
if token:
 headers["Authorization"] = f"Bearer {token}"

for url in ["http://localhost:8000/api/ventas", "http://localhost:8000/ventas"]:
 req = urllib.request.Request(
    url,
    data=b'{"cliente_id":1,"producto_id":1,"cantidad":1}',
    headers=headers,
    method="POST",
)
try:
    with urllib.request.urlopen(req, timeout=5) as r:
        print(url, "->", r.status)
except urllib.error.HTTPError as e:
    print(url, "-> HTTP", e.code, e.read().decode("utf-8", "ignore")[:120])
except Exception as e:
    print(url, "-> ERR", e)
