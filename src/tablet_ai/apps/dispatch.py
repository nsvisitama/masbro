"""Maps a registry app key to its adapter and builds the right BridgeAction.

Centralizing this (rather than scattering "if app == 'brave': ..." across
the API layer) keeps it in one testable place, and is the single point that
enforces "AI/API callers may only invoke a capability the registry actually
lists for that app" (docs/PRD.md §8).
"""
from __future__ import annotations

from tablet_ai.apps import brave, file_manager, generic_intent, maps, youtube
from tablet_ai.apps.base import BridgeAction
from tablet_ai.apps.registry import registry


class CapabilityError(ValueError):
    """App unknown, or doesn't support the requested capability."""


_DEDICATED_OPEN = {
    "brave": brave.build_open,
    "youtube": youtube.build_open,
    "maps": maps.build_open,
    "file_manager": file_manager.build_open,
}


def _require(app_key: str, capability: str) -> None:
    app = registry.get(app_key)
    if app is None:
        raise CapabilityError(f"unknown app: {app_key}")
    if capability not in app.capabilities:
        raise CapabilityError(f"'{app_key}' does not support capability '{capability}'")


def build_open_action(app_key: str) -> BridgeAction:
    _require(app_key, "open")
    builder = _DEDICATED_OPEN.get(app_key)
    if builder is not None:
        return builder()
    app = registry.get(app_key)
    assert app is not None  # _require already checked
    return generic_intent.build_open(app.package)


def build_search_action(app_key: str, query: str) -> BridgeAction:
    _require(app_key, "search")
    if app_key == "brave":
        return brave.build_search(query)
    raise CapabilityError(f"no search adapter implemented for '{app_key}'")


def build_open_url_action(app_key: str, url: str) -> BridgeAction:
    _require(app_key, "open_url")
    if app_key == "brave":
        return brave.build_open_url(url)
    if app_key == "youtube":
        return youtube.build_open_url(url)
    app = registry.get(app_key)
    assert app is not None
    return generic_intent.build_open_url(app.package, url)


def build_search_location_action(app_key: str, location: str) -> BridgeAction:
    _require(app_key, "search_location")
    if app_key == "maps":
        return maps.build_search_location(location)
    raise CapabilityError(f"no search_location adapter implemented for '{app_key}'")


def build_navigate_action(app_key: str, location: str) -> BridgeAction:
    _require(app_key, "navigate")
    if app_key == "maps":
        return maps.build_navigate(location)
    raise CapabilityError(f"no navigate adapter implemented for '{app_key}'")
