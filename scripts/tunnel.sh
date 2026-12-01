#!/usr/bin/env bash
set -euo pipefail

# AchillesHub + Cloudflare Tunnel one-command launcher.
#
# Usage:
#   ./scripts/tunnel.sh                                   # Instant Quick Tunnel (trycloudflare.com)
#   ./scripts/tunnel.sh --token "$CLOUDFLARE_TUNNEL_TOKEN" # Persistent named tunnel (Zero Trust token)
#   ./scripts/tunnel.sh --tunnel achilleshub              # Persistent local cloudflared tunnel by name
#
# Optional flags:
#   --port 3000        Port for AchillesHub (default: 3000)
#   --host 127.0.0.1   Bind host (default: 127.0.0.1)
#   --data ./data      Data directory (default: ./data)

PORT="${ACHILLESHUB_PORT:-3000}"
HOST="${ACHILLESHUB_HOST:-127.0.0.1}"
DATA_DIR="${ACHILLESHUB_DATA:-./data}"
TUNNEL_TOKEN="${CLOUDFLARE_TUNNEL_TOKEN:-}"
TUNNEL_NAME=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --port) PORT="$2"; shift 2 ;;
    --host) HOST="$2"; shift 2 ;;
    --data) DATA_DIR="$2"; shift 2 ;;
    --token) TUNNEL_TOKEN="$2"; shift 2 ;;
    --tunnel) TUNNEL_NAME="$2"; shift 2 ;;
    -h|--help)
      sed -n '3,14p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

if ! command -v cloudflared >/dev/null 2>&1; then
  echo "Error: 'cloudflared' is not installed." >&2
  echo "Install it via: brew install cloudflared (macOS) or https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/" >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

echo "Starting AchillesHub on http://${HOST}:${PORT} (data: ${DATA_DIR})…"
PYTHONPATH="$ROOT_DIR${PYTHONPATH:+:$PYTHONPATH}" python3 -m achilleshub.cli serve \
  --host "$HOST" --port "$PORT" --data "$DATA_DIR" &
SERVER_PID=$!

cleanup() {
  echo ""
  echo "Stopping AchillesHub (PID ${SERVER_PID})…"
  kill "$SERVER_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

# Wait briefly for local server to be ready
for _ in $(seq 1 20); do
  if curl -fsS "http://${HOST}:${PORT}/api/health" >/dev/null 2>&1; then
    break
  fi
  sleep 0.25
done

if [[ -n "$TUNNEL_TOKEN" ]]; then
  echo "Starting named Cloudflare Tunnel using token…"
  cloudflared tunnel --no-autoupdate run --token "$TUNNEL_TOKEN"
elif [[ -n "$TUNNEL_NAME" ]]; then
  echo "Starting named Cloudflare Tunnel '${TUNNEL_NAME}'…"
  cloudflared tunnel --no-autoupdate run "$TUNNEL_NAME"
else
  echo "Starting instant Cloudflare Quick Tunnel -> http://${HOST}:${PORT}…"
  cloudflared tunnel --no-autoupdate --url "http://${HOST}:${PORT}"
fi
