"""HTTP client for the Android Bridge (termux_bridge/bridge.py).

The Bridge runs as a separate process in native Termux (not this Ubuntu
PRoot) — see docs/PRD.md §5. This client never shells out to Android
directly; if the Bridge is unreachable, callers get a structured
"unavailable" result so the Python Agent can report DEGRADED mode
(docs/PRD.md §6.6) instead of crashing.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from tablet_ai.agent import config


@dataclass
class BridgeResult:
    ok: bool
    data: dict[str, Any] | None = None
    error: str | None = None


async def _get(path: str) -> BridgeResult:
    url = f"{config.BRIDGE_BASE_URL}{path}"
    try:
        async with httpx.AsyncClient(timeout=config.BRIDGE_TIMEOUT_S) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return BridgeResult(ok=True, data=resp.json())
    except httpx.HTTPError as exc:
        return BridgeResult(ok=False, error=f"bridge unreachable: {exc}")


async def _post(path: str, payload: dict[str, Any]) -> BridgeResult:
    url = f"{config.BRIDGE_BASE_URL}{path}"
    try:
        async with httpx.AsyncClient(timeout=config.BRIDGE_TIMEOUT_S) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            return BridgeResult(ok=True, data=resp.json())
    except httpx.HTTPError as exc:
        return BridgeResult(ok=False, error=f"bridge unreachable: {exc}")


async def get_battery() -> BridgeResult:
    return await _get("/v1/device/battery")


async def get_storage() -> BridgeResult:
    return await _get("/v1/device/storage")


async def get_network() -> BridgeResult:
    return await _get("/v1/device/network")


async def set_brightness(level: int) -> BridgeResult:
    return await _post("/v1/device/brightness", {"level": level})


async def set_volume(level: int) -> BridgeResult:
    return await _post("/v1/device/volume", {"level": level})


async def send_notification(title: str, message: str) -> BridgeResult:
    return await _post("/v1/device/notification", {"title": title, "message": message})


async def set_clipboard(text: str) -> BridgeResult:
    return await _post("/v1/device/clipboard", {"text": text})


async def open_app(package: str) -> BridgeResult:
    return await _post("/v1/apps/open", {"package": package})


async def send_intent(
    package: str, uri: str | None = None, extra: dict[str, Any] | None = None
) -> BridgeResult:
    payload: dict[str, Any] = {"package": package}
    if uri is not None:
        payload["uri"] = uri
    if extra:
        payload["extra"] = extra
    return await _post("/v1/apps/intent", payload)
