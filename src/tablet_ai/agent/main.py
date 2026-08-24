"""Python Agent entrypoint (docs/PRD.md §5/§19).

Run with:
    uvicorn tablet_ai.agent.main:app --host 127.0.0.1 --port 8000

(from the repo root, with src/ on PYTHONPATH — see requirements.txt and
docs/PRD.md §14 for the intended package layout).
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from tablet_ai.agent import config
from tablet_ai.api.router import api_router
from tablet_ai.apps.registry import registry
from tablet_ai.database import logging_service
from tablet_ai.database.connection import init_db
from tablet_ai.monitoring.collector import collector
from tablet_ai.monitoring.memory_guard import memory_guard

_background_tasks: list[asyncio.Task] = []


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    logging_service.sync_applications(registry.as_dict())
    logging_service.log_system_event("info", "startup", "Python Agent starting")

    _background_tasks.append(asyncio.create_task(collector.run_live_loop()))
    _background_tasks.append(asyncio.create_task(collector.run_snapshot_loop()))
    _background_tasks.append(
        asyncio.create_task(
            memory_guard.run_loop(config.MEMORY_CHECK_INTERVAL_S)
        )
    )

    yield

    for task in _background_tasks:
        task.cancel()
    logging_service.log_system_event("info", "startup", "Python Agent shutting down")


app = FastAPI(title="masbro Python Agent", version="0.1.0", lifespan=lifespan)
app.include_router(api_router)
