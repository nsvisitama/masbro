"""POST /api/v1/browser/search (FR-002)."""
from __future__ import annotations

import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from tablet_ai.api.apps import dispatch_bridge_action
from tablet_ai.apps.dispatch import CapabilityError, build_search_action
from tablet_ai.database import logging_service

router = APIRouter()


class BrowserSearchRequest(BaseModel):
    app: str = "brave"
    query: str


@router.post("/browser/search")
async def browser_search(req: BrowserSearchRequest) -> dict:
    start = time.monotonic()
    try:
        action = build_search_action(req.app, req.query)
    except CapabilityError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    result = await dispatch_bridge_action(action)
    duration_ms = (time.monotonic() - start) * 1000
    status = "ok" if result.ok else "error"

    logging_service.log_application_activity(req.app, "search", status)
    logging_service.log_action(
        action="browser_search",
        params={"app": req.app, "query": req.query},
        policy_result="allowed",
        result_status=status,
        duration_ms=duration_ms,
        error_code=None if result.ok else "bridge_error",
    )

    if not result.ok:
        raise HTTPException(status_code=502, detail=result.error)
    return {"app": req.app, "query": req.query, "result": result.data}
