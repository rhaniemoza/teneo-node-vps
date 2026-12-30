#!/usr/bin/env python3
"""Kirim link pairing Teneo fresh ke Telegram Bos + simpan ke status.json.

Link dibaca dari stdin agar tidak tampil di argumen proses.
"""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent


def load_env() -> dict:
    env = {}
    for line in (BASE / ".env").read_text().splitlines():
        line = line.strip()
        if line and "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            env[k] = v.strip().strip('"').strip("'")
    return env


def main() -> int:
    link = sys.stdin.read().strip()
    if not link.startswith("http"):
        print("link pairing tidak valid", file=sys.stderr)
        return 2
    env = load_env()
    token = env["TELEGRAM_BOT_TOKEN"]
    chat_id = int(env["TELEGRAM_ALLOWED_CHAT_IDS"].split(",")[0])

    status_path = BASE / "status.json"
    status = json.loads(status_path.read_text())
    status["pairing_links"] = [link]
    status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2))

    text = (
        "Pairing Teneo node 2 (Railway) bre, cepat sebelum expired:\n"
        f"{link}\n\n"
        "Buka dari HP/aplikasi Teneo, jangan dari laptop."
    )
    data = json.dumps({"chat_id": chat_id, "text": text}).encode()
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=data,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            d = json.load(r)
    except urllib.error.HTTPError as e:
        print("sendMessage FAIL", e.code, json.load(e).get("description"))
        return 1
    print("sendMessage ok", d.get("ok"), "message_id", d.get("result", {}).get("message_id"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
