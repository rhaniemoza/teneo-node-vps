# Node Teneo di Railway — 2 node, Webshare Singapore

Adaptasi Railway dari repo ini. IP residensial khusus node Teneo saja,
aplikasi lain tidak lewat proxy ini.

## Cara kerja

- `Dockerfile` install `teneo-beacon` resmi + `proxychains4`.
- `railway-entrypoint.sh` menjalankan **2 node** paralel.
  1 node = 1 pairing = 1 sticky session Webshare = 1 IP residensial Singapore.
  Session node-1 `1001`, node-2 `1002` (username `<user>-sg-1001` / `<user>-sg-1002`).
- Link pairing tiap node dicetak ke **log Railway** (`[node-1] ...`, `[node-2] ...`).
  Script tidak membuka link itu; buka manual dari HP/laptop, login akun Teneo,
  konfirmasi pairing satu per satu. Link berlaku ±5 menit; kalau kedaluwarsa,
  restart service untuk dapat link baru.
- Data pairing tersimpan di `/data/node-N/home`. Pasang **Railway Volume**
  mount ke `/data` supaya pairing tidak hilang saat redeploy/restart.
  Tanpa volume, tiap redeploy harus pairing ulang.

## Railway Variables (wajib)

| Variabel | Nilai | Keterangan |
|---|---|---|
| `PROXY_USER` | username Webshare | tanpa suffix negara/session |
| `PROXY_PASS` | password Webshare | jangan commit ke repo |
| `NODES` | `2` | jumlah node (default 2) |
| `PROXY_COUNTRY` | `sg` | Singapore (default sg) |
| `PROXY_HOST` | `p.webshare.io` | default |
| `PROXY_PORT` | `80` | default |

## Deploy

1. Railway → New Project → Deploy from GitHub repo `rhaniemoza/teneo-node-vps`
   (beri Railway GitHub App akses hanya repo ini).
2. Isi Variables di atas.
3. (Disarankan) Tambah Volume, mount path `/data`.
4. Deploy, buka Logs, ambil 2 link pairing, konfirmasi dari akun Teneo.
5. Verifikasi log: `[config-points] eligible=true earning=true reason=IP validated`
   dan exit IP negara SG pada baris `[node-N] exit`.

## Catatan

- Bandwidth Webshare terpakai terus oleh 2 node; pantau kuota plan.
- Jangan pakai mode `-rotate` Webshare: IP ganti tiap request, node tidak stabil.
- Kredensial proxy, `.env` asli, dan data pairing tidak disimpan di repo.
