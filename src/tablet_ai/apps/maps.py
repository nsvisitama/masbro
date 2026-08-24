"""Google Maps adapter (docs/PRD.md §8). Capabilities: open, search_location, navigate.

NOT verified on-device — see the caveat in apps/brave.py. Uses the standard
`geo:` and `google.navigation:` URI schemes.
"""
from __future__ import annotations

from tablet_ai.apps.base import BridgeAction, urlencode_query

PACKAGE = "com.google.android.apps.maps"


def build_open() -> BridgeAction:
    return BridgeAction(method="open_app", package=PACKAGE)


def build_search_location(location: str) -> BridgeAction:
    uri = f"geo:0,0?q={urlencode_query(location)}"
    return BridgeAction(method="send_intent", package=PACKAGE, uri=uri)


def build_navigate(location: str) -> BridgeAction:
    uri = f"google.navigation:q={urlencode_query(location)}"
    return BridgeAction(method="send_intent", package=PACKAGE, uri=uri)
