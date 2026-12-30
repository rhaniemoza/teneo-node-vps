#!/bin/bash
# Buat config proxychains paralel: 1 node = 1 session sticky = 1 IP residensial
set -euo pipefail
cd "$(dirname "$0")"
[ -f .env ] || { echo "Buat .env dari .env.example dulu"; exit 1; }
set -a; . ./.env; set +a
NODES="${NODES:-3}"
BASE="${NODE_BASE:-/data/teneo-node}"
GATEWAY_IP="$(getent hosts "$PROXY_HOST" | awk '{print $1}' | head -1)"
[ -n "$GATEWAY_IP" ] || { echo "Gateway proxy tidak ter-resolve"; exit 1; }
mkdir -p "$BASE"
for i in $(seq 1 "$NODES"); do
  dir="$BASE/node-$i"; mkdir -p "$dir"
  case "${PROXY_PROVIDER:-crawlproxies}" in
    crawlproxies) user="${PROXY_USER}-session-teneo$i-time-${PROXY_STICKY_SECONDS:-1800}";;
    webshare) if [ -n "${PROXY_COUNTRY:-}" ]; then user="${PROXY_USER}-${PROXY_COUNTRY}-$((1000+i))"; else user="${PROXY_USER}-$((1000+i))"; fi;;
    *) echo "PROXY_PROVIDER tidak dikenal: $PROXY_PROVIDER"; exit 1;;
  esac
  cat > "$dir/proxychains.conf" <<EOF
strict_chain
proxy_dns
tcp_read_time_out 15000
tcp_connect_time_out 8000
[ProxyList]
http $GATEWAY_IP $PROXY_PORT $user $PROXY_PASS
EOF
  chmod 600 "$dir/proxychains.conf"
  cat > "$dir/run.sh" <<EOF
#!/bin/bash
export HOME="$dir"
exec proxychains4 -q -f "$dir/proxychains.conf" /usr/local/bin/teneo-beacon --quiet
EOF
  chmod 700 "$dir/run.sh"
  echo "node-$i siap session=teneo$i"
done
echo "Jalankan: ./run-parallel.sh start|stop|status|logs"
