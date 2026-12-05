#!/bin/bash
# Install ups-hat-b-remote on the Pi that carries the HAT (B).
# Copies the checkout this script lives in.
# Usage: bash scripts/install.sh [user]
# Default service user is grok.
set -euo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
DEST=/opt/ups-hat-b-remote
SERVICE_USER="${1:-grok}"

if [[ ! "$SERVICE_USER" =~ ^[a-z_][a-z0-9_-]{0,31}$ ]]; then
  echo "invalid user name: $SERVICE_USER" >&2
  exit 1
fi
if ! id "$SERVICE_USER" >/dev/null 2>&1; then
  echo "user $SERVICE_USER is missing" >&2
  exit 1
fi
SERVICE_GROUP="$(id -gn "$SERVICE_USER")"
if [[ ! "$SERVICE_GROUP" =~ ^[a-z_][a-z0-9_-]{0,31}$ ]]; then
  echo "invalid group name: $SERVICE_GROUP" >&2
  exit 1
fi
if [[ ! -f "$SRC/agent.py" ]]; then
  echo "agent.py not found next to scripts/; run this from a checkout" >&2
  exit 1
fi

sudo mkdir -p "$DEST"
sudo rsync -a --delete --exclude venv --exclude config.yaml "$SRC/" "$DEST/"
sudo sed -i \
  -e "s/^User=.*/User=${SERVICE_USER}/" \
  -e "s/^Group=.*/Group=${SERVICE_GROUP}/" \
  "$DEST/ups-hat-b-remote.service"
sudo chown -R "$SERVICE_USER:$SERVICE_GROUP" "$DEST"

if [[ ! -d "$DEST/venv" ]]; then
  sudo -u "$SERVICE_USER" python3 -m venv "$DEST/venv"
fi
sudo -u "$SERVICE_USER" "$DEST/venv/bin/pip" install -q -r "$DEST/requirements.txt"

if [[ ! -f "$DEST/config.yaml" ]]; then
  sudo -u "$SERVICE_USER" cp "$DEST/config.example.yaml" "$DEST/config.yaml"
  sudo chmod 600 "$DEST/config.yaml"
fi

sudo install -m 644 "$DEST/ups-hat-b-remote.service" /etc/systemd/system/ups-hat-b-remote.service
sudo systemctl daemon-reload

if grep -q 'CHANGE_ME' "$DEST/config.yaml"; then
  echo "unit installed, not started"
  echo "edit $DEST/config.yaml (mqtt password), then:"
  echo "  sudo systemctl enable --now ups-hat-b-remote"
  exit 0
fi

sudo systemctl enable --now ups-hat-b-remote
sudo systemctl --no-pager --full status ups-hat-b-remote
