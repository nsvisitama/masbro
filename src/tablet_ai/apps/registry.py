"""App Registry (docs/PRD.md §8) — the single source of truth for which
apps exist and what they're allowed to do. The AI/command layer may only
invoke a capability that's listed here for that app; there is no arbitrary
app control (docs/PRD.md §8).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from tablet_ai.agent import config


@dataclass(frozen=True)
class AppEntry:
    key: str
    package: str
    display_name: str
    capabilities: tuple[str, ...]


class AppRegistry:
    def __init__(self, path: Path | None = None) -> None:
        self._path = path or config.APP_REGISTRY_PATH
        self._apps: dict[str, AppEntry] = {}
        self.reload()

    def reload(self) -> None:
        raw = json.loads(self._path.read_text())
        apps: dict[str, AppEntry] = {}
        for key, entry in raw.items():
            apps[key] = AppEntry(
                key=key,
                package=entry["package"],
                display_name=entry.get("display_name", key),
                capabilities=tuple(entry.get("capabilities", [])),
            )
        self._apps = apps

    def list(self) -> list[AppEntry]:
        return list(self._apps.values())

    def get(self, key: str) -> AppEntry | None:
        return self._apps.get(key)

    def has_capability(self, key: str, capability: str) -> bool:
        app = self.get(key)
        return app is not None and capability in app.capabilities

    def as_dict(self) -> dict[str, dict]:
        return {
            key: {
                "package": app.package,
                "display_name": app.display_name,
                "capabilities": list(app.capabilities),
            }
            for key, app in self._apps.items()
        }


# Module-level singleton, loaded once at import time.
registry = AppRegistry()
