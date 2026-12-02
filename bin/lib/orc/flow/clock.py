"""Two clocks: is the worker stalled, or is the bead simply big?

A blind timeout punishes legitimate long work and hides the orchestrator's own
mistake. So: a *stall* clock that asks for evidence of movement before acting,
and a *budget* clock that is absolute. An extension is allowed only while the
git fingerprint keeps changing, and only a bounded number of times. Two different
roles failing on the same bead means the bead is mis-sized: it goes back to the
Orc to be split, not to another retry.
"""

from __future__ import annotations

import re
from typing import Any

UNITS = {"s": 1, "m": 60, "h": 3600}
DEFAULT_SIZE = "M"


def parse_seconds(text: str) -> int | None:
    match = re.fullmatch(r"\s*(\d+)\s*([smh])\s*", str(text))
    if not match:
        return None
    return int(match.group(1)) * UNITS[match.group(2)]


class Clock:
    def __init__(self, budgets: dict[str, Any]) -> None:
        self.budgets = dict(budgets or {})
        self.max_extension = int(self.budgets.get("max_extension", 2))
        self.stall_seconds = parse_seconds(str(self.budgets.get("stall", "12m"))) or 720

    def budget(self, size: str = DEFAULT_SIZE) -> int:
        return parse_seconds(str(self.budgets.get(size.upper(), "60m"))) or 3600

    def evaluate(self, entry: dict[str, Any], fingerprint: str,
                 now: float) -> str:
        started = float(now if entry.get("started") is None else entry["started"])
        budget = float(entry.get("budget") or self.budget(str(entry.get("size") or DEFAULT_SIZE)))
        if now - started >= budget:
            return "budget"
        last = float(started if entry.get("checked") is None else entry["checked"])
        if now - last < self.stall_seconds:
            return "ok"
        if fingerprint != str(entry.get("fingerprint") or ""):
            if int(entry.get("extensions") or 0) >= self.max_extension:
                return "budget"
            entry["extensions"] = int(entry.get("extensions") or 0) + 1
            entry["fingerprint"] = fingerprint
            entry["checked"] = now
            return "extend"
        return "stall"

    def mis_sized(self, history: list[dict[str, Any]]) -> bool:
        roles = {str(item.get("role") or "") for item in history}
        return len(roles - {""}) >= 2 and len(history) >= 2
