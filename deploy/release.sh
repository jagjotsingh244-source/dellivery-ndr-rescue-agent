#!/bin/bash
# Puts the current code on the server. Runs on the laptop: deploy/release.sh
# Replaces only the code. Keys (/etc/ndr-rescue) and records (/var/lib/ndr-rescue) stay.
set -euo pipefail
cd "$(dirname "$0")/.."

COPYFILE_DISABLE=1 tar -cz --no-xattrs --exclude __pycache__ app deploy requirements.txt |
  gcloud compute ssh ndr-rescue --project=ndr-rescue --zone=asia-south1-a --quiet --command='
    set -e
    cd /opt/ndr-rescue
    sudo rm -rf app deploy
    sudo tar -xz --no-same-owner
    [ -d venv ] || sudo python3 -m venv venv
    sudo venv/bin/pip install -q -r requirements.txt
    sudo cp deploy/ndr-rescue.service /etc/systemd/system/
    sudo systemctl daemon-reload
    sudo systemctl enable -q ndr-rescue
    sudo systemctl restart ndr-rescue
    curl -sf --retry 20 --retry-delay 1 --retry-connrefused http://127.0.0.1:8000/health
  '
echo " released"
