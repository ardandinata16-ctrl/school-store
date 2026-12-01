#!/usr/bin/env bash
set -e

APP_DIR="/home/ardan/schoolstore"
SESSION_NAME="schoolstore-session"

cd "$APP_DIR"

git fetch origin main
git reset --hard origin/main

# Buat venv jika belum ada, lalu install dependensi ke dalam venv
if [ ! -d "venv" ]; then
  python3 -m venv venv
fi
./venv/bin/pip install --upgrade pip
./venv/bin/pip install -r requirements.txt

# Jalankan migrasi database jika folder migrations ada
if [ -d "migrations" ]; then
  set -a
  [ -f ".env" ] && . ./.env
  set +a
  ./venv/bin/flask db upgrade || true
fi

unset TMUX || true

START_CMD="cd '$APP_DIR' && set -a && [ -f .env ] && . ./.env && set +a && exec '$APP_DIR/venv/bin/python' '$APP_DIR/run.py'"

# Kelola sesi tmux (bersihkan sesi lama jika ada, lalu buat baru)
if tmux has-session -t "$SESSION_NAME" 2>/dev/null; then
  echo "Stopping existing tmux session: $SESSION_NAME"
  tmux kill-session -t "$SESSION_NAME"
fi

echo "Creating new tmux session: $SESSION_NAME"
tmux new-session -d -s "$SESSION_NAME" "bash -c \"$START_CMD; CODE=\\\$?; echo ''; echo '--- Process exited with code: '\$CODE' ---'; exec bash\""
sleep 2
tmux has-session -t "$SESSION_NAME"