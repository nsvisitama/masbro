"""Internal write helpers — the only code path allowed to write to the DB.

No API endpoint accepts arbitrary writes (docs/PRD.md §14): callers only
trigger these functions indirectly, through known internal events (an
action was attempted, a metrics snapshot tick fired, a system event
occurred).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from tablet_ai.database.connection import get_connection


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def log_action(
    action: str,
    params: dict[str, Any] | None,
    policy_result: str,
    result_status: str,
    duration_ms: float | None = None,
    error_code: str | None = None,
) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO action_logs (ts, action, params_json, policy_result, "
            "result_status, duration_ms, error_code) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                _now_iso(),
                action,
                json.dumps(params) if params is not None else None,
                policy_result,
                result_status,
                duration_ms,
                error_code,
            ),
        )
        conn.commit()


def log_system_event(level: str, category: str, message: str) -> None:
    if level not in {"info", "warning", "error"}:
        raise ValueError(f"invalid level: {level}")
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO system_events (ts, level, category, message) VALUES (?, ?, ?, ?)",
            (_now_iso(), level, category, message),
        )
        conn.commit()


def log_application_activity(app_key: str, action: str, result_status: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO application_activity (ts, app_key, action, result_status) "
            "VALUES (?, ?, ?, ?)",
            (_now_iso(), app_key, action, result_status),
        )
        conn.commit()


def log_command(
    source: str, raw_text: str, parsed_action: dict[str, Any] | None, status: str
) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO commands (ts, source, raw_text, parsed_action_json, status) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                _now_iso(),
                source,
                raw_text,
                json.dumps(parsed_action) if parsed_action is not None else None,
                status,
            ),
        )
        conn.commit()


def write_server_metrics_snapshot(
    cpu_pct: float,
    ram_used_mb: float,
    ram_available_mb: float,
    ai_ram_mb: float | None,
    uptime_s: float,
) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO server_metrics (ts, cpu_pct, ram_used_mb, ram_available_mb, "
            "ai_ram_mb, uptime_s) VALUES (?, ?, ?, ?, ?, ?)",
            (_now_iso(), cpu_pct, ram_used_mb, ram_available_mb, ai_ram_mb, uptime_s),
        )
        conn.commit()


def write_device_metrics_snapshot(
    battery_pct: float | None,
    storage_free_mb: float | None,
    storage_total_mb: float | None,
    network_state: str | None,
    wifi_connected: bool | None,
) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO device_metrics (ts, battery_pct, storage_free_mb, "
            "storage_total_mb, network_state, wifi_connected) VALUES (?, ?, ?, ?, ?, ?)",
            (
                _now_iso(),
                battery_pct,
                storage_free_mb,
                storage_total_mb,
                network_state,
                int(wifi_connected) if wifi_connected is not None else None,
            ),
        )
        conn.commit()


def sync_applications(apps: dict[str, dict[str, Any]]) -> None:
    """Upsert the app registry into the `applications` table for reference."""
    with get_connection() as conn:
        for key, entry in apps.items():
            conn.execute(
                "INSERT INTO applications (key, package, display_name, capabilities_json) "
                "VALUES (?, ?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET package=excluded.package, "
                "display_name=excluded.display_name, capabilities_json=excluded.capabilities_json",
                (
                    key,
                    entry["package"],
                    entry.get("display_name", key),
                    json.dumps(entry.get("capabilities", [])),
                ),
            )
        conn.commit()
