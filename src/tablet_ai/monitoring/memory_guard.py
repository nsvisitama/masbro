"""Memory Budget Enforcement — FR-015a (docs/PRD.md §16).

Watches available RAM; when it drops below the configured threshold, fires
every registered callback. The mechanism is generic on purpose: M4 (AI
Assistant) is expected to register a callback here that unloads
llama-server (FR-015b), but that wiring doesn't exist yet in M1-M3, so for
now the only registered callback logs a system_event. This still lets the
threshold-crossing mechanism itself be exercised and tested before M4
exists.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Awaitable, Callable

import psutil

from tablet_ai.agent import config
from tablet_ai.database import logging_service

Callback = Callable[[float], "Awaitable[None] | None"]


@dataclass
class MemoryGuardState:
    threshold_mb: float
    last_available_mb: float | None = None
    triggered: bool = False
    trigger_count: int = 0


class MemoryGuard:
    def __init__(self, threshold_mb: float | None = None) -> None:
        self.state = MemoryGuardState(
            threshold_mb=threshold_mb or config.MEMORY_THRESHOLD_MB
        )
        self._callbacks: list[Callback] = []

    def register(self, callback: Callback) -> None:
        self._callbacks.append(callback)

    async def check_once(self) -> MemoryGuardState:
        available_mb = psutil.virtual_memory().available / (1024 * 1024)
        self.state.last_available_mb = available_mb
        if available_mb < self.state.threshold_mb:
            if not self.state.triggered:
                self.state.trigger_count += 1
                logging_service.log_system_event(
                    "warning",
                    "memory_guard",
                    f"available RAM {available_mb:.1f}MB below threshold "
                    f"{self.state.threshold_mb}MB — firing {len(self._callbacks)} callback(s)",
                )
            self.state.triggered = True
            for cb in self._callbacks:
                result = cb(available_mb)
                if asyncio.iscoroutine(result):
                    await result
        else:
            self.state.triggered = False
        return self.state

    async def run_loop(self, interval_s: float | None = None) -> None:
        interval_s = interval_s or config.MEMORY_CHECK_INTERVAL_S
        while True:
            try:
                await self.check_once()
            except Exception as exc:  # pragma: no cover - defensive, keep loop alive
                logging_service.log_system_event(
                    "warning", "memory_guard", f"check failed: {exc}"
                )
            await asyncio.sleep(interval_s)


def _default_unload_placeholder(available_mb: float) -> None:
    # TODO(M4): replace with an actual llama-server unload call once the AI
    # Assistant milestone wires up a model process to unload.
    logging_service.log_system_event(
        "info",
        "memory_guard",
        f"would unload AI model here (M4 not implemented yet) — available={available_mb:.1f}MB",
    )


# Module-level singleton, mirroring monitoring/collector.py.
memory_guard = MemoryGuard()
memory_guard.register(_default_unload_placeholder)
