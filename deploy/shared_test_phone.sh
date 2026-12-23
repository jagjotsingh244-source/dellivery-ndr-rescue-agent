#!/bin/bash
# Finds the one phone that all fresh TMS test shipments share, and saves it on the server without showing it.
# Runs on the laptop: deploy/shared_test_phone.sh, then deploy/release.sh. Needed again after new_key.sh.
set -euo pipefail
gcloud compute ssh ndr-rescue --project=ndr-rescue --zone=asia-south1-a --quiet --command='sudo python3 -I -' <<'PYTHON'
import json, os, time, urllib.request
path = "/etc/ndr-rescue/settings.env"
lines = [line for line in open(path).read().splitlines() if not line.startswith("SHARED_TEST_PHONE=")]
key = next(line.split("=", 1)[1] for line in lines if line.startswith("TMS_API_KEY="))

def fresh_phone():
    request = urllib.request.Request("https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/ndr", method="POST",
        data=b'{"reason_code": "CUSTOMER_NOT_REACHABLE", "language": "en", "customer_name": "Test"}',
        headers={"Content-Type": "application/json", "User-Agent": "ndr-rescue", "Authorization": "Bearer " + key})
    for _ in range(6):
        try:
            return json.load(urllib.request.urlopen(request, timeout=30))["customer"]["phone"]
        except OSError:
            time.sleep(3)
    raise SystemExit("Not saved. The TMS did not answer.")

phones = {fresh_phone(), fresh_phone()}
if len(phones) != 1:
    raise SystemExit("Not saved. Fresh test shipments no longer share one phone.")
with open(os.open(path + ".new", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
    f.write("\n".join(lines + ["SHARED_TEST_PHONE=" + phones.pop()]) + "\n")
os.replace(path + ".new", path)
print("The shared test phone is saved on the server.")
PYTHON
