#!/usr/bin/env python3
"""Android Bridge (docs/PRD.md §5/§12) — runs in native Termux, NOT inside
the Ubuntu PRoot where the Python Agent runs. This is the only component
that shells out to Android-facing tools (Termux:API commands, `am`,
`monkey`) — see docs/PRD.md's architecture rationale for why that split
exists (PRoot's ptrace-based emulation is not a reliable place to invoke
Android system binaries).

Deliberately stdlib-only (http.server) so it needs nothing beyond
`pkg install python` in Termux — no pip/Flask/FastAPI install required in
an environment that's separate from the Ubuntu PRoot's Python.

NOT verified on-device. Every Termux:API / `am` / `monkey` invocation here
is written against public documented usage, but none of it has been
exercised on an actual Android device from this session — run it on the
tablet and fix whatever the device's exact command syntax/behavior
requires.

Requires:
  - Termux:API app installed (F-Droid) and the `termux-api` package
    (`pkg install termux-api`) for battery/network/notification/clipboard.
  - `monkey` available on PATH (bundled with stock Android; used to launch
    an app's main activity without needing to know its exact activity
    class name).

Run:
  python3 termux_bridge/bridge.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HOST = os.environ.get("TABLET_AI_BRIDGE_HOST", "127.0.0.1")
PORT = int(os.environ.get("TABLET_AI_BRIDGE_PORT", "8765"))
STORAGE_PATH = os.environ.get("TABLET_AI_STORAGE_PATH", os.path.expanduser("~/storage/shared"))
CMD_TIMEOUT_S = float(os.environ.get("TABLET_AI_BRIDGE_CMD_TIMEOUT_S", "10"))


def run_cmd(args: list[str], input_text: str | None = None) -> tuple[bool, str, str]:
    try:
        proc = subprocess.run(
            args,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=CMD_TIMEOUT_S,
        )
        return proc.returncode == 0, proc.stdout.strip(), proc.stderr.strip()
    except FileNotFoundError:
        return False, "", f"command not found: {args[0]}"
    except subprocess.TimeoutExpired:
        return False, "", f"command timed out after {CMD_TIMEOUT_S}s"
    except Exception as exc:  # pragma: no cover - defensive
        return False, "", str(exc)


def get_battery() -> dict:
    ok, out, err = run_cmd(["termux-battery-status"])
    if not ok:
        return {"ok": False, "error": err or "termux-battery-status failed"}
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        return {"ok": False, "error": f"unparseable termux-battery-status output: {out!r}"}
    return {"ok": True, "percentage": data.get("percentage"), "status": data.get("status")}


def get_storage() -> dict:
    try:
        usage = shutil.disk_usage(STORAGE_PATH)
    except OSError as exc:
        return {"ok": False, "error": f"disk_usage({STORAGE_PATH!r}) failed: {exc}"}
    mb = 1024 * 1024
    return {
        "ok": True,
        "total_mb": round(usage.total / mb, 1),
        "used_mb": round((usage.total - usage.free) / mb, 1),
        "free_mb": round(usage.free / mb, 1),
    }


def get_network() -> dict:
    ok, out, err = run_cmd(["termux-wifi-connectioninfo"])
    if not ok:
        return {"ok": False, "error": err or "termux-wifi-connectioninfo failed"}
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        return {"ok": False, "error": f"unparseable termux-wifi-connectioninfo output: {out!r}"}
    return {
        "ok": True,
        "wifi_connected": data.get("supplicant_state") == "COMPLETED",
        "ssid": data.get("ssid"),
    }


def set_brightness(level_pct: int) -> dict:
    level_pct = max(0, min(100, level_pct))
    android_level = round(level_pct / 100 * 255)
    ok, out, err = run_cmd(["termux-brightness", str(android_level)])
    return {"ok": ok, "level_pct": level_pct} if ok else {"ok": False, "error": err}


def set_volume(level_pct: int) -> dict:
    # NOTE: termux-volume takes an absolute stream value, not a percentage,
    # and the max varies by device/stream. This passes level_pct through
    # as-is against the "music" stream — needs on-device calibration.
    ok, out, err = run_cmd(["termux-volume", "music", str(level_pct)])
    return {"ok": ok, "level": level_pct} if ok else {"ok": False, "error": err}


def send_notification(title: str, message: str) -> dict:
    ok, out, err = run_cmd(
        ["termux-notification", "--title", title, "--content", message]
    )
    return {"ok": ok} if ok else {"ok": False, "error": err}


def set_clipboard(text: str) -> dict:
    ok, out, err = run_cmd(["termux-clipboard-set"], input_text=text)
    return {"ok": ok} if ok else {"ok": False, "error": err}


def open_app(package: str) -> dict:
    ok, out, err = run_cmd(["monkey", "-p", package, "-c", "android.intent.category.LAUNCHER", "1"])
    if ok:
        return {"ok": True, "method": "monkey"}
    return {"ok": False, "error": err or f"monkey launch failed for {package!r}"}


def send_intent(package: str, uri: str | None, extra: dict | None) -> dict:
    if uri is None:
        return open_app(package)
    args = ["am", "start", "-a", "android.intent.action.VIEW", "-d", uri, "-p", package]
    ok, out, err = run_cmd(args)
    if ok:
        return {"ok": True, "method": "am_start_view"}
    return {"ok": False, "error": err or f"am start failed for {package!r} / {uri!r}"}


ROUTES_GET = {
    "/v1/device/battery": lambda _qs, _body: get_battery(),
    "/v1/device/storage": lambda _qs, _body: get_storage(),
    "/v1/device/network": lambda _qs, _body: get_network(),
}

ROUTES_POST = {
    "/v1/device/brightness": lambda body: set_brightness(int(body["level"])),
    "/v1/device/volume": lambda body: set_volume(int(body["level"])),
    "/v1/device/notification": lambda body: send_notification(
        body.get("title", ""), body.get("message", "")
    ),
    "/v1/device/clipboard": lambda body: set_clipboard(body.get("text", "")),
    "/v1/apps/open": lambda body: open_app(body["package"]),
    "/v1/apps/intent": lambda body: send_intent(
        body["package"], body.get("uri"), body.get("extra")
    ),
}


class BridgeHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 (BaseHTTPRequestHandler API)
        parsed = urlparse(self.path)
        handler = ROUTES_GET.get(parsed.path)
        if handler is None:
            self._send_json(404, {"ok": False, "error": "not found"})
            return
        qs = parse_qs(parsed.query)
        try:
            self._send_json(200, handler(qs, None))
        except Exception as exc:  # pragma: no cover - defensive
            self._send_json(500, {"ok": False, "error": str(exc)})

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        handler = ROUTES_POST.get(parsed.path)
        if handler is None:
            self._send_json(404, {"ok": False, "error": "not found"})
            return
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw or b"{}")
        except json.JSONDecodeError:
            self._send_json(400, {"ok": False, "error": "invalid JSON body"})
            return
        try:
            self._send_json(200, handler(body))
        except KeyError as exc:
            self._send_json(400, {"ok": False, "error": f"missing field: {exc}"})
        except Exception as exc:  # pragma: no cover - defensive
            self._send_json(500, {"ok": False, "error": str(exc)})

    def log_message(self, fmt: str, *args) -> None:  # quieter default logging
        pass


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), BridgeHandler)
    print(f"Android Bridge listening on http://{HOST}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
