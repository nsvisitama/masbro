"""GET /api/v1/device — device status (FR-005): battery, storage, network.

Sourced from the Android Bridge; if unreachable, returns a degraded
response rather than an error (docs/PRD.md §6.6 DEGRADED mode).
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter

from tablet_ai.device import bridge_client

router = APIRouter()


@router.get("/device")
async def device_status() -> dict:
    battery, storage, network = await asyncio.gather(
        bridge_client.get_battery(),
        bridge_client.get_storage(),
        bridge_client.get_network(),
    )
    degraded = not (battery.ok and storage.ok and network.ok)
    return {
        "degraded": degraded,
        "battery": battery.data if battery.ok else None,
        "storage": storage.data if storage.ok else None,
        "network": network.data if network.ok else None,
        "errors": [
            r.error for r in (battery, storage, network) if not r.ok and r.error
        ],
    }
