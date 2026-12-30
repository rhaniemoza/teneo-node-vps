#!/bin/bash
# Supervisor anti-crash: bot yang exit/error dihidupkan lagi otomatis.
cd "$(dirname "$0")" || exit 1
while true; do
  set -a
  . ./.env
  set +a
  python3 bot.py >>bot.log 2>&1
  echo "[$(date '+%Y-%m-%dT%H:%M:%S')] Bot exit, restart dalam 5 detik." >>bot.log
  sleep 5
done
