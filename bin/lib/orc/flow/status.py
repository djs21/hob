"""Status and audit: what is happening, and what happened without proof.

`audit` answers the only question that matters after a run: is there a bead marked
closed that no acceptance ever verified? A bypass that closes a bead gains
nothing here, because the record is missing and the report says so.
"""

from __future__ import annotations

import os
from typing import Any


def ordered_beads(doc: dict[str, Any]) -> list[str]:
    return [str(bead) for phase in doc.get("phases") or []
            for bead in (phase.get("beads") or [])]


def summary(data: dict[str, Any], doc: dict[str, Any], tracker: Any) -> dict[str, Any]:
    beads = data.get("beads") or {}
    rows = []
    for bead in ordered_beads(doc):
        info = dict(beads.get(bead) or {})
        rows.append({"bead": bead, "status": _status(tracker, bead),
                     "attempt": int(info.get("attempt") or 0),
                     "role": str(info.get("role") or "-"),
                     "verified": bool(info.get("verified"))})
    return {"run": data.get("run", ""), "scope": data.get("scope", ""),
            "beads": rows, "approvals": len(data.get("approvals") or [])}


def audit(data: dict[str, Any], doc: dict[str, Any], tracker: Any) -> list[str]:
    problems = []
    for bead in ordered_beads(doc):
        if _status(tracker, bead) != "CLOSED":
            continue
        if not (data.get("beads") or {}).get(bead, {}).get("verified"):
            problems.append(f"{bead}: CLOSED tanpa record acceptance")
    return problems


def render(report: dict[str, Any], problems: list[str] | None = None) -> str:
    lines = [f"RUN {report['run']} scope={report['scope']} "
             f"approvals={report['approvals']}"]
    for row in report["beads"]:
        lines.append(f"  {row['bead']}: {row['status'] or '?'} "
                     f"attempt={row['attempt']} role={row['role']} "
                     f"verified={'yes' if row['verified'] else 'no'}")
    for problem in problems or []:
        lines.append(f"  audit: {problem}")
    return "\n".join(lines)


def _status(tracker: Any, bead: str) -> str:
    status = getattr(tracker, "status", None)
    if callable(status):
        return str(status(bead) or "")
    return ""


def state_file(root: str, scope: str) -> str:
    return os.path.join(root, ".orcflow", f"run-{scope}.json")
