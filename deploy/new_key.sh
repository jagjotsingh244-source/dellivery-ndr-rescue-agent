#!/bin/bash
# Gets a new TMS sandbox key and saves it on the server, without ever showing it.
# Runs on the laptop: deploy/new_key.sh. Replaces the key that was there.
set -euo pipefail
gcloud compute ssh ndr-rescue --project=ndr-rescue --zone=asia-south1-a --quiet --command='sudo python3 -I -' <<'PYTHON'
import json, os, urllib.request
request = urllib.request.Request("https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants", method="POST",
    data=b'{"name": "ndr-rescue"}', headers={"Content-Type": "application/json", "User-Agent": "ndr-rescue"})
answer = json.load(urllib.request.urlopen(request, timeout=30))
keys = [v for name, v in answer.items() if "key" in name.lower() and isinstance(v, str) and v]
if len(keys) != 1:
    raise SystemExit("Not saved. The TMS answered with these fields: " + ", ".join(answer))
path = "/etc/ndr-rescue/settings.env"
with open(os.open(path + ".new", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
    f.write("TMS_API_KEY=%s\nTEST_DOOR=on\n" % keys[0])
os.replace(path + ".new", path)
print("The TMS key is saved on the server.")
PYTHON
