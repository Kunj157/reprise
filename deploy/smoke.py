"""Send one recording to a running server as a robot would: smoke.py SERVER ROBOT_TOKEN READ_TOKEN FILE.mcap"""

import hashlib
import json
import sys
import urllib.request
from pathlib import Path
from typing import Any

server, robot_token, read_token, name = sys.argv[1:]
content = Path(name).read_bytes()


def ask(path: str, token: str, body: dict[str, Any] | None = None, method: str = "GET") -> Any:
    request = urllib.request.Request(
        server + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method=method,
    )
    with urllib.request.urlopen(request, timeout=30) as answer:
        return json.load(answer)


new = {
    "name": Path(name).stem,
    "release": "smoke",
    "settings": "",
    "size": len(content),
    "sha256": hashlib.sha256(content).hexdigest(),
}
upload = ask("/uploads", robot_token, new, "POST")
for part in upload["missing"]:
    piece = content[part["first_byte"] : part["first_byte"] + part["size"]]
    urllib.request.urlopen(urllib.request.Request(part["link"], data=piece, method="PUT"), timeout=60).close()
answer = ask(f"/uploads/{upload['id']}/complete", robot_token, method="POST")
assert answer["state"] == "stored", answer
[row] = ask("/recordings?release=smoke", read_token)
assert row["id"] == upload["id"], row
print(f"Stored: {row['result']}, first failed step: {row['failed_step']}")
