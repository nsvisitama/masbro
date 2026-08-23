"""GET /api/v1/status — single-call dashboard summary (combines
server + device status so the UI doesn't need two round-trips).
"""
from __future__ import annotations

from fastapi import APIRouter

from tablet_ai.api.device import device_status
from tablet_ai.api.server import server_status

router = APIRouter()


@router.get("/status")
async def status() -> dict:
    server = await server_status()
    device = await device_status()
    return {"server": server, "device": device}
