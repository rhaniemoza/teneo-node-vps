# Teneo Node VPS

Node Teneo Beacon di VPS Linux, trafik node saja lewat IP residensial Crawlproxies memakai proxychains4. Aplikasi lain di VPS tidak lewat proxy ini.

Status terverifikasi 30 Des 2026: pairing berhasil, `earning=true`, `IP validated`, exit Panama (pool acak, plan Residential tanpa targeting negara).

> Repo private. Kredensial proxy, `.env` asli, dan data login/pairing Teneo TIDAK disimpan di repo. Clone saja belum cukup: isi `.env` sendiri dan pairing Teneo sekali di mesin baru.

## Syarat

- VPS Linux x86_64, akses sudo
- Akun Teneo (login Hub untuk pairing)
- Plan proxy residensial aktif + username/password proxy
- Bandwidth proxy cukup (node memakai bandwidth terus)

## Instalasi dari awal

### 1. Clone repo

Repo private, login GitHub dulu:

```bash
git clone https://github.com/rhaniemoza/teneo-node-vps.git
cd teneo-node-vps
```

### 2. Install Teneo Beacon + proxychains4

```bash
curl -sSL https://github.com/TeneoProtocolAI/teneo-beacon-cli/releases/latest/download/install.sh | bash
sudo apt-get update && sudo apt-get install -y proxychains4 curl
teneo-beacon --version
```

### 3. Siapkan folder node

```bash
sudo mkdir -p /data/teneo-node
sudo chown "$USER" /data/teneo-node
cp .env.example .env
cp proxychains.conf.example proxychains.conf
cp run.sh.example /data/teneo-node/run.sh
chmod 700 /data/teneo-node/run.sh
```

### 4. Isi .env

Edit `.env`, isi username/password proxy sendiri:

```bash
PROXY_HOST=res.crawlproxies.com
PROXY_PORT=6969
PROXY_USER=isi_username_proxy
PROXY_PASS=isi_password_proxy
PROXY_SESSION=teneo1
PROXY_STICKY_SECONDS=1800
```

`.env` sudah masuk `.gitignore`, jangan commit.

### 5. Isi proxychains.conf

Proxychains menolak hostname di baris proxy pertama, resolve dulu ke IP numerik:

```bash
getent hosts res.crawlproxies.com
```

Edit `proxychains.conf`, ganti `0.0.0.0`, `USERNAME`, `PASSWORD`.
Username sticky contoh: `USERNAME-session-teneo1-time-1800`

```text
strict_chain
proxy_dns
tcp_read_time_out 15000
tcp_connect_time_out 8000
[ProxyList]
http <IP-gateway-numerik> 6969 <user-session-teneo1-time-1800> <password>
```

Lalu:

```bash
chmod 600 proxychains.conf .env
cp proxychains.conf /data/teneo-node/proxychains.conf
chmod 600 /data/teneo-node/proxychains.conf
```

### 6. Tes IP residensial

```bash
proxychains4 -q -f /data/teneo-node/proxychains.conf curl -s https://ipinfo.io/json
```

Pastikan IP keluar bukan IP VPS dan negaranya sesuai pool proxy.

### 7. Jalankan node + pairing

```bash
nohup /data/teneo-node/run.sh > /data/teneo-node/beacon.log 2>&1 &
tail -f /data/teneo-node/beacon.log
```

Log menampilkan link pairing `https://hub.teneo.pro/pair?code=XXXXXX` (berlaku ±5 menit). Buka link, login akun Teneo, konfirmasi pairing.

### 8. Verifikasi earning

Di log harus muncul:

```text
[profile] email@contoh.com stale=false
[relay] status=Connected
[config-points] eligible=true earning=true reason=IP validated
```

Cek proses:

```bash
ps aux | grep '[t]eneo-beacon'
tail -n 30 /data/teneo-node/beacon.log
```


### Pengaturan .env paralel

| Variabel | Contoh | Keterangan |
|---|---|---|
| `PROXY_HOST` | `res.crawlproxies.com` | Gateway proxy |
| `PROXY_PORT` | `6969` | Port HTTP proxy |
| `PROXY_USER` | `abc123-residential` | Username dasar, tanpa suffix session |
| `PROXY_PASS` | `password_proxy` | Password proxy, jangan commit |
| `PROXY_SESSION` | `teneo1` | Session mode 1 node |
| `PROXY_STICKY_SECONDS` | `1800` | Sticky IP 30 menit |
| `NODES` | `5` | Jumlah node/IP paralel |
| `NODE_BASE` | `/data/teneo-node` | Folder induk node |

Format `.env`: `NAMA=nilai`, tanpa spasi, tanpa tanda kutip. Script otomatis membuat username per node: `<PROXY_USER>-session-teneo1-time-1800`, `teneo2`, dst. Jadi `PROXY_USER` cukup username dasar.

Contoh 5 IP paralel:

```bash
cp .env.example .env
nano .env
# isi PROXY_USER, PROXY_PASS, NODES=5
chmod 600 .env
chmod +x setup-parallel.sh run-parallel.sh
./run-parallel.sh start
./run-parallel.sh status
./run-parallel.sh logs 1
```

Pairing: tiap node keluar link sendiri di `node-1/beacon.log` s.d. `node-5/beacon.log`, konfirmasi satu-satu dari satu HP/akun Teneo sama. Pairing awal tidak disconnect.


### Format tiap provider proxy

Format username **beda tiap provider**, script menyesuaikan dari `PROXY_PROVIDER`:

| Provider | Host:Port | Username per node | Negara |
|---|---|---|---|
| Crawlproxies | `res.crawlproxies.com:6969` | `<user>-session-teneo1-time-1800` | Pool acak, tanpa targeting |
| Webshare | `p.webshare.io:80` | `<user>-id-1001` | Kode negara di username, contoh `id`/`sg`/`us` |

Contoh `.env` Webshare 5 IP Indonesia:

```bash
PROXY_PROVIDER=webshare
PROXY_COUNTRY=id
PROXY_HOST=p.webshare.io
PROXY_PORT=80
PROXY_USER=username_webshare
PROXY_PASS=password_webshare
NODES=5
```

Node jadi session `1001` s.d. `1005`, tiap session IP sticky sendiri. Jangan pakai `-rotate` untuk node, IP ganti tiap request.

Catatan Webshare Bos: plan disuspend 29 Des 2026 karena bandwidth 1 GB terlampaui, upgrade dulu sebelum dipakai.

## Catatan penting

- Env `HTTPS_PROXY` saja tidak cukup: relay WebSocket bisa bocor IP datacenter dan ditolak `VPN detected / Residential IP required`. Proxychains merutekan semua TCP node.
- Plan Residential biasa: IP pool acak dunia, tanpa targeting negara, sticky maks ±30 menit per session.
- Mau negara tertentu (Indonesia/Singapura): perlu plan Premium/Private dengan targeting.
- VPS free plan bisa auto-pause/cooldown, node ikut berhenti sampai VPS resume.
- Bandwidth proxy habis = node berhenti earning. Pantau sisa bandwidth di dashboard proxy.
- Ganti password proxy bila pernah terkirim di chat.

## File repo

- `.env.example` — contoh variabel, salin ke `.env`
- `proxychains.conf.example` — contoh routing proxy
- `run.sh.example` — contoh script jalan node
- `INSTALL.md` — ringkasan install
- `.gitignore` — `.env`, `proxychains.conf`, log tidak ikut commit
