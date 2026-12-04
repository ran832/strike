#!/usr/bin/env bash
# One-time install of Strike on the Hostinger VPS. Safe to re-run (it updates).
# Usage on the VPS:  bash install.sh
set -euo pipefail

DIR=/opt/strike

if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sh
fi

if [ -d "$DIR/.git" ]; then
  git -C "$DIR" pull --ff-only
else
  git clone https://github.com/ran832/strike "$DIR"
fi
cd "$DIR"

if [ ! -f .env ]; then
  read -rsp "Paste the Cloudflare tunnel token: " TOKEN; echo
  printf 'CF_TUNNEL_TOKEN=%s\n' "$TOKEN" > .env
  chmod 600 .env
fi

docker compose up -d --build
docker compose ps
echo "Strike is running. Open your Strike address on any device."
