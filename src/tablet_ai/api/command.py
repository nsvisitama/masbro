"""POST /api/v1/command — text/voice command entrypoint (FR-001, docs/PRD.md §6.1).

Rule-first: known command shapes are handled deterministically via
command_parser, without ever invoking an LLM. Anything unmatched is logged
and returned with needs_ai=true — there is no local AI to hand it to until
M4 exists, so the caller gets a clear "not handled yet" rather than a
fabricated response.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from tablet_ai.agent.command_parser import ParsedCommand, parse
from tablet_ai.api.apps import dispatch_bridge_action
from tablet_ai.apps.dispatch import CapabilityError, build_open_action, build_search_action
from tablet_ai.database import logging_service, query_service
from tablet_ai.device import bridge_client

router = APIRouter()


class CommandRequest(BaseModel):
    text: str
    source: str = "text"  # "text" | "voice"


async def _execute(parsed: ParsedCommand) -> dict:
    action, params = parsed.action, parsed.params

    if action == "apps_open":
        bridge_action = build_open_action(params["app"])
        result = await dispatch_bridge_action(bridge_action)
        return {"action": action, "ok": result.ok, "data": result.data, "error": result.error}

    if action == "browser_search":
        bridge_action = build_search_action(params["app"], params["query"])
        result = await dispatch_bridge_action(bridge_action)
        return {"action": action, "ok": result.ok, "data": result.data, "error": result.error}

    if action == "get_device_status" and params.get("metric") == "battery":
        result = await bridge_client.get_battery()
        return {"action": action, "ok": result.ok, "data": result.data, "error": result.error}

    if action == "set_brightness":
        result = await bridge_client.set_brightness(params["level"])
        return {"action": action, "ok": result.ok, "data": result.data, "error": result.error}

    if action == "set_volume":
        result = await bridge_client.set_volume(params["level"])
        return {"action": action, "ok": result.ok, "data": result.data, "error": result.error}

    if action == "query_logs":
        qr = query_service.query_logs(params.get("level"), params.get("limit"))
        return {"action": action, "ok": True, "data": {"rows": qr.rows, "truncated": qr.truncated}}

    if action == "query_server_metrics":
        qr = query_service.query_server_metrics(
            params["metric"], params["aggregation"], params["range"]
        )
        return {"action": action, "ok": True, "data": {"rows": qr.rows, "truncated": qr.truncated}}

    raise ValueError(f"parsed action '{action}' has no executor")  # pragma: no cover


@router.post("/command")
async def command(req: CommandRequest) -> dict:
    parsed = parse(req.text)

    if parsed is None:
        logging_service.log_command(req.source, req.text, None, "unmatched")
        return {"matched": False, "needs_ai": True, "text": req.text}

    logging_service.log_command(
        req.source, req.text, {"action": parsed.action, "params": parsed.params}, "matched"
    )

    try:
        result = await _execute(parsed)
    except CapabilityError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except query_service.QueryError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"matched": True, "needs_ai": False, "text": req.text, **result}
