"""Central configuration for the Python Agent.

All values are overridable via environment variables so the same code runs
unmodified in dev (this sandbox) and on-device (Ubuntu PRoot on the tablet).
Defaults match the ports and paths described in docs/PRD.md §12/§14.
"""
from __future__ import annotations

import os
from pathlib import Path

# Repo root (src/tablet_ai/agent/config.py -> src/tablet_ai/agent -> src/tablet_ai -> src -> repo root)
REPO_ROOT = Path(__file__).resolve().parents[3]

AGENT_HOST = os.environ.get("TABLET_AI_AGENT_HOST", "127.0.0.1")
AGENT_PORT = int(os.environ.get("TABLET_AI_AGENT_PORT", "8000"))

# Android Bridge (termux_bridge/) — separate process, runs in native Termux,
# not inside this Ubuntu PRoot. See docs/PRD.md §5/§12.
BRIDGE_HOST = os.environ.get("TABLET_AI_BRIDGE_HOST", "127.0.0.1")
BRIDGE_PORT = int(os.environ.get("TABLET_AI_BRIDGE_PORT", "8765"))
BRIDGE_BASE_URL = os.environ.get(
    "TABLET_AI_BRIDGE_URL", f"http://{BRIDGE_HOST}:{BRIDGE_PORT}"
)
BRIDGE_TIMEOUT_S = float(os.environ.get("TABLET_AI_BRIDGE_TIMEOUT_S", "5"))

# llama-server — not wired up until M4 (AI Assistant). Kept here so the
# server-status endpoint has a single place to report on it once M4 exists.
LLAMA_SERVER_HOST = os.environ.get("TABLET_AI_LLAMA_HOST", "127.0.0.1")
LLAMA_SERVER_PORT = int(os.environ.get("TABLET_AI_LLAMA_PORT", "8080"))

DB_PATH = Path(
    os.environ.get("TABLET_AI_DB_PATH", str(REPO_ROOT / "data" / "tablet_ai.db"))
)
SCHEMA_PATH = Path(__file__).resolve().parent.parent / "database" / "schema.sql"

APP_REGISTRY_PATH = Path(
    os.environ.get(
        "TABLET_AI_APP_REGISTRY_PATH", str(REPO_ROOT / "config" / "app_registry.json")
    )
)

# Memory Budget Enforcement (FR-015a, docs/PRD.md §3.1/§9.1). Default
# threshold chosen conservatively within the "~300-400MB buffer" band from
# the PRD's memory budget table — tune after real on-device soak testing.
MEMORY_THRESHOLD_MB = int(os.environ.get("TABLET_AI_MEMORY_THRESHOLD_MB", "300"))
MEMORY_CHECK_INTERVAL_S = float(os.environ.get("TABLET_AI_MEMORY_CHECK_INTERVAL_S", "10"))

# Monitoring cadence (docs/PRD.md §22): live status ~5-10s, historical
# snapshot write ~30-60s.
METRICS_SAMPLE_INTERVAL_S = float(os.environ.get("TABLET_AI_METRICS_SAMPLE_INTERVAL_S", "10"))
METRICS_SNAPSHOT_INTERVAL_S = float(os.environ.get("TABLET_AI_METRICS_SNAPSHOT_INTERVAL_S", "60"))

# Query service safety limits (docs/PRD.md §14 Database Security).
QUERY_ROW_LIMIT_DEFAULT = int(os.environ.get("TABLET_AI_QUERY_ROW_LIMIT_DEFAULT", "100"))
QUERY_ROW_LIMIT_MAX = int(os.environ.get("TABLET_AI_QUERY_ROW_LIMIT_MAX", "1000"))
QUERY_TIMEOUT_S = float(os.environ.get("TABLET_AI_QUERY_TIMEOUT_S", "3"))
