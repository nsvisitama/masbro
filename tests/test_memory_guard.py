import asyncio

import pytest

from tablet_ai.monitoring.memory_guard import MemoryGuard


class _FakeVM:
    def __init__(self, available_bytes):
        self.available = available_bytes


def test_callback_fires_when_below_threshold(monkeypatch, temp_db):
    guard = MemoryGuard(threshold_mb=300)
    fired = []
    guard.register(lambda available_mb: fired.append(available_mb))

    monkeypatch.setattr(
        "tablet_ai.monitoring.memory_guard.psutil.virtual_memory",
        lambda: _FakeVM(200 * 1024 * 1024),
    )

    asyncio.run(guard.check_once())

    assert fired == [pytest.approx(200.0)]
    assert guard.state.triggered is True
    assert guard.state.trigger_count == 1


def test_callback_does_not_fire_above_threshold(monkeypatch, temp_db):
    guard = MemoryGuard(threshold_mb=300)
    fired = []
    guard.register(lambda available_mb: fired.append(available_mb))

    monkeypatch.setattr(
        "tablet_ai.monitoring.memory_guard.psutil.virtual_memory",
        lambda: _FakeVM(500 * 1024 * 1024),
    )

    asyncio.run(guard.check_once())

    assert fired == []
    assert guard.state.triggered is False


def test_trigger_count_only_increments_on_transition(monkeypatch, temp_db):
    guard = MemoryGuard(threshold_mb=300)
    guard.register(lambda available_mb: None)
    monkeypatch.setattr(
        "tablet_ai.monitoring.memory_guard.psutil.virtual_memory",
        lambda: _FakeVM(200 * 1024 * 1024),
    )

    asyncio.run(guard.check_once())
    asyncio.run(guard.check_once())
    asyncio.run(guard.check_once())

    # Still below threshold across all 3 checks -> only the first transition counts.
    assert guard.state.trigger_count == 1


def test_async_callback_is_awaited(monkeypatch, temp_db):
    guard = MemoryGuard(threshold_mb=300)
    fired = []

    async def cb(available_mb):
        fired.append(available_mb)

    guard.register(cb)
    monkeypatch.setattr(
        "tablet_ai.monitoring.memory_guard.psutil.virtual_memory",
        lambda: _FakeVM(100 * 1024 * 1024),
    )

    asyncio.run(guard.check_once())

    assert fired == [pytest.approx(100.0)]
