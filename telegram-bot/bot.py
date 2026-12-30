#!/usr/bin/env python3
"""
Bot Telegram profesional untuk monitoring Teneo Railway.

Fitur:
- Long polling Telegram Bot API (tanpa library eksternal).
- Menu inline modern: Status, Earning, Sync, Node, Pairing, Bantuan.
- Menu Pairing membaca link dari field pairing_links di status.json dan
  menampilkannya sebagai tombol URL, jadi tidak perlu membuka Railway.
- Data dibaca ulang dari status.json setiap menu dibuka, jadi file bisa
  diperbarui proses lain tanpa restart bot.
- Notifikasi otomatis ke TELEGRAM_ALLOWED_CHAT_IDS bila earning/connect
  berubah true<->false (baseline awal tidak dikirim agar tidak spam).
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
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
STATUS_PATH = Path(os.getenv("TENEO_STATUS_PATH", BASE_DIR / "status.json"))
API_TIMEOUT_SECONDS = 35
POLL_TIMEOUT_SECONDS = 25
MONITOR_STATE_PATH = Path(
    os.getenv("TENEO_MONITOR_STATE_PATH", BASE_DIR / ".monitor-state.json")
)
try:
    MONITOR_INTERVAL_SECONDS = max(
        5, int(os.getenv("TENEO_MONITOR_INTERVAL_SECONDS", "15"))
    )
except ValueError:
    MONITOR_INTERVAL_SECONDS = 15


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


def _valid_pairing_url(value: Any) -> str | None:
    url = str(value or "").strip()
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return url
    return None


def pairing_links(status: dict[str, Any]) -> list[dict[str, str]]:
    """Normalkan field pairing_links jadi [{name, url, code, expires_at}].

    Format yang diterima di status.json:
    - list string URL: ["https://hub.teneo.pro/pair?code=XXXX"]
    - list objek: [{"name": "Node 1", "url": "...", "code": "XXXX",
      "expires_at": "2026-12-31 03:16 WIB"}]  (url boleh diganti link)
    - objek per node: {"Node 1": "https://...", "Node 2": "https://..."}
    Entri tanpa URL http/https valid dibuang.
    """
    raw = status.get("pairing_links")
    entries: list[tuple[Any, Any]] = []
    if isinstance(raw, list):
        entries = [(None, item) for item in raw]
    elif isinstance(raw, dict):
        entries = list(raw.items())

    result: list[dict[str, str]] = []
    for key, item in entries:
        name = key
        url = None
        code = ""
        expires_at = ""
        if isinstance(item, str):
            url = item
        elif isinstance(item, dict):
            name = item.get("name") or item.get("node") or item.get("label") or key
            url = item.get("url") or item.get("link") or item.get("pairing_url")
            code = str(item.get("code") or "").strip()
            expires_at = str(item.get("expires_at") or item.get("expired_at") or "").strip()
            if not url and code:
                url = f"https://hub.teneo.pro/pair?code={urllib.parse.quote(code)}"
        valid_url = _valid_pairing_url(url)
        if not valid_url:
            continue
        if not code:
            query = urllib.parse.parse_qs(urllib.parse.urlparse(valid_url).query)
            code = (query.get("code") or [""])[0]
        result.append(
            {
                "name": str(name or f"Node {len(result) + 1}").strip()
                or f"Node {len(result) + 1}",
                "url": valid_url,
                "code": code,
                "expires_at": expires_at,
            }
        )
    return result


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


def render_pairing(status: dict[str, Any]) -> str:
    lines = [header(status, "🔗 PAIRING NODE"), ""]
    links = pairing_links(status)
    if not links:
        lines.append("Belum ada link pairing aktif di <code>status.json</code>.")
        lines.append("")
        lines.append(
            "Link muncul bila node butuh pairing. Isi field "
            "<code>pairing_links</code>, lalu buka menu ini lagi — "
            "tidak perlu membuka Railway."
        )
        return "\n".join(lines)

    lines.append("Tap tombol di bawah untuk pairing tiap node:")
    lines.append("")
    for link in links:
        lines.append(
            f"🔗 <b>{esc(link['name'])}</b> — "
            f"<a href=\"{html.escape(link['url'], quote=True)}\">buka link pairing</a>"
        )
        if link["code"]:
            lines.append(f"   Kode: <code>{esc(link['code'])}</code>")
        if link["expires_at"]:
            lines.append(f"   Berlaku sampai: <code>{esc(link['expires_at'])}</code>")
    lines.extend(
        [
            "",
            "<i>Kode pairing biasanya berlaku ±300 detik. "
            "Jangan bagikan link ini ke orang lain.</i>",
        ]
    )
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
        "/pairing — link pairing node\n"
        "/help — bantuan\n\n"
        "Data dibaca dari <code>status.json</code> dan diperbarui tanpa restart bot.\n"
        "Notifikasi otomatis dikirim bila earning/connect berubah."
    )


RENDERERS = {
    "home": render_home,
    "status": render_status,
    "earning": render_earning,
    "sync": render_sync,
    "node": render_nodes,
    "pairing": render_pairing,
    "help": render_help,
}


def keyboard(
    active: str = "home", status: dict[str, Any] | None = None
) -> dict[str, Any]:
    def button(label: str, key: str) -> dict[str, str]:
        prefix = "● " if key == active else ""
        return {"text": f"{prefix}{label}", "callback_data": f"menu:{key}"}

    rows: list[list[dict[str, str]]] = []
    if active == "pairing" and status is not None:
        for link in pairing_links(status):
            rows.append(
                [{"text": f"🔗 Pairing {link['name']}", "url": link["url"]}]
            )
    rows.extend(
        [
            [button("📊 Status", "status"), button("⚡ Earning", "earning")],
            [button("🔄 Sync", "sync"), button("🖥 Node", "node")],
            [button("🔗 Pairing", "pairing"), button("❓ Bantuan", "help")],
            [button("🏠 Menu Utama", "home")],
        ]
    )
    return {"inline_keyboard": rows}



# --- Notifikasi otomatis earning/connect ---------------------------------
# Field boolean yang dipantau, per node dan global (bila ada di status.json):
#   earning, connected/connect/relay_connected/is_connected.
# Bila field connected tidak ada, relay_status "Connected"/"Disconnected"
# diterjemahkan jadi boolean. Nilai selain True/False (mis. null) diabaikan,
# jadi data belum terverifikasi tidak memicu notifikasi palsu.

_CONNECTED_FIELDS = ("connected", "connect", "relay_connected", "is_connected")


def _connected_value(item: dict[str, Any]) -> bool | None:
    for field in _CONNECTED_FIELDS:
        value = item.get(field)
        if isinstance(value, bool):
            return value
    relay = str(item.get("relay_status") or "").strip().lower()
    if relay in {"connected", "connect", "online", "active"}:
        return True
    if relay in {"disconnected", "disconnect", "offline", "inactive", "down"}:
        return False
    return None


def monitor_snapshot(status: dict[str, Any]) -> dict[str, bool]:
    """Petakan status jadi {kunci: bool} untuk earning/connect saja."""
    snapshot: dict[str, bool] = {}
    if isinstance(status.get("earning"), bool):
        snapshot["global|earning"] = status["earning"]
    global_connected = _connected_value(status)
    if global_connected is not None and not nodes(status):
        snapshot["global|connected"] = global_connected
    for index, node in enumerate(nodes(status), start=1):
        name = str(node.get("name") or f"Node {index}").strip() or f"Node {index}"
        if isinstance(node.get("earning"), bool):
            snapshot[f"{name}|earning"] = node["earning"]
        connected = _connected_value(node)
        if connected is not None:
            snapshot[f"{name}|connected"] = connected
    return snapshot


def snapshot_changes(
    previous: dict[str, bool], current: dict[str, bool]
) -> list[tuple[str, str, bool, bool]]:
    """Daftar (nama, field, lama, baru) untuk kunci lama yang berubah.

    Kunci baru hanya jadi baseline (tidak dinotifikasi), kunci yang hilang
    diabaikan agar file status yang sedang ditulis ulang tidak memicu alarm.
    """
    changes: list[tuple[str, str, bool, bool]] = []
    for key in sorted(previous):
        if key in current and current[key] != previous[key]:
            name, _, field = key.partition("|")
            changes.append((name, field, previous[key], current[key]))
    return changes


def render_alert(
    status: dict[str, Any], changes: list[tuple[str, str, bool, bool]]
) -> str:
    labels = {"earning": "Earning", "connected": "Connect"}
    lines = [header(status, "🚨 PERUBAHAN STATUS TENEO"), ""]
    for name, field, old, new in changes:
        icon = "🟢" if new else "🔴"
        display_name = "Semua node" if name == "global" else name
        lines.append(
            f"{icon} <b>{esc(display_name)}</b> — {labels.get(field, field)}: "
            f"{yes_no(old)} → <b>{yes_no(new)}</b>"
        )
    node_list = nodes(status)
    if node_list:
        lines.extend(
            [
                "",
                f"Earning aktif: <b>{sum(1 for n in node_list if n.get('earning') is True)}"
                f"/{len(node_list)} node</b>",
            ]
        )
    lines.extend(["", "<i>Notifikasi otomatis dari pemantauan status.json.</i>"])
    return "\n".join(lines)


def load_monitor_state() -> dict[str, bool] | None:
    try:
        with MONITOR_STATE_PATH.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    return {str(k): v for k, v in data.items() if isinstance(v, bool)}


def save_monitor_state(snapshot: dict[str, bool]) -> None:
    try:
        tmp_path = MONITOR_STATE_PATH.with_suffix(".tmp")
        tmp_path.write_text(
            json.dumps(snapshot, ensure_ascii=False, sort_keys=True),
            encoding="utf-8",
        )
        tmp_path.replace(MONITOR_STATE_PATH)
    except OSError as exc:
        print(f"Gagal menyimpan state monitor: {exc}", file=sys.stderr, flush=True)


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
                "reply_markup": keyboard(page, status),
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
                    "reply_markup": keyboard(page, status),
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
        print(
            f"[{datetime.now().isoformat(timespec='seconds')}] Pesan masuk "
            f"chat_id={chat_id} username={chat.get('username')} text={text[:40]!r}",
            flush=True,
        )
        if not isinstance(chat_id, int) or not self.allowed(chat_id):
            print(f"  ditolak: chat_id {chat_id} tidak diizinkan", flush=True)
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
            "/pairing": "pairing",
            "/pair": "pairing",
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

    def notify_changes(
        self, status: dict[str, Any], changes: list[tuple[str, str, bool, bool]]
    ) -> bool:
        """Kirim notif ke semua TELEGRAM_ALLOWED_CHAT_IDS. True bila semua terkirim."""
        if not self.allowed_chat_ids:
            print(
                "Perubahan earning/connect terdeteksi, tapi "
                "TELEGRAM_ALLOWED_CHAT_IDS kosong; notifikasi tidak dikirim.",
                file=sys.stderr,
                flush=True,
            )
            return False
        text = render_alert(status, changes)
        ok = True
        for chat_id in sorted(self.allowed_chat_ids):
            try:
                self.api(
                    "sendMessage",
                    {
                        "chat_id": chat_id,
                        "text": text,
                        "parse_mode": "HTML",
                        "reply_markup": keyboard("status", status),
                        "disable_web_page_preview": True,
                    },
                )
            except RuntimeError as exc:
                ok = False
                print(f"Notif ke {chat_id} gagal: {exc}", file=sys.stderr, flush=True)
        return ok

    def monitor_once(self, previous: dict[str, bool] | None) -> dict[str, bool] | None:
        """Satu putaran pantau status.json; kembalikan snapshot terkonfirmasi."""
        status = load_status()
        if not status:
            return previous  # file belum valid; jangan alarm palsu
        current = monitor_snapshot(status)
        if not current:
            return previous
        if previous is None:
            save_monitor_state(current)
            return current  # baseline awal, tanpa notifikasi
        changes = snapshot_changes(previous, current)
        if not changes:
            merged = {**previous, **current}
            if merged != previous:
                save_monitor_state(merged)
            return merged
        if self.notify_changes(status, changes):
            merged = {**previous, **current}
            save_monitor_state(merged)
            return merged
        # Gagal kirim: pertahankan snapshot lama agar dicoba lagi putaran berikut.
        return previous

    def monitor_forever(self) -> None:
        previous = load_monitor_state()
        while True:
            try:
                previous = self.monitor_once(previous)
            except Exception as exc:  # monitor tidak boleh mematikan bot
                print(f"Monitor status error: {exc}", file=sys.stderr, flush=True)
            time.sleep(MONITOR_INTERVAL_SECONDS)

    def poll_forever(self) -> None:
        threading.Thread(target=self.monitor_forever, daemon=True).start()
        print(
            f"[{datetime.now().isoformat(timespec='seconds')}] Bot polling berjalan; "
            f"monitor earning/connect tiap {MONITOR_INTERVAL_SECONDS} detik.",
            flush=True,
        )
        while True:
            payload: dict[str, Any] = {
                "timeout": POLL_TIMEOUT_SECONDS,
                "allowed_updates": ["message", "callback_query"],
            }
            if self.offset is not None:
                payload["offset"] = self.offset

            try:
                updates = self.api("getUpdates", payload) or []
            except Exception as exc:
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
    sample = {
        **status,
        "pairing_links": [
            {
                "name": "Node 1",
                "url": "https://hub.teneo.pro/pair?code=CONTOH12",
                "expires_at": "contoh",
            },
            "https://hub.teneo.pro/pair?code=CONTOH34",
            {"name": "Rusak", "url": "javascript:alert(1)"},
        ],
    }
    sample_links = pairing_links(sample)
    assert len(sample_links) == 2, "parser pairing_links gagal"
    assert sample_links[0]["code"] == "CONTOH12"
    assert sample_links[1]["name"] == "Node 2"
    pairing_text = render_pairing(sample)
    assert "buka link pairing" in pairing_text and "CONTOH12" in pairing_text
    pairing_rows = keyboard("pairing", sample)["inline_keyboard"]
    url_buttons = [row[0] for row in pairing_rows if "url" in row[0]]
    assert len(url_buttons) == 2, "tombol URL pairing gagal"
    assert all(b["url"].startswith("https://hub.teneo.pro/pair?code=") for b in url_buttons)
    assert "Belum ada link pairing" in render_pairing({**status, "pairing_links": []})
    print(f"OK pairing: {len(sample_links)} link contoh, {len(url_buttons)} tombol URL")
    snapshot = monitor_snapshot(status)
    print("OK monitor snapshot:", json.dumps(snapshot, ensure_ascii=False))
    flipped = {key: not value for key, value in snapshot.items()}
    changes = snapshot_changes(snapshot, flipped)
    assert len(changes) == len(snapshot), "deteksi perubahan monitor gagal"
    assert not snapshot_changes(snapshot, snapshot), "perubahan palsu terdeteksi"
    alert = render_alert(status, changes[:1]) if changes else ""
    assert not changes or "PERUBAHAN STATUS" in alert
    print(f"OK monitor diff: {len(changes)} perubahan terdeteksi pada uji balik nilai")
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
