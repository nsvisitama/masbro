"""Read-only structured query service (docs/PRD.md §13/§14).

The AI/API layer never sends raw SQL here — only a small whitelisted set of
structured "actions" (matching the JSON shape in PRD.md §13, e.g.
{"action": "query_server_metrics", "metric": "ram_used_mb",
"aggregation": "average", "range": "1h"}). Each action maps to exactly one
parameterized query. Anything not in ALLOWED_ACTIONS is rejected before any
SQL is built — there is no code path from caller input to arbitrary SQL.

Every query also gets a row limit and a wall-clock timeout, enforced via
sqlite3's progress_handler (called periodically during execution; we abort
by returning non-zero once the deadline passes).
"""
from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from typing import Any

from tablet_ai.agent import config
from tablet_ai.database.connection import get_connection

ALLOWED_METRICS_SERVER = {"cpu_pct", "ram_used_mb", "ram_available_mb", "ai_ram_mb"}
ALLOWED_METRICS_DEVICE = {"battery_pct", "storage_free_mb", "storage_total_mb"}
ALLOWED_AGGREGATIONS = {"average", "min", "max", "latest"}
ALLOWED_RANGES = {"15m", "1h", "6h", "24h", "all"}

_AGG_SQL = {"average": "AVG", "min": "MIN", "max": "MAX"}


class QueryError(ValueError):
    """Raised for any invalid/disallowed structured query — never a raw SQL error."""


class QueryTimeout(RuntimeError):
    pass


@dataclass
class QueryResult:
    rows: list[dict[str, Any]]
    truncated: bool  # True if row limit was hit — caller should know results are partial


def _range_to_seconds(range_: str) -> int | None:
    return {"15m": 900, "1h": 3600, "6h": 21600, "24h": 86400, "all": None}[range_]


def _install_timeout(conn, timeout_s: float) -> None:
    deadline = time.monotonic() + timeout_s

    def handler() -> int:
        return 1 if time.monotonic() > deadline else 0

    # n=1000: check roughly every 1000 VM instructions — frequent enough to
    # actually cut off a runaway query without adding meaningful overhead.
    conn.set_progress_handler(handler, 1000)


def query_server_metrics(
    metric: str, aggregation: str, range_: str, limit: int | None = None
) -> QueryResult:
    if metric not in ALLOWED_METRICS_SERVER:
        raise QueryError(f"metric '{metric}' not allowed for query_server_metrics")
    if aggregation not in ALLOWED_AGGREGATIONS:
        raise QueryError(f"aggregation '{aggregation}' not allowed")
    if range_ not in ALLOWED_RANGES:
        raise QueryError(f"range '{range_}' not allowed")

    row_limit = _clamp_limit(limit)
    range_s = _range_to_seconds(range_)
    where = ""
    params: list[Any] = []
    if range_s is not None:
        where = "WHERE ts >= datetime('now', ?)"
        params.append(f"-{range_s} seconds")

    if aggregation == "latest":
        sql = f"SELECT ts, {metric} FROM server_metrics {where} ORDER BY ts DESC LIMIT ?"
        params.append(row_limit)
    else:
        agg_fn = _AGG_SQL[aggregation]
        sql = f"SELECT {agg_fn}({metric}) AS value FROM server_metrics {where}"

    return _execute(sql, params, row_limit)


def query_device_metrics(
    metric: str, aggregation: str, range_: str, limit: int | None = None
) -> QueryResult:
    if metric not in ALLOWED_METRICS_DEVICE:
        raise QueryError(f"metric '{metric}' not allowed for query_device_metrics")
    if aggregation not in ALLOWED_AGGREGATIONS:
        raise QueryError(f"aggregation '{aggregation}' not allowed")
    if range_ not in ALLOWED_RANGES:
        raise QueryError(f"range '{range_}' not allowed")

    row_limit = _clamp_limit(limit)
    range_s = _range_to_seconds(range_)
    where = ""
    params: list[Any] = []
    if range_s is not None:
        where = "WHERE ts >= datetime('now', ?)"
        params.append(f"-{range_s} seconds")

    if aggregation == "latest":
        sql = f"SELECT ts, {metric} FROM device_metrics {where} ORDER BY ts DESC LIMIT ?"
        params.append(row_limit)
    else:
        agg_fn = _AGG_SQL[aggregation]
        sql = f"SELECT {agg_fn}({metric}) AS value FROM device_metrics {where}"

    return _execute(sql, params, row_limit)


def query_logs(level: str | None = None, limit: int | None = None) -> QueryResult:
    row_limit = _clamp_limit(limit, default=10)
    where = ""
    params: list[Any] = []
    if level is not None:
        if level not in {"info", "warning", "error"}:
            raise QueryError(f"level '{level}' not allowed")
        where = "WHERE level = ?"
        params.append(level)
    sql = f"SELECT ts, level, category, message FROM system_events {where} ORDER BY ts DESC LIMIT ?"
    params.append(row_limit)
    return _execute(sql, params, row_limit)


def query_action_logs(limit: int | None = None) -> QueryResult:
    row_limit = _clamp_limit(limit, default=10)
    sql = (
        "SELECT ts, action, policy_result, result_status, duration_ms, error_code "
        "FROM action_logs ORDER BY ts DESC LIMIT ?"
    )
    return _execute(sql, [row_limit], row_limit)


def _clamp_limit(limit: int | None, default: int | None = None) -> int:
    base = default if default is not None else config.QUERY_ROW_LIMIT_DEFAULT
    if limit is None:
        return base
    return max(1, min(limit, config.QUERY_ROW_LIMIT_MAX))


def _execute(sql: str, params: list[Any], row_limit: int) -> QueryResult:
    with get_connection() as conn:
        _install_timeout(conn, config.QUERY_TIMEOUT_S)
        try:
            cur = conn.execute(sql, params)
            rows = [dict(row) for row in cur.fetchall()]
        except sqlite3.OperationalError as exc:  # pragma: no cover - depends on timeout hit
            if "interrupt" in str(exc).lower():
                raise QueryTimeout(f"query exceeded {config.QUERY_TIMEOUT_S}s") from exc
            raise
        finally:
            conn.set_progress_handler(None, 0)
    return QueryResult(rows=rows, truncated=len(rows) >= row_limit)
