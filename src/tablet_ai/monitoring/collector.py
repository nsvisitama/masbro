"""Server metrics collector (docs/PRD.md §22).

Two cadences, matching the PRD: a cheap in-memory snapshot refreshed often
for live status endpoints, and a periodic write to server_metrics for
history. Both run as asyncio background tasks started from agent/main.py.
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass

import psutil

from tablet_ai.agent import config
from tablet_ai.database import logging_service

_process_start = time.monotonic()


@dataclass
class ServerSnapshot:
    cpu_pct: float
    ram_used_mb: float
    ram_available_mb: float
    ram_total_mb: float
    uptime_s: float
    # ai_ram_mb stays None until M4 wires up llama-server RSS tracking.
    ai_ram_mb: float | None = None


class MetricsCollector:
    """Holds the latest snapshot in memory; refresh() updates it."""

    def __init__(self) -> None:
        self._latest: ServerSnapshot | None = None
        self._lock = asyncio.Lock()

    def refresh_sync(self) -> ServerSnapshot:
        vm = psutil.virtual_memory()
        cpu_pct = psutil.cpu_percent(interval=None)
        snap = ServerSnapshot(
            cpu_pct=cpu_pct,
            ram_used_mb=(vm.total - vm.available) / (1024 * 1024),
            ram_available_mb=vm.available / (1024 * 1024),
            ram_total_mb=vm.total / (1024 * 1024),
            uptime_s=time.monotonic() - _process_start,
        )
        self._latest = snap
        return snap

    @property
    def latest(self) -> ServerSnapshot | None:
        return self._latest

    async def run_live_loop(self, interval_s: float | None = None) -> None:
        """Refreshes the in-memory snapshot every `interval_s` seconds, forever."""
        interval_s = interval_s or config.METRICS_SAMPLE_INTERVAL_S
        # psutil.cpu_percent(interval=None) needs one throwaway call to
        # establish a baseline before readings are meaningful.
        psutil.cpu_percent(interval=None)
        while True:
            await asyncio.sleep(interval_s)
            try:
                self.refresh_sync()
            except Exception as exc:  # pragma: no cover - defensive, keep loop alive
                logging_service.log_system_event(
                    "warning", "monitoring", f"collector refresh failed: {exc}"
                )

    async def run_snapshot_loop(self, interval_s: float | None = None) -> None:
        """Writes a server_metrics row every `interval_s` seconds, forever."""
        interval_s = interval_s or config.METRICS_SNAPSHOT_INTERVAL_S
        while True:
            await asyncio.sleep(interval_s)
            snap = self._latest or self.refresh_sync()
            try:
                logging_service.write_server_metrics_snapshot(
                    cpu_pct=snap.cpu_pct,
                    ram_used_mb=snap.ram_used_mb,
                    ram_available_mb=snap.ram_available_mb,
                    ai_ram_mb=snap.ai_ram_mb,
                    uptime_s=snap.uptime_s,
                )
            except Exception as exc:  # pragma: no cover - defensive, keep loop alive
                logging_service.log_system_event(
                    "warning", "monitoring", f"snapshot write failed: {exc}"
                )


# Module-level singleton — one collector per process, shared by the API layer.
collector = MetricsCollector()
