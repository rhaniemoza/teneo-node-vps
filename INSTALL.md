# Install

1. Install Beacon: curl -sSL https://github.com/TeneoProtocolAI/teneo-beacon-cli/releases/latest/download/install.sh | bash
2. apt install proxychains4
3. Resolve gateway proxy ke IP numerik (proxychains menolak hostname di baris pertama).
4. Isi proxychains.conf (chmod 600), jalankan run.sh, buka link pairing, login Hub, konfirmasi.
5. Verifikasi log: earning=true, IP validated.

Catatan: env HTTPS_PROXY saja tidak cukup, relay WebSocket bocor IP datacenter dan ditolak VPN detected. Proxychains merutekan semua TCP node.
