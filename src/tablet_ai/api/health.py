from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
async def health() -> dict:
    """Bare liveness check (FR-015) — always 200 if the process can answer."""
    return {"status": "ok"}
