#!/usr/bin/env bash
# Called by the systemd timer. Pulls config/design changes (if this folder is a
# git clone), then refreshes the video list.
set -u
cd "$(dirname "$0")/.."

if [[ -d .git ]] && git remote get-url origin >/dev/null 2>&1; then
  git pull --ff-only --quiet || echo "git pull failed; continuing with local files"
fi

exec python3 update.py
