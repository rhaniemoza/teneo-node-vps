#!/usr/bin/env python3
"""Sinkron otomatis Railway -> status.json + notif Telegram.

Polling GraphQL Railway tiap 60 detik untuk 2 service Teneo:
- deployment aktif + log terbaru tiap service
- parse earning / pairing / exit IP dari log
- update status.json (menu bot jadi live)
- kirim Telegram otomatis: pairing fresh, earning nyala, disconnect

Token Railway account/workspace dari env RAILWAY_API_TOKEN.
Token bot + chat ID dari .env di folder ini.
"""
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent
import os

PROJECT_ID = os.environ["RAILWAY_PROJECT_ID"]
ENV_ID = os.environ["RAILWAY_ENVIRONMENT_ID"]
SERVICES = [
    ("Node 1 (teneo-node-vps)", os.environ["RAILWAY_SERVICE1_ID"]),
    ("Node 2 (teneo-node-vps-2)", os.environ["RAILWAY_SERVICE2_ID"]),
]
RAILWAY_API_TOKEN = os.environ["RAILWAY_API_TOKEN"]
WIB = timezone(timedelta(hours=7))
PAIR_RE = re.compile(r"https://hub\.teneo\.pro/pair\?code=([A-Z0-9]+)")


def load_env():
    env = {}
    for line in (BASE / ".env").read_text().splitlines():
        line = line.strip()
        if line and "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            env[k] = v.strip().strip('"').strip("'")
    return env


ENV = load_env()
BOT_TOKEN = ENV["TELEGRAM_BOT_TOKEN"]
CHAT_ID = int(ENV["TELEGRAM_ALLOWED_CHAT_IDS"].split(",")[0])


def gql(query, variables=None):
    data = json.dumps({"query": query, "variables": variables or {}}).encode()
    req = urllib.request.Request(
        "https://backboard.railway.com/graphql/v2",
        data=data,
        headers={"Content-Type": "application/json", "User-Agent": "teneo-telegram-sync/1.0"},
    )
    req.add_header("Authorization", f"Bearer {RAILWAY_API_TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        raise RuntimeError(json.dumps(body["errors"])[:400])
    return body["data"]


def telegram(text):
    data = json.dumps({"chat_id": CHAT_ID, "text": text}).encode()
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        data=data,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r).get("ok")


def latest_deployment(service_id):
    q = """query($input: DeploymentListInput!) {
      deployments(input: $input, first: 1) {
        edges { node { id status createdAt } }
      }
    }"""
    data = gql(q, {"input": {"projectId": PROJECT_ID, "environmentId": ENV_ID, "serviceId": service_id}})
    edges = data["deployments"]["edges"]
    return edges[0]["node"] if edges else None


def deployment_logs(deployment_id, limit=120):
    q = """query($id: String!, $limit: Int!) {
      deploymentLogs(deploymentId: $id, limit: $limit) { timestamp message severity }
    }"""
    return gql(q, {"id": deployment_id, "limit": limit})["deploymentLogs"]


def parse_node(logs):
    """Tentukan earning/pairing/exit dari log terbaru (urutan kronologis)."""
    earning = None
    pairing_link = None
    exit_ip = None
    relay = None
    for log in logs:
        msg = log.get("message", "")
        m = PAIR_RE.search(msg)
        if m:
            pairing_link = m.group(0)
            earning = False
        if "earning=true" in msg:
            earning = True
            pairing_link = None
        if "earning=false" in msg:
            earning = False
        if "relay" in msg.lower() and "connected" in msg.lower():
            relay = "Connected"
        ip = re.search(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b", msg)
        if ip and ("exit" in msg.lower() or "singapore" in msg.lower() or '"ip"' in msg):
            exit_ip = ip.group(1)
    return earning, pairing_link, exit_ip, relay


def sync_once(state):
    status_path = BASE / "status.json"
    status = json.loads(status_path.read_text())
    nodes = []
    pairing_links = []
    for name, service_id in SERVICES:
        dep = latest_deployment(service_id)
        if not dep:
            raise RuntimeError(f"deployment {name} tidak ditemukan")
        logs = deployment_logs(dep["id"])
        earning, pairing_link, exit_ip, relay = parse_node(logs)
        old = state.get(name, {})
        if pairing_link and pairing_link != old.get("pairing_link"):
            telegram(
                f"Pairing {name} bre, cepat sebelum expired:\n{pairing_link}\n\n"
                "Buka dari HP/aplikasi Teneo, jangan dari laptop."
            )
            print(f"[{datetime.now(WIB):%H:%M:%S}] pairing {name} terkirim Telegram", flush=True)
        if earning is not None and old.get("earning") is not None and earning != old["earning"]:
            telegram(
                f"{'✅' if earning else '⚠️'} {name} "
                f"{'earning NYALA' if earning else 'DISCONNECT / tidak earning'} bre."
            )
            print(f"[{datetime.now(WIB):%H:%M:%S}] notif {name} earning={earning}", flush=True)
        state[name] = {"earning": earning, "pairing_link": pairing_link}
        if pairing_link:
            pairing_links.append(pairing_link)
        nodes.append({
            "name": name,
            "earning": bool(earning),
            "earning_rate": None,
            "exit_ip": exit_ip,
            "ip_validated": bool(earning),
            "location": "Singapore, SG",
            "relay_status": relay or ("Connected" if earning else "Pairing required"),
            "deployment_status": dep["status"],
        })
    running = sum(1 for n in nodes if n["earning"])
    status.update({
        "updated_at": datetime.now(WIB).strftime("%Y-%m-%d %H:%M WIB"),
        "note": f"Live otomatis dari log Railway: {running} dari 2 node earning.",
        "earning_note": f"{running} dari 2 node earning (log Railway). Rate belum tampil di log.",
        "relay_status": f"{running} node Connected",
        "service": "teneo-node-vps + teneo-node-vps-2 (2 container)",
        "nodes": nodes,
        "pairing_links": pairing_links,
    })
    status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2))
    print(f"[{datetime.now(WIB):%H:%M:%S}] sync OK {running}/2 earning", flush=True)
    return state


def main():
    state = {}
    print(f"[{datetime.now(WIB).isoformat(timespec='seconds')}] railway_sync jalan, polling 60 detik.", flush=True)
    while True:
        try:
            state = sync_once(state)
        except Exception as exc:  # jangan crash
            print(f"sync error: {exc}", file=sys.stderr, flush=True)
        time.sleep(60)


if __name__ == "__main__":
    main()
