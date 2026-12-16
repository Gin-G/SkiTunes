#!/bin/bash
# Deploy SkiTunes on the Oracle VM (skimoviesongs.com) without touching its data.
#
#   ./rebuild.sh install       one-time: install the systemd unit and enable it on boot
#   ./rebuild.sh deploy <ref>  back up the DB, check out <ref>, update deps, restart
#   ./rebuild.sh restart       just restart the app
#   ./rebuild.sh status        service state + a request through nginx
#
# The app runs as the systemd service `skitunes` (config/skitunes.service), so it
# comes back by itself after reboots. Secrets come from /etc/skitunes.env.
#
# WARNING: the VM's SQLite DB uses the old schema ("Ski Movie Tunes Info",
# movie_details, Users). Code on main after January 2025 expects the new schema
# (movies/songs + Flask-Migrate) and will NOT work against it. Deploy an explicit
# ref you know matches the DB; the VM has been running 866bc81.
set -euo pipefail

REPO="$HOME/SkiTunes"
APP="$REPO/skitunes"
VENV="$APP/skitunes"
DB="$APP/instance/skitunes.db"
BACKUPS="$HOME/backups"

backup_db() {
    mkdir -p "$BACKUPS"
    local out="$BACKUPS/skitunes-$(date +%Y%m%d-%H%M%S).db"
    # sqlite online backup: safe while the app is running
    "$VENV/bin/python" -c "import sqlite3,sys; s=sqlite3.connect(sys.argv[1]); d=sqlite3.connect(sys.argv[2]); s.backup(d); d.close()" "$DB" "$out"
    echo "DB backed up to $out"
}

case "${1:-}" in
    install)
        [ -f /etc/skitunes.env ] || { echo "Create /etc/skitunes.env first (see config/skitunes.env.example)"; exit 1; }
        sudo cp "$REPO/config/skitunes.service" /etc/systemd/system/skitunes.service
        sudo systemctl daemon-reload
        sudo systemctl enable --now skitunes
        ;;
    deploy)
        ref="${2:?usage: rebuild.sh deploy <git ref>}"
        backup_db
        git -C "$REPO" fetch --quiet origin
        git -C "$REPO" checkout --quiet "$ref"
        "$VENV/bin/pip" install --quiet -r "$APP/requirements.txt"
        sudo systemctl restart skitunes
        sleep 3
        "$0" status
        ;;
    restart)
        sudo systemctl restart skitunes
        ;;
    status)
        systemctl --no-pager --lines=5 status skitunes || true
        curl -s -o /dev/null -w "local app: HTTP %{http_code}\n" http://127.0.0.1:8000/
        ;;
    *)
        sed -n '2,8p' "$0"
        exit 1
        ;;
esac
