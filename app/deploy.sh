#!/usr/bin/env bash
set -e

APP_DIR="/home/ardan/schoolstore"
SESSION_NAME="schoolstore-session"

cd "$APP_DIR"

git fetch origin main
git reset --hard origin/main

if [ ! -d "venv" ]; then
  python3 -m venv venv
fi
./venv/bin/pip install --upgrade pip
./venv/bin/pip install -r requirements.txt

if [ -d "migrations" ]; then
  set -a
  [ -f ".env" ] && . ./.env
  set +a
  ./venv/bin/flask db upgrade
fi

mkdir -p "$APP_DIR/logs"
unset TMUX || true
export TMPDIR=/tmp

cat << 'EOF' > "$APP_DIR/.run_app.sh"
#!/usr/bin/env bash
cd /home/ardan/schoolstore
set -a
[ -f .env ] && . ./.env
set +a
exec /home/ardan/schoolstore/venv/bin/python /home/ardan/schoolstore/run.py >> /home/ardan/schoolstore/logs/app.log 2>&1
EOF
chmod +x "$APP_DIR/.run_app.sh"

tmux kill-session -t "$SESSION_NAME" 2>/dev/null || true

if ! tmux new-session -d -s "$SESSION_NAME" "$APP_DIR/.run_app.sh" 2>"$APP_DIR/logs/tmux.err"; then
  echo "=== GAGAL MEMBUAT SESI TMUX ==="
  cat "$APP_DIR/logs/tmux.err" || true
  exit 1
fi

sleep 2
tmux ls
