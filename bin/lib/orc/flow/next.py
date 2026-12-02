"""`orcflow next`: one directive, so an agent never has to guess.

This is the agent-first hinge. The machine holds the plan; the agent asks what to
do and gets a single line it can act on, plus what a worker owes: read the inbox,
work, then report with the bead id in the subject.
"""

from __future__ import annotations

from typing import Any


def directive(engine: Any, as_worker: bool = False) -> str:
    if as_worker:
        data = engine.state.load()
        held = [bead for bead, info in (data.get("beads") or {}).items()
                if str((info or {}).get("role") or "")]
        if held:
            bead = sorted(held)[0]
            return (f'NEXT bead={bead} action=work '
                    f'report="[{bead}] <ringkas> --status ok"')
        return "NEXT action=read-inbox (orcmail inbox)"
    action, payload = engine.plan_next()
    if action == "dispatch":
        return (f"NEXT bead={payload['bead']} action=dispatch "
                f"role={payload['role']} order={payload['order']} "
                f"acceptance={payload['acceptance']}")
    if action == "verify":
        return f"NEXT bead={payload['bead']} action=verify"
    if action == "gate":
        return (f"NEXT phase={payload['phase']} action=gate "
                f"(orcflow approve <run> --phase {payload['phase']} --by <nama>)")
    if action == "wait":
        return f"NEXT action=wait deadline={int(payload.get('deadline') or 0)}s"
    if action == "blocked":
        return f"NEXT bead={payload.get('bead', '?')} action=ask role-missing"
    if action == "done":
        return "NEXT action=done"
    return f"NEXT action={action}"
