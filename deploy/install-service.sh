#!/usr/bin/env bash
#
# Install Neon Arcade as a systemd USER service that starts automatically.
#
#   ./deploy/install-service.sh [PORT] [HOST]
#
# * PORT defaults to 8484 (falls back to any free port if that's taken).
# * HOST defaults to 127.0.0.1 so the app is NOT exposed as plain HTTP on the
#   LAN/tailnet; remote access goes through `tailscale serve` (HTTPS + cert),
#   see deploy/setup-tailscale.sh. Pass 0.0.0.0 to allow direct LAN access.
# * The live URL is always written to <app>/neon-arcade.url.
# * Enables "linger" so it also starts at boot without needing a login.
#
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Prefer the stable system interpreter over whatever `python3` happens to
# resolve to in the current shell (which may be some unrelated project's venv).
if [ -x /usr/bin/python3 ]; then
  PY=/usr/bin/python3
else
  PY="$(command -v python3)"
fi
PORT="${1:-8484}"
HOST="${2:-127.0.0.1}"
UNIT_DIR="$HOME/.config/systemd/user"
UNIT="$UNIT_DIR/neon-arcade.service"
SERVICE="neon-arcade.service"

echo "App dir : $APP_DIR"
echo "Python  : $PY"
echo "Port    : $PORT (preferred; auto-falls-back if busy)"
echo "Host    : $HOST (127.0.0.1 = local-only; use tailscale serve for remote)"

if [ -z "$PY" ]; then echo "python3 not found" >&2; exit 1; fi

mkdir -p "$UNIT_DIR"
cat > "$UNIT" <<EOF
[Unit]
Description=Neon Arcade web server (browser mini-games)
Documentation=file://$APP_DIR/README.md

[Service]
Type=simple
WorkingDirectory=$APP_DIR
Environment=PYTHONUNBUFFERED=1
ExecStart=$PY $APP_DIR/webapp.py --host $HOST --port $PORT --port-file $APP_DIR/neon-arcade.url --no-browser
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
EOF
echo "Wrote unit: $UNIT"

systemctl --user daemon-reload
systemctl --user enable "$SERVICE" >/dev/null 2>&1 || true
# restart (not just start) so a changed ExecStart/host always takes effect.
systemctl --user restart "$SERVICE"
echo "Enabled + (re)started $SERVICE"

# Start at boot even with no one logged in (best effort).
if loginctl enable-linger "$(id -un)" 2>/dev/null; then
  echo "Linger enabled — the service will also start at boot."
else
  echo "Note: could not enable linger (needs root/polkit)."
  echo "      The service will start when you log in instead."
fi

echo
echo "Current status:"
systemctl --user --no-pager --full status "$SERVICE" 2>&1 | head -8 || true
echo
if [ -f "$APP_DIR/neon-arcade.url" ]; then
  echo "Local URL : $(cat "$APP_DIR/neon-arcade.url")"
fi
if [ "$HOST" = "127.0.0.1" ]; then
  echo
  echo "Bound to 127.0.0.1 (not exposed on LAN/tailnet)."
  echo "For secure remote access, run:  ./deploy/setup-tailscale.sh $PORT"
fi