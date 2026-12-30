#!/usr/bin/env bash
# Entrypoint Railway: jalankan N node Teneo Beacon (default 2),
# tiap node lewat IP residensial Webshare Singapore sendiri (proxychains4).
# 1 node = 1 pairing = 1 sticky session = 1 IP residensial.
# Link pairing dicetak ke log Railway saja — script ini TIDAK membuka link itu.
# Kredensial hanya dari environment Railway Variables, tidak pernah dicetak.
set -u

NODES="${NODES:-2}"
PROXY_HOST="${PROXY_HOST:-p.webshare.io}"
PROXY_PORT="${PROXY_PORT:-80}"
PROXY_COUNTRY="${PROXY_COUNTRY:-sg}"
NODE_BASE="${NODE_BASE:-/data}"

if [ -z "${PROXY_USER:-}" ] || [ -z "${PROXY_PASS:-}" ]; then
  echo "[railway] ERROR: PROXY_USER dan PROXY_PASS wajib diisi di Railway Variables." >&2
  exit 1
fi

# proxychains menolak hostname di baris proxy pertama: resolve ke IP numerik.
PROXY_IP="$(getent hosts "$PROXY_HOST" | awk '{print $1}' | head -n 1)"
if [ -z "$PROXY_IP" ]; then
  echo "[railway] ERROR: gagal resolve $PROXY_HOST" >&2
  exit 1
fi
echo "[railway] gateway $PROXY_HOST -> $PROXY_IP:$PROXY_PORT, negara=$PROXY_COUNTRY, nodes=$NODES"

PIDS=""
cleanup() {
  echo "[railway] berhenti, mematikan node..."
  # shellcheck disable=SC2086
  kill $PIDS 2>/dev/null || true
  exit 0
}
trap cleanup TERM INT

run_node() {
  n="$1"
  dir="$NODE_BASE/node-$n"
  mkdir -p "$dir/home"
  conf="$dir/proxychains.conf"
  # Webshare: username <user>-<negara>-<nomor session>; session beda = IP beda.
  # Session numerik tetap (sticky), JANGAN pakai -rotate (IP ganti tiap request).
  session=$((1000 + n))
  user="${PROXY_USER}-${PROXY_COUNTRY}-${session}"
  # Direct proxy per node bila diisi: PROXY1_HOST/PORT, PROXY2_HOST/PORT.
  eval "direct_host=\${PROXY${n}_HOST:-}"
  eval "direct_port=\${PROXY${n}_PORT:-}"
  proxy_ip="$PROXY_IP"; proxy_port="$PROXY_PORT"
  if [ -n "$direct_host" ]; then proxy_ip="$direct_host"; proxy_port="$direct_port"; user="$PROXY_USER"; fi
  umask 077
  cat > "$conf" <<EOF
strict_chain
proxy_dns
tcp_read_time_out 15000
tcp_connect_time_out 8000
[ProxyList]
http $proxy_ip $proxy_port $user $PROXY_PASS
EOF
  chmod 600 "$conf"

  # Tes IP keluar node ini (tanpa mencetak kredensial).
  echo "[node-$n] tes IP residensial..."
  proxychains4 -q -f "$conf" curl -s --max-time 20 https://ipinfo.io/json \
    | sed "s/^/[node-$n] exit /" || echo "[node-$n] tes IP gagal, node tetap dicoba jalan"

  while true; do
    echo "[node-$n] start teneo-beacon (pairing link akan muncul di log ini bila belum pairing)"
    HOSTNAME="linux-node-$n-$(head -c4 /dev/urandom | od -An -tx1 | tr -d " ")" HOME="$dir/home" XDG_CONFIG_HOME="$dir/home/.config" XDG_DATA_HOME="$dir/home/.local/share" \
      proxychains4 -q -f "$conf" /usr/local/bin/teneo-beacon --quiet 2>&1 \
      | sed -u "s/^/[node-$n] /"
    echo "[node-$n] beacon keluar, restart 10 detik..."
    sleep 10
  done
}

i=1
while [ "$i" -le "$NODES" ]; do
  run_node "$i" &
  PIDS="$PIDS $!"
  i=$((i + 1))
done

# shellcheck disable=SC2086
wait $PIDS
