#!/bin/bash
# Plays a whole chat on the live link, then checks the real TMS. Runs on the laptop: deploy/live_check.sh
# It runs from the server, because the TMS key never leaves there.
set -euo pipefail
cd "$(dirname "$0")/.."
site=${1:-https://ndr-rescue-agent.vercel.app}
gcloud compute ssh ndr-rescue --project=ndr-rescue --zone=asia-south1-a --quiet --command="
  sudo systemd-run --quiet --pipe --wait -p User=ndr -p EnvironmentFile=/etc/ndr-rescue/settings.env \
    -p WorkingDirectory=/opt/ndr-rescue /opt/ndr-rescue/venv/bin/python - $site" < tests/proof/test_full_journey.py
