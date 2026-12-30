#!/bin/bash
# Supervisor sinkron Railway -> Telegram, anti-crash.
cd "$(dirname "$0")" || exit 1
while true; do
  python3 railway_sync.py >>sync.log 2>&1
  echo "[$(date '+%Y-%m-%dT%H:%M:%S')] railway_sync exit, restart 5 detik." >>sync.log
  sleep 5
done
