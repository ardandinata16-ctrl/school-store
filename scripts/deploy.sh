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

START_CMD="$APP_DIR/venv/bin/python $APP_DIR/run.py"

if tmux has-session -t "$SESSION_NAME" 2>/dev/null; then
  tmux send-keys -t "$SESSION_NAME" C-c
  sleep 2
  tmux send-keys -t "$SESSION_NAME" "$START_CMD" C-m
else
  tmux new-session -d -s "$SESSION_NAME" "$START_CMD"
fi