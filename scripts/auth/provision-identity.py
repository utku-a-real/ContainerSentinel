import hashlib
import json
import os
import secrets
from pathlib import Path
from uuid import uuid4

os.umask(0o077)

base = Path.home() / ".config/containersentinel/auth-v050"
base.mkdir(parents=True, mode=0o700, exist_ok=False)

accounts = {
    "admin": "admin",
    "contributor-a": "contributor",
    "contributor-b": "contributor",
    "viewer": "viewer",
}

registry = {"version": 1, "identities": []}
client_tokens = {}

for name, role in accounts.items():
    principal_id = f"principal:{uuid4().hex}"
    token = secrets.token_urlsafe(32)

    registry["identities"].append({
        "id": principal_id,
        "name": name,
        "role": role,
        "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
    })

    client_tokens[name] = token

for filename, content in [
    ("identities.json", registry),
    ("client-tokens.json", client_tokens),
]:
    with (base / filename).open("x") as file:
        json.dump(content, file, indent=2)
        file.write("\n")

print(f"Provisioned {len(accounts)} identities.")
print(f"Files saved under: {base}")
