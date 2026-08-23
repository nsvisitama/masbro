"""Fallback adapter for any registered app that doesn't have a dedicated
adapter module (docs/PRD.md §8/§24) — e.g. file_manager. Only supports the
"open" and "open_url" capabilities generically; anything more specific
(search, navigate, ...) needs its own adapter like brave.py/maps.py.
"""
from __future__ import annotations

from tablet_ai.apps.base import BridgeAction


def build_open(package: str) -> BridgeAction:
    return BridgeAction(method="open_app", package=package)


def build_open_url(package: str, url: str) -> BridgeAction:
    return BridgeAction(method="send_intent", package=package, uri=url)
