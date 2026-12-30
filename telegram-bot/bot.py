#!/usr/bin/env python3
"""
Bot Telegram profesional untuk monitoring Teneo Railway.

Fitur:
- Long polling Telegram Bot API (tanpa library eksternal).
- Menu inline modern: Status, Earning, Sync, Node, Bantuan.
- Data dibaca ulang dari status.json setiap menu dibuka, jadi file bisa
  diperbarui proses lain tanpa restart bot.
- Token hanya dari environment variable TELEGRAM_BOT_TOKEN.

Jalankan:
    TELEGRAM_BOT_TOKEN='token-dari-BotFather' python3 bot.py

Cek lokal tanpa token dan tanpa jaringan:
    python3 bot.py --check
"""

from __future__ import annotations

import argparse
import html
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
STATUS_PATH = Path(os.getenv("TENEO_STATUS_PATH", BASE_DIR / "status.json"))
API_TIMEOUT_SECONDS = 35
POLL_TIMEOUT_SECONDS = 25


def load_status() -> dict[str, Any]:
    """Baca status.json. Kembalikan dict kosong bila file belum valid."""
    try:
        with STATUS_PATH.open("r", encoding="utf-8") as file:
            data = json.load(file)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def esc(value: Any, fallback: str = "Belum tersedia") -> str:
    if value is None or value == "":
        return html.escape(fallback)
    return html.escape(str(value))


def yes_no(value: Any) -> str:
    if value is True:
        return "Aktif"
    if value is False:
        return "Tidak aktif"
    return "Belum tersedia"


def status_icon(value: Any) -> str:
    if value is True:
        return "🟢"
    if value is False:
        return "🔴"
    return "🟡"


def nodes(status: dict[str, Any]) -> list[dict[str, Any]]:
    raw = status.get("nodes", [])
    if not isinstance(raw, list):
        return []
    return [item for item in raw if isinstance(item, dict)]


def header(status: dict[str, Any], title: str) -> str:
    project = esc(status.get("project"), "Teneo Railway")
    updated = esc(status.get("updated_at"))
    return (
        f"<b>{html.escape(title)}</b>\n"
        f"<i>{project}</i>\n"
        f"Update: <code>{updated}</code>\n"
        "────────────────────"
    )


def render_home(status: dict[str, Any]) -> str:
    node_list = nodes(status)
    earning_count = sum(1 for node in node_list if node.get("earning") is True)
    return (
        f"{header(status, '◆ TENEO MONITOR')}\n\n"
        f"{status_icon(earning_count == len(node_list) and bool(node_list))} "
        f"<b>{earning_count}/{len(node_list)} node earning</b>\n"
        f"🌏 Region: <b>{esc(status.get('region'), 'Singapore')}</b>\n"
        f"⚡ Earning: <b>{esc(status.get('earning_rate'))}</b>\n"
        f"🔄 Sync: <b>{esc(status.get('sync_status'))}</b>\n\n"
        "Pilih menu di bawah untuk detail."
    )


def render_status(status: dict[str, Any]) -> str:
    node_list = nodes(status)
    lines = [header(status, "📊 STATUS SISTEM"), ""]
    lines.append(f"Platform: <b>{esc(status.get('platform'), 'Railway')}</b>")
    lines.append(f"Service: <b>{esc(status.get('service'), 'teneo-node-vps')}</b>")
    lines.append(f"Region: <b>{esc(status.get('region'), 'Singapore')}</b>")
    lines.append(f"Node terdaftar: <b>{len(node_list)}</b>")
    lines.append(f"Earning aktif: <b>{sum(1 for n in node_list if n.get('earning') is True)}</b>")
    lines.append(f"Relay: <b>{esc(status.get('relay_status'))}</b>")
    note = status.get("note")
    if note:
        lines.extend(["", f"<i>{esc(note)}</i>"])
    return "\n".join(lines)


def render_earning(status: dict[str, Any]) -> str:
    lines = [header(status, "⚡ EARNING"), ""]
    lines.append(f"Rate saat ini: <b>{esc(status.get('earning_rate'))}</b>")
    lines.append(f"Total fragments: <b>{esc(status.get('total_fragments'))}</b>")
    lines.append(f"Epoch: <b>{esc(status.get('epoch'))}</b>")
    lines.append("")
    for index, node in enumerate(nodes(status), start=1):
        lines.append(
            f"{status_icon(node.get('earning'))} <b>{esc(node.get('name'), f'Node {index}')}</b> — "
            f"{yes_no(node.get('earning'))}"
        )
        lines.append(f"   Rate: {esc(node.get('earning_rate'))}")
    if status.get("earning_note"):
        lines.extend(["", f"<i>{esc(status.get('earning_note'))}</i>"])
    return "\n".join(lines)


