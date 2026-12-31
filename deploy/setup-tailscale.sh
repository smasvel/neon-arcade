#!/usr/bin/env bash
#
# Expose the Neon Arcade app securely over your tailnet with `tailscale serve`.
#
# This gives you an HTTPS URL using your MagicDNS name and an automatically
# provisioned / auto-renewing Let's Encrypt certificate. Access is restricted to
# devices on your tailnet (it is NOT published to the public internet).
#
#   ./deploy/setup-tailscale.sh [PORT]
#
# * PORT is the local port the app listens on (default 8484). The app should be
#   bound to 127.0.0.1 (see install-service.sh); tailscale serve proxies to it
#   and terminates TLS, so no plain-HTTP exposure remains.
# * Idempotent: safe to re-run. The handler config is stored by tailscaled and
#   survives reboots; re-running simply re-asserts it.
#
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PORT="${1:-8484}"
TARGET="http://127.0.0.1:${PORT}"

command -v tailscale >/dev/null 2>&1 || { echo "error: tailscale not installed" >&2; exit 1; }
if ! tailscale status >/dev/null 2>&1; then
  echo "error: tailscale is not running / not logged in. Start it first." >&2
  exit 1
fi

# MagicDNS name of this node (strip the trailing dot).
DNS="$(tailscale status --json 2>/dev/null \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"])')"
DNS="${DNS%.}"

echo "Tailnet DNS : ${DNS}"
echo "Local target: ${TARGET}"
echo "Exposing    : https://${DNS}:${PORT}/   (tailnet-only, automatic TLS cert)"
echo

# (Re)assert the HTTPS handler on this port. --yes avoids interactive prompts.
if ! OUT="$(timeout 30 tailscale serve --bg --https="${PORT}" --yes "$TARGET" 2>&1)"; then
  echo "$OUT" >&2
  echo "error: 'tailscale serve' failed." >&2
  echo "       Make sure HTTPS certificates are enabled for your tailnet in the" >&2
  echo "       Tailscale admin console (DNS -> HTTPS Certificates)." >&2
  exit 1
fi
echo "$OUT"
echo

URL="https://${DNS}:${PORT}/"
echo "$URL" > "$APP_DIR/neon-arcade-tailscale.url"

echo "Serve handler for :${PORT}:"
tailscale serve status 2>&1 | sed -n "/ts\.net:${PORT}/,+1p" || true
echo
echo "Secure URL saved to: $APP_DIR/neon-arcade-tailscale.url"
echo "Open it from any device on your tailnet:  $URL"