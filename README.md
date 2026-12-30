# Teneo Node Railway — Webshare Singapore

Deploy node Teneo Beacon di Railway, IP residensial Webshare Singapore khusus node.
Satu container/service per node/IP agar nama perangkat di aplikasi berbeda,
masing-masing dengan Volume `/data` sendiri agar pairing persisten melewati redeploy.

## Railway Variables (tiap service)

```text
PROXY_USER, PROXY_PASS, NODES=1, PROXY_COUNTRY=sg
PROXY1_HOST, PROXY1_PORT   (service node 1: direct proxy Singapore)
PROXY2_HOST, PROXY2_PORT   (service node 2: direct proxy Singapore)
```

Traffic node lewat proxychains + Webshare, bukan bandwidth IP Railway.

## Deploy

1. Railway → New Project → Deploy from GitHub repo ini.
2. Buat satu service per node/IP dari repo yang sama, pasang Volume di `/data`.
3. Isi Variables di atas (`NODES=1` per service).
4. Deploy, buka Deploy Logs, ambil pairing code tiap node (valid 300 detik).
5. Pairing di hub.teneo.pro dari HP, cek log `earning=true`, IP validated, relay Connected.

Untuk banyak node sekaligus dalam satu container, `generate-containers.py`
membuat `docker-compose.yml` dengan satu container per IP.

## Bot Telegram otomatis

Folder `telegram-bot/` berisi bot monitoring anti-crash + sinkron otomatis:

- `bot.py` — menu Status/Earning/Sync/Node/Pairing, hanya chat ID yang diizinkan.
- `railway_sync.py` — polling log Railway tiap 60 detik, memperbarui `status.json`,
  dan mengirim notifikasi Telegram otomatis saat pairing fresh muncul,
  earning menyala, atau node disconnect.
- `run-bot.sh` / `run-sync.sh` — supervisor anti-crash (restart otomatis 5 detik).
- `send_pairing.py` — kirim link pairing manual ke Telegram (link dari stdin).

Salin `telegram-bot/.env.example` menjadi `.env`, isi token bot, chat ID,
token API Railway (account/workspace), dan ID project/environment/service.
Jangan pernah commit `.env` atau kredensial apa pun.
