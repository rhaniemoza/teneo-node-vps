#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
[ -f .env ] && { set -a; . ./.env; set +a; }
NODES="${NODES:-3}"; BASE="${NODE_BASE:-/data/teneo-node}"
case "${1:-status}" in
  start)
    ./setup-parallel.sh
    for i in $(seq 1 "$NODES"); do
      dir="$BASE/node-$i"
      if [ -f "$dir/beacon.pid" ] && kill -0 "$(cat "$dir/beacon.pid")" 2>/dev/null; then echo "node-$i sudah jalan"; continue; fi
      HOME="$dir" nohup "$dir/run.sh" > "$dir/beacon.log" 2>&1 &
      echo $! > "$dir/beacon.pid"; echo "node-$i start pid $!"
      sleep 3; grep -E "pair\?code|earning|Connected|VPN" "$dir/beacon.log" | tail -3 || true
    done;;
  stop)
    for i in $(seq 1 "$NODES"); do dir="$BASE/node-$i"; [ -f "$dir/beacon.pid" ] && kill "$(cat "$dir/beacon.pid")" 2>/dev/null && echo "node-$i stop" || true; done;;
  status)
    for i in $(seq 1 "$NODES"); do dir="$BASE/node-$i"; printf "node-%s " "$i"; if [ -f "$dir/beacon.pid" ] && kill -0 "$(cat "$dir/beacon.pid")" 2>/dev/null; then echo "AKTIF pid $(cat "$dir/beacon.pid")"; grep -E "earning=true|status=Connected" "$dir/beacon.log" | tail -1 || true; else echo "MATI"; fi; done;;
  logs) tail -n 30 "$BASE/node-${2:-1}/beacon.log";;
  *) echo "Pakai: $0 start|stop|status|logs [nomor]"; exit 1;;
esac
