#!/usr/bin/env bash
set -e

APP_DIR="/home/ardan/schoolstore"
cd "$APP_DIR"

git fetch origin main
git reset --hard origin/main

if [ ! -d "venv" ]; then
  python3 -m venv venv
fi
./venv/bin/pip install --upgrade pip
./venv/bin/pip install -r requirements.txt

set -a
[ -f ".env" ] && . ./.env
set +a

if [ -d "migrations" ]; then
  ./venv/bin/flask db upgrade
fi

mkdir -p "$APP_DIR/logs"
pkill -f "$APP_DIR/venv/bin/python $APP_DIR/run.py" || true

setsid "$APP_DIR/venv/bin/python" "$APP_DIR/run.py" >> "$APP_DIR/logs/app.log" 2>&1 < /dev/null &
sleep 2

ss -tulpn | grep 5000
