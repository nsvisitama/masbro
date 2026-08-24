"""GET /api/v1/apps, POST /api/v1/apps/open (FR-003/FR-004)."""
from __future__ import annotations

import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from tablet_ai.apps.base import BridgeAction
from tablet_ai.apps.dispatch import CapabilityError, build_open_action
from tablet_ai.apps.registry import registry
from tablet_ai.database import logging_service
from tablet_ai.device import bridge_client

router = APIRouter()


class AppsOpenRequest(BaseModel):
    app: str


async def dispatch_bridge_action(action: BridgeAction) -> bridge_client.BridgeResult:
    if action.method == "open_app":
        return await bridge_client.open_app(action.package)
    if action.method == "send_intent":
        return await bridge_client.send_intent(action.package, action.uri, action.extra)
    raise ValueError(f"unknown BridgeAction method: {action.method}")  # pragma: no cover


@router.get("/apps")
async def list_apps() -> dict:
    return {"apps": registry.as_dict()}


@router.post("/apps/open")
async def apps_open(req: AppsOpenRequest) -> dict:
    start = time.monotonic()
    try:
        action = build_open_action(req.app)
    except CapabilityError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    result = await dispatch_bridge_action(action)
    duration_ms = (time.monotonic() - start) * 1000
    status = "ok" if result.ok else "error"

    logging_service.log_application_activity(req.app, "open", status)
    logging_service.log_action(
        action="apps_open",
        params={"app": req.app},
        policy_result="allowed",
        result_status=status,
        duration_ms=duration_ms,
        error_code=None if result.ok else "bridge_error",
    )

    if not result.ok:
        raise HTTPException(status_code=502, detail=result.error)
    return {"app": req.app, "result": result.data}
