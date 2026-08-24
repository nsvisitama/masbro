"""Shared shape for what an app adapter hands back to the API layer.

An adapter never talks to the Android Bridge directly — it only builds a
BridgeAction describing *what* to do; api/apps.py is what actually calls
bridge_client with it. This keeps "what intent to construct" (pure,
testable logic) separate from "how to send it to Android" (needs the real
device/Termux Bridge to verify).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import quote


@dataclass(frozen=True)
class BridgeAction:
    method: str  # "open_app" | "send_intent"
    package: str
    uri: str | None = None
    extra: dict[str, Any] | None = None


def urlencode_query(query: str) -> str:
    return quote(query, safe="")
