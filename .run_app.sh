#!/usr/bin/env bash
cd /home/ardan/schoolstore
set -a
[ -f .env ] && . ./.env
set +a
exec /home/ardan/schoolstore/venv/bin/python /home/ardan/schoolstore/run.py >> /home/ardan/schoolstore/logs/app.log 2>&1
