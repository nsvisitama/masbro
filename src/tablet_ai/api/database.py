"""POST /api/v1/database/query, GET /api/v1/logs (FR-008, docs/PRD.md §13)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from tablet_ai.database import query_service

router = APIRouter()


class DatabaseQueryRequest(BaseModel):
    action: str
    metric: str | None = None
    aggregation: str | None = None
    range: str | None = None
    level: str | None = None
    limit: int | None = None


_ACTIONS: dict[str, Any] = {
    "query_server_metrics": lambda req: query_service.query_server_metrics(
        req.metric, req.aggregation, req.range, req.limit
    ),
    "query_device_metrics": lambda req: query_service.query_device_metrics(
        req.metric, req.aggregation, req.range, req.limit
    ),
    "query_logs": lambda req: query_service.query_logs(req.level, req.limit),
    "query_action_logs": lambda req: query_service.query_action_logs(req.limit),
}


@router.post("/database/query")
async def database_query(req: DatabaseQueryRequest) -> dict:
    handler = _ACTIONS.get(req.action)
    if handler is None:
        raise HTTPException(
            status_code=400,
            detail=f"unknown or disallowed action '{req.action}'. "
            f"Allowed: {sorted(_ACTIONS)}",
        )
    try:
        result = handler(req)
    except query_service.QueryError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except query_service.QueryTimeout as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc

    return {"rows": result.rows, "truncated": result.truncated}


@router.get("/logs")
async def get_logs(level: str | None = None, limit: int = 10) -> dict:
    try:
        result = query_service.query_logs(level, limit)
    except query_service.QueryError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"rows": result.rows, "truncated": result.truncated}
