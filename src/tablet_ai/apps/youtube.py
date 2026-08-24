"""YouTube adapter (docs/PRD.md §8). Capabilities: open, open_url.

NOT verified on-device — see the caveat in apps/brave.py.
"""
from __future__ import annotations

from tablet_ai.apps.base import BridgeAction

PACKAGE = "com.google.android.youtube"


def build_open() -> BridgeAction:
    return BridgeAction(method="open_app", package=PACKAGE)


def build_open_url(url: str) -> BridgeAction:
    return BridgeAction(method="send_intent", package=PACKAGE, uri=url)