def render_sync(status: dict[str, Any]) -> str:
    lines = [header(status, "🔄 SYNC"), ""]
    lines.append(f"Status sync: <b>{esc(status.get('sync_status'))}</b>")
    lines.append(f"Multiplier: <b>{esc(status.get('sync_multiplier'))}</b>")
    lines.append(f"Streak: <b>{esc(status.get('streak'))}</b>")
    lines.append(f"Terakhir sync: <b>{esc(status.get('last_sync_at'))}</b>")
    lines.append(f"Sync berikutnya: <b>{esc(status.get('next_sync_at'))}</b>")
    if status.get("sync_note"):
        lines.extend(["", f"<i>{esc(status.get('sync_note'))}</i>"])
    return "\n".join(lines)


def render_nodes(status: dict[str, Any]) -> str:
    lines = [header(status, "🖥 NODE"), ""]
    node_list = nodes(status)
    if not node_list:
        lines.append("Belum ada data node di status.json.")
        return "\n".join(lines)

    for index, node in enumerate(node_list, start=1):
        lines.append(
            f"{status_icon(node.get('earning'))} <b>{esc(node.get('name'), f'Node {index}')}</b>"
        )
        lines.append(f"   Lokasi: {esc(node.get('location'), 'Singapore, SG')}")
        lines.append(f"   Exit IP: <code>{esc(node.get('exit_ip'))}</code>")
        lines.append(f"   Earning: {yes_no(node.get('earning'))}")
        lines.append(f"   Relay: {esc(node.get('relay_status'))}")
        lines.append(f"   IP validated: {yes_no(node.get('ip_validated'))}")
        if index < len(node_list):
            lines.append("")
    return "\n".join(lines)


def render_help(status: dict[str, Any]) -> str:
    return (
        f"{header(status, '❓ BANTUAN')}\n\n"
        "<b>Perintah</b>\n"
        "/start — menu utama\n"
        "/status — ringkasan sistem\n"
        "/earning — earning dan fragments\n"
        "/sync — status sync dan streak\n"
        "/node — detail tiap node\n"
        "/help — bantuan\n\n"
        "Data dibaca dari <code>status.json</code> dan diperbarui tanpa restart bot."
    )


RENDERERS = {
    "home": render_home,
    "status": render_status,
    "earning": render_earning,
    "sync": render_sync,
    "node": render_nodes,
    "help": render_help,
}


def keyboard(active: str = "home") -> dict[str, Any]:
    def button(label: str, key: str) -> dict[str, str]:
        prefix = "● " if key == active else ""
        return {"text": f"{prefix}{label}", "callback_data": f"menu:{key}"}

    return {
        "inline_keyboard": [
            [button("📊 Status", "status"), button("⚡ Earning", "earning")],
            [button("🔄 Sync", "sync"), button("🖥 Node", "node")],
            [button("🏠 Menu Utama", "home"), button("❓ Bantuan", "help")],
        ]
    }


