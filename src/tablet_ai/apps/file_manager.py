"""File Manager adapter (docs/PRD.md §8/§24). Capability: open.

No dedicated intent shape needed beyond a plain launch, so this just wraps
generic_intent. Kept as its own module (matching the repo layout in
docs/PRD.md §24) in case a device-specific launch method is needed later —
see the package-name caveat in config/app_registry.json.
"""
from __future__ import annotations

from tablet_ai.apps import generic_intent
from tablet_ai.apps.base import BridgeAction

PACKAGE = "com.android.documentsui"


def build_open(package: str = PACKAGE) -> BridgeAction:
    return generic_intent.build_open(package)
