"""Phase gates: approval is an event, not a flag.

An approval is appended with who, when, which phase and why; a revocation is
appended too, so the run state tells the truth about what happened. `--yes` is
only a shortcut when the committed policy allows it (`gates.auto: true`),
because a flag on the command line must not be able to silently unlock a repo
that asked for a human.
"""

from __future__ import annotations

import time
from typing import Any


class GateError(ValueError):
    pass


def approve(data: dict[str, Any], phase: str, by: str, note: str = "") -> dict[str, Any]:
    if not phase:
        raise GateError("phase wajib diisi")
    if not by:
        raise GateError("--by wajib diisi: persetujuan tanpa nama tidak diaudit")
    data.setdefault("approvals", []).append(
        {"action": "approve", "phase": phase, "by": by, "note": note,
         "at": time.time()})
    return data


def revoke(data: dict[str, Any], phase: str, by: str, note: str = "") -> dict[str, Any]:
    if not phase:
        raise GateError("phase wajib diisi")
    if not by:
        raise GateError("--by wajib diisi")
    data.setdefault("approvals", []).append(
        {"action": "revoke", "phase": phase, "by": by, "note": note,
         "at": time.time()})
    return data


def approved(data: dict[str, Any], phase: str) -> bool:
    state = False
    for entry in data.get("approvals") or []:
        if str(entry.get("phase")) != phase:
            continue
        state = entry.get("action") != "revoke"
    return state


def require_yes(policy: dict[str, Any], yes: bool) -> None:
    if yes and not bool((policy.get("gates") or {}).get("auto")):
        raise GateError("--yes ditolak: policy gates.auto=false, gerbang ini "
                        "butuh persetujuan manusia")
