"""Rule-first Intent Router (docs/PRD.md §6.1/§21).

Deterministic, regex-based matching for the known command shapes in
docs/PRD.md §25 — no LLM involved. Anything that doesn't match falls
through as unmatched, meant to be handed to the local AI in M4 (not
implemented yet, so callers currently get a "needs_ai" result instead).

This is intentionally simple: it covers the PRD's example commands, not
general Indonesian NLP. Extend the patterns here as real usage surfaces
phrasings that should be handled without invoking the model at all.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from tablet_ai.apps.registry import registry

_NUMBER_WORDS = {
    "satu": 1, "dua": 2, "tiga": 3, "empat": 4, "lima": 5,
    "enam": 6, "tujuh": 7, "delapan": 8, "sembilan": 9, "sepuluh": 10,
}


@dataclass
class ParsedCommand:
    action: str
    params: dict[str, Any]


def _parse_number(text: str) -> int | None:
    text = text.strip().lower()
    if text.isdigit():
        return int(text)
    return _NUMBER_WORDS.get(text)


def _resolve_app_key(name: str) -> str | None:
    name = name.strip().lower()
    for app in registry.list():
        if app.key.lower() == name or app.display_name.lower() == name:
            return app.key
    return None


def parse(text: str) -> ParsedCommand | None:
    t = text.strip()
    tl = t.lower().rstrip(".!?")

    # "buka <app>"
    m = re.match(r"^buka\s+(.+)$", tl)
    if m:
        app_key = _resolve_app_key(m.group(1))
        if app_key:
            return ParsedCommand("apps_open", {"app": app_key})

    # "cari <query> di <app>"
    m = re.match(r"^cari\s+(.+?)\s+di\s+(.+)$", tl)
    if m:
        app_key = _resolve_app_key(m.group(2))
        if app_key and registry.has_capability(app_key, "search"):
            return ParsedCommand(
                "browser_search", {"app": app_key, "query": m.group(1).strip()}
            )

    # "baterai berapa" / "berapa baterai"
    if re.search(r"\bbaterai\b", tl) and "berapa" in tl:
        return ParsedCommand("get_device_status", {"metric": "battery"})

    # "turunkan/atur/set brightness ke N persen"
    m = re.search(r"brightness\s+ke\s+(\d+)", tl)
    if m:
        return ParsedCommand("set_brightness", {"level": int(m.group(1))})

    # "turunkan/atur/set volume ke N persen"
    m = re.search(r"volume\s+ke\s+(\d+)", tl)
    if m:
        return ParsedCommand("set_volume", {"level": int(m.group(1))})

    # "tampilkan N error terakhir" (N as digit or Indonesian number word)
    m = re.search(r"tampilkan\s+(\w+)\s+error\s+terakhir", tl)
    if m:
        n = _parse_number(m.group(1))
        if n:
            return ParsedCommand("query_logs", {"level": "error", "limit": n})

    # "rata-rata (penggunaan)? ram (satu jam|24 jam|...) terakhir"
    m = re.search(r"rata-rata.*\bram\b.*?(\d+\s*(?:jam|menit)|satu jam)", tl)
    if m:
        range_ = _normalize_range(m.group(1))
        if range_:
            return ParsedCommand(
                "query_server_metrics",
                {"metric": "ram_used_mb", "aggregation": "average", "range": range_},
            )

    return None


def _normalize_range(text: str) -> str | None:
    text = text.strip().lower()
    mapping = {
        "satu jam": "1h", "1 jam": "1h",
        "15 menit": "15m",
        "6 jam": "6h",
        "24 jam": "24h",
    }
    return mapping.get(text)