class TelegramBot:
    def __init__(self, token: str, allowed_chat_ids: set[int] | None = None) -> None:
        self.token = token
        self.allowed_chat_ids = allowed_chat_ids or set()
        self.offset: int | None = None

    def api(self, method: str, payload: dict[str, Any] | None = None) -> Any:
        body = json.dumps(payload or {}).encode("utf-8")
        request = urllib.request.Request(
            f"https://api.telegram.org/bot{self.token}/{method}",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=API_TIMEOUT_SECONDS) as response:
                result = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Telegram API {method} gagal: {exc}") from exc

        if not result.get("ok"):
            raise RuntimeError(f"Telegram API {method} ditolak: {result.get('description', 'unknown')}")
        return result.get("result")

    def allowed(self, chat_id: int) -> bool:
        return not self.allowed_chat_ids or chat_id in self.allowed_chat_ids

    def send_menu(self, chat_id: int, page: str = "home") -> None:
        status = load_status()
        renderer = RENDERERS.get(page, render_home)
        self.api(
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": renderer(status),
                "parse_mode": "HTML",
                "reply_markup": keyboard(page),
                "disable_web_page_preview": True,
            },
        )

    def edit_menu(self, chat_id: int, message_id: int, page: str) -> None:
        status = load_status()
        renderer = RENDERERS.get(page, render_home)
        try:
            self.api(
                "editMessageText",
                {
                    "chat_id": chat_id,
                    "message_id": message_id,
                    "text": renderer(status),
                    "parse_mode": "HTML",
                    "reply_markup": keyboard(page),
                    "disable_web_page_preview": True,
                },
            )
        except RuntimeError as exc:
            # Telegram menolak edit bila isi pesan sama persis; itu bukan error fatal.
            if "message is not modified" not in str(exc).lower():
                raise

    def handle_message(self, message: dict[str, Any]) -> None:
        chat = message.get("chat") or {}
        chat_id = chat.get("id")
        text = str(message.get("text") or "").strip().lower()
        if not isinstance(chat_id, int) or not self.allowed(chat_id):
            return

        command = text.split()[0].split("@")[0] if text else ""
        pages = {
            "/start": "home",
            "/menu": "home",
            "/status": "status",
            "/earning": "earning",
            "/sync": "sync",
            "/node": "node",
            "/nodes": "node",
            "/help": "help",
            "/bantuan": "help",
        }
        self.send_menu(chat_id, pages.get(command, "home"))

    def handle_callback(self, callback: dict[str, Any]) -> None:
        callback_id = callback.get("id")
        message = callback.get("message") or {}
        chat = message.get("chat") or {}
        chat_id = chat.get("id")
        message_id = message.get("message_id")
        data = str(callback.get("data") or "")

        if callback_id:
            self.api("answerCallbackQuery", {"callback_query_id": callback_id})

        if not isinstance(chat_id, int) or not isinstance(message_id, int):
            return
        if not self.allowed(chat_id):
            return

        page = data.removeprefix("menu:") if data.startswith("menu:") else "home"
        if page not in RENDERERS:
            page = "home"
        self.edit_menu(chat_id, message_id, page)

    def poll_forever(self) -> None:
        print(f"[{datetime.now().isoformat(timespec='seconds')}] Bot polling berjalan.", flush=True)
        while True:
            payload: dict[str, Any] = {
                "timeout": POLL_TIMEOUT_SECONDS,
                "allowed_updates": ["message", "callback_query"],
            }
            if self.offset is not None:
                payload["offset"] = self.offset

            try:
                updates = self.api("getUpdates", payload) or []
            except RuntimeError as exc:
                print(str(exc), file=sys.stderr, flush=True)
                time.sleep(5)
                continue

            for update in updates:
                update_id = update.get("update_id")
                if isinstance(update_id, int):
                    self.offset = update_id + 1
                try:
                    if isinstance(update.get("message"), dict):
                        self.handle_message(update["message"])
                    elif isinstance(update.get("callback_query"), dict):
                        self.handle_callback(update["callback_query"])
                except RuntimeError as exc:
                    print(str(exc), file=sys.stderr, flush=True)


def parse_allowed_chat_ids(raw: str | None) -> set[int]:
    if not raw:
        return set()
    result: set[int] = set()
    for part in raw.split(","):
        part = part.strip()
        if part:
            result.add(int(part))
    return result


def check() -> int:
    status = load_status()
    if not status:
        print(f"status.json tidak terbaca: {STATUS_PATH}", file=sys.stderr)
        return 1
    for page, renderer in RENDERERS.items():
        text = renderer(status)
        if not text.strip():
            print(f"Render {page} kosong", file=sys.stderr)
            return 1
        print(f"OK render:{page} ({len(text)} karakter)")
    print("OK keyboard:", json.dumps(keyboard(), ensure_ascii=False))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Bot Telegram monitoring Teneo Railway")
    parser.add_argument("--check", action="store_true", help="cek status/render tanpa token dan jaringan")
    args = parser.parse_args()

    if args.check:
        return check()

    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        print("TELEGRAM_BOT_TOKEN belum diisi.", file=sys.stderr)
        return 2

    try:
        allowed = parse_allowed_chat_ids(os.getenv("TELEGRAM_ALLOWED_CHAT_IDS"))
    except ValueError:
        print("TELEGRAM_ALLOWED_CHAT_IDS harus berisi angka dipisah koma.", file=sys.stderr)
        return 2

    TelegramBot(token, allowed).poll_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
