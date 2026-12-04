#!/usr/bin/env bash
# Install or update Strike on the Hostinger VPS. Safe to re-run.
# Usage on the VPS (as root):  bash install.sh
set -euo pipefail

DIR=/opt/strike
HOST_DEFAULT=srv1888690.hstgr.cloud

if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sh
fi

if [ -d "$DIR/.git" ]; then
  git -C "$DIR" pull --ff-only
else
  echo "GitHub login needed (private repo): username ran832, password = a GitHub token."
  git clone https://github.com/ran832/strike "$DIR"
fi
cd "$DIR"

if [ ! -f .env ]; then
  # Ports 80/443 must be free (Strike's HTTPS). Stop if something else (e.g. Hermes) uses them.
  if ss -ltnp | grep -E ':(80|443)\s' | grep -v caddy >/dev/null; then
    echo "Ports 80/443 are already used by:"; ss -ltnp | grep -E ':(80|443)\s'
    echo "Stopping here so nothing else on the box breaks. Send this output to Claude."
    exit 1
  fi
  read -rp "Strike username [ran]: " U; U=${U:-ran}
  read -rsp "Choose a Strike password: " P; echo
  HASH=$(docker run --rm caddy:2.8.4 caddy hash-password --plaintext "$P")
  {
    echo "STRIKE_HOST=$HOST_DEFAULT"
    echo "STRIKE_USER=$U"
    echo "STRIKE_PASS_HASH='$HASH'"
  } > .env
  chmod 600 .env
fi

docker compose up -d --build
docker compose ps
echo
echo "Strike is up: https://$HOST_DEFAULT  (first load can take ~30s while HTTPS is issued)"
