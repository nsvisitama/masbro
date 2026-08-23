from __future__ import annotations

from fastapi import APIRouter

from tablet_ai.api import apps, browser, command, database, device, health, server, status

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(status.router)
api_router.include_router(server.router)
api_router.include_router(device.router)
api_router.include_router(apps.router)
api_router.include_router(browser.router)
api_router.include_router(database.router)
api_router.include_router(command.router)
