#!/usr/bin/env bash
set -e

APP_DIR="/home/ardan/schoolstore"
SESSION_NAME="schoolstore-session"
START_CMD="source venv/bin/activate && python run.py"

cd "$APP_DIR"

# Tarik kode terbaru
git fetch origin main
git reset --hard origin/main

# Aktifkan venv & install dependensi
source venv/bin/activate
pip install -r requirements.txt

# Jalankan migrasi database jika memakai Flask-Migrate (opsional)
if [ -d "migrations" ]; then
  flask db upgrade || true
fi

# Kelola sesi tmux
if tmux has-session -t "$SESSION_NAME" 2>/dev/null; then
  echo "Restarting process inside existing tmux session: $SESSION_NAME"
  tmux send-keys -t "$SESSION_NAME" C-c
  sleep 2
  tmux send-keys -t "$SESSION_NAME" "$START_CMD" C-m
else
  echo "Creating new tmux session: $SESSION_NAME"
  tmux new-session -d -s "$SESSION_NAME" "$START_CMD"
fi

echo "Deployment finished."