# Teneo Beacon node di Railway — 2 node, IP residensial Webshare Singapore.
# Kredensial proxy TIDAK ada di image; isi lewat Railway Variables (PROXY_USER/PROXY_PASS).
FROM debian:bookworm-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      proxychains4 curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL -o /usr/local/bin/teneo-beacon https://github.com/TeneoProtocolAI/teneo-beacon-cli/releases/download/cli-v0.7.0/teneo-beacon-x86_64 && chmod +x /usr/local/bin/teneo-beacon && ls -lh /usr/local/bin/teneo-beacon

COPY railway-entrypoint.sh /usr/local/bin/railway-entrypoint.sh
RUN chmod +x /usr/local/bin/railway-entrypoint.sh \
 && mkdir -p /data

# Default: 2 node, Webshare Singapore. PROXY_USER/PROXY_PASS wajib dari Variables.
ENV NODES=2 \
    PROXY_PROVIDER=webshare \
    PROXY_HOST=p.webshare.io \
    PROXY_PORT=80 \
    PROXY_COUNTRY=sg \
    NODE_BASE=/data

ENTRYPOINT ["/usr/local/bin/railway-entrypoint.sh"]
