"""GET /api/v1/server — local server stack status (FR-006/FR-007).

Reports the Server State Machine's overall state (docs/PRD.md §11):
READY if everything reachable, DEGRADED with reasons otherwise. llama.cpp
is always reported not_implemented until M4 exists — that's expected, not
a fault.
"""
from __future__ import annotations

from fastapi import APIRouter

from tablet_ai.database.connection import get_connection
from tablet_ai.device import bridge_client
from tablet_ai.monitoring.collector import collector
from tablet_ai.monitoring.memory_guard import memory_guard

router = APIRouter()


def _check_db() -> bool:
    try:
        with get_connection() as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:
        return False


@router.get("/server")
async def server_status() -> dict:
    bridge_reachable = (await bridge_client.get_battery()).ok
    db_ok = _check_db()
    snap = collector.latest or collector.refresh_sync()

    reasons = []
    if not bridge_reachable:
        reasons.append("android_bridge_unreachable")
    if not db_ok:
        reasons.append("database_unavailable")

    return {
        "overall_health": "READY" if not reasons else "DEGRADED",
        "degraded_reasons": reasons,
        "services": {
            "python_agent": "running",
            "llama_server": "not_implemented",  # M4
            "android_bridge": "ready" if bridge_reachable else "unreachable",
            "sqlite": "connected" if db_ok else "error",
        },
        "cpu_pct": snap.cpu_pct,
        "ram_used_mb": round(snap.ram_used_mb, 1),
        "ram_available_mb": round(snap.ram_available_mb, 1),
        "ai_ram_mb": snap.ai_ram_mb,
        "uptime_s": round(snap.uptime_s, 1),
        "memory_guard": {
            "threshold_mb": memory_guard.state.threshold_mb,
            "triggered": memory_guard.state.triggered,
            "trigger_count": memory_guard.state.trigger_count,
        },
    }
