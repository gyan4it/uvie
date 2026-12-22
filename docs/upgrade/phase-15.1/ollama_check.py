import json

import httpx

try:
    r = httpx.get("http://127.0.0.1:11434/api/tags", timeout=10.0)
    print("STATUS", r.status_code)
    print(json.dumps(r.json(), indent=2))
except Exception as e:
    print("ERROR", repr(e))
