# Teneo Node Railway — Webshare Singapore

Deploy 2 node Teneo Beacon di Railway, IP residensial Webshare Singapore khusus node.

## Railway Variables
PROXY_USER, PROXY_PASS, NODES=2, PROXY_COUNTRY=sg
PROXY1_HOST, PROXY1_PORT, PROXY2_HOST, PROXY2_PORT (direct proxy Singapore dari Webshare)

## Deploy
1. Railway New Project, Deploy from GitHub repo ini.
2. Isi Variables di atas.
3. Deploy, buka Deploy Logs, ambil pairing code tiap node.
4. Pairing di hub.teneo.pro, cek log earning=true IP validated.

Traffic node lewat proxychains + Webshare, bukan IP Railway.

## Container per node
Satu container per node/IP, hostname berbeda otomatis.
