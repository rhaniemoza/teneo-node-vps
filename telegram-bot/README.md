# Bot Telegram Monitoring Teneo Railway

Bot Telegram profesional dengan menu inline modern untuk memantau **2 node Teneo Railway Singapore**: status sistem, earning, sync, detail node, dan bantuan.

Bot memakai Python standar saja. Tidak perlu `pip install`.

## Menu

- **📊 Status** — platform, service, region, jumlah node, relay.
- **⚡ Earning** — rate, total fragments, epoch, earning tiap node.
- **🔄 Sync** — status sync, multiplier, streak, jadwal sync.
- **🖥 Node** — lokasi, exit IP, earning, relay, dan validasi IP tiap node.
- **❓ Bantuan** — daftar perintah.

Perintah yang tersedia:

```text
/start
/status
/earning
/sync
/node
/help
```

## Cara jalan

1. Buat bot lewat **@BotFather** di Telegram dan ambil tokennya.
2. Jangan tulis token asli di file, GitHub, atau chat. Isi lewat environment variable.
3. Jalankan dari folder ini:

```bash
cd ~/workspace/projects/teneo-telegram-bot
TELEGRAM_BOT_TOKEN='token-dari-BotFather' python3 bot.py
```

4. Buka bot di Telegram, lalu kirim `/start`.

## Batasi pengguna bot

Disarankan hanya chat tertentu yang boleh memakai bot. Isi chat ID yang diizinkan, pisahkan dengan koma bila lebih dari satu:

```bash
TELEGRAM_BOT_TOKEN='token-dari-BotFather' \
TELEGRAM_ALLOWED_CHAT_IDS='123456789' \
python3 bot.py
```

Bila `TELEGRAM_ALLOWED_CHAT_IDS` kosong, semua pengguna yang menemukan bot bisa membuka menu status.

## Update data tanpa restart

Bot membaca ulang `status.json` setiap menu dibuka. Proses lain cukup memperbarui file itu, misalnya:

- `updated_at`
- `earning_rate`
- `total_fragments`
- `epoch`
- `sync_status`
- `sync_multiplier`
- `last_sync_at`
- `next_sync_at`
- `nodes[].earning`
- `nodes[].relay_status`

Gunakan `null` untuk data yang belum terverifikasi. Bot akan menampilkan **“Belum tersedia”**, bukan mengarang angka.

Lokasi file status juga bisa diganti:

```bash
TENEO_STATUS_PATH='/path/status.json' \
TELEGRAM_BOT_TOKEN='token-dari-BotFather' \
python3 bot.py
```

## Cek lokal

Tanpa token dan tanpa mengirim pesan:

```bash
python3 bot.py --check
python3 -m py_compile bot.py
python3 -m json.tool status.json >/dev/null
```

## Catatan keamanan

- Token hanya lewat `TELEGRAM_BOT_TOKEN`.
- Jangan commit token ke repo.
- Bot ini hanya membaca `status.json`; bot tidak mengubah node, proxy, Railway, atau akun Teneo.
- Notifikasi otomatis aktif: bot memantau `status.json` tiap 15 detik dan mengirim pesan ke semua `TELEGRAM_ALLOWED_CHAT_IDS` bila `earning` atau connect (`connected`/`relay_status`) node berubah true↔false. Baseline awal tidak dikirim agar tidak spam; state terakhir disimpan di `.monitor-state.json` supaya perubahan saat bot mati tetap terdeteksi sesudah restart. Interval bisa diubah lewat `TENEO_MONITOR_INTERVAL_SECONDS` (minimum 5). Bila `TELEGRAM_ALLOWED_CHAT_IDS` kosong, notifikasi tidak dikirim ke siapa pun.
