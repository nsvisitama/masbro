"""Brave Browser adapter (docs/PRD.md §7/§8). Capabilities: open, search, open_url.

NOT verified on-device — these build standard Android implicit-intent URIs
per public conventions; the Android Bridge is what actually dispatches them
via `am`/`termux-open-url` in Termux. Confirm on the tablet before relying
on this for anything user-facing.
"""
from __future__ import annotations

from tablet_ai.apps.base import BridgeAction, urlencode_query

PACKAGE = "com.brave.browser"


def build_open() -> BridgeAction:
    return BridgeAction(method="open_app", package=PACKAGE)


def build_search(query: str) -> BridgeAction:
    url = f"https://search.brave.com/search?q={urlencode_query(query)}"
    return BridgeAction(method="send_intent", package=PACKAGE, uri=url)


def build_open_url(url: str) -> BridgeAction:
    return BridgeAction(method="send_intent", package=PACKAGE, uri=url)
