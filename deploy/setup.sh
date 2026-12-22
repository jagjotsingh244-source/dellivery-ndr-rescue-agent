#!/bin/bash
# Prepares a new server. Runs on the server, as admin: setup.sh <web address>
# Safe to run again: it never touches existing keys or records.
set -euo pipefail
site=$1

apt-get update -q
apt-get install -yq caddy python3-venv

# The agent gets its own user, with no login.
id ndr 2>/dev/null || useradd --system --no-create-home --shell /usr/sbin/nologin ndr

mkdir -p /opt/ndr-rescue
install -d -m 700 -o ndr -g ndr /var/lib/ndr-rescue
install -d -m 700 /etc/ndr-rescue
[ -f /etc/ndr-rescue/settings.env ] || install -m 600 /dev/null /etc/ndr-rescue/settings.env

# Caddy is the front door. It gets the HTTPS certificate and renews it by itself.
printf '%s {\n\treverse_proxy 127.0.0.1:8000\n}\n' "$site" > /etc/caddy/Caddyfile
systemctl reload-or-restart caddy
