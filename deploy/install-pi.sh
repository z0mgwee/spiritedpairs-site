#!/usr/bin/env bash
# One-time setup of Spirited Pairs on a Raspberry Pi (Raspberry Pi OS Bookworm or newer).
# Run from the copied project folder:   sudo ./deploy/install-pi.sh
set -euo pipefail

[[ $EUID -eq 0 ]] || { echo "Run with sudo: sudo ./deploy/install-pi.sh"; exit 1; }

APP_DIR=/opt/spiritedpairs
SRC_DIR="$(cd "$(dirname "$0")/.." && pwd)"
RUN_USER="${SUDO_USER:-pi}"

echo "==> Installing packages (python3, caddy, git)"
apt-get update -qq
apt-get install -y -qq python3 caddy git

echo "==> Copying site to $APP_DIR (owned by $RUN_USER)"
if [[ "$SRC_DIR" != "$APP_DIR" ]]; then
  mkdir -p "$APP_DIR"
  cp -a "$SRC_DIR"/. "$APP_DIR"/
fi
chown -R "$RUN_USER":"$RUN_USER" "$APP_DIR"
chmod 755 "$APP_DIR"
chmod -R a+rX "$APP_DIR/site"
chmod +x "$APP_DIR/deploy/run-update.sh"

if [[ ! -f /etc/spiritedpairs.env ]]; then
  echo "==> Creating /etc/spiritedpairs.env (optional YouTube API key goes here)"
  printf '# Optional: a YouTube Data API key enables a full sync of every video.\n# YOUTUBE_API_KEY=\n' > /etc/spiritedpairs.env
  chmod 600 /etc/spiritedpairs.env
fi

echo "==> Installing the auto-update timer (every 15 minutes)"
sed "s/__USER__/$RUN_USER/" "$APP_DIR/deploy/spiritedpairs-update.service" > /etc/systemd/system/spiritedpairs-update.service
cp "$APP_DIR/deploy/spiritedpairs-update.timer" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now spiritedpairs-update.timer
systemctl start spiritedpairs-update.service

echo "==> Configuring Caddy web server"
if [[ -f /etc/caddy/Caddyfile && ! -f /etc/caddy/Caddyfile.orig ]]; then
  cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.orig
fi
cp "$APP_DIR/deploy/Caddyfile" /etc/caddy/Caddyfile
systemctl enable caddy
systemctl restart caddy

IP="$(hostname -I | awk '{print $1}')"
echo
echo "Done. Open http://$IP:8080 from a computer on your network."
echo "Update log:  journalctl -u spiritedpairs-update -n 30"
echo "Next step:   put it online with Cloudflare Tunnel (see README.md)."
