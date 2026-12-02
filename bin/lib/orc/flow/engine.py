"""The loop, and the only place that mutates the world.

`plan_next()` decides one step from the tracker, the workflow and the run state;
`apply()` performs it. Keeping the decision separate from the action is what
makes the loop testable without a socket, a pane or a real agent.

Close follows the policy: the owner named there closes, or the Orc is asked. The
tracker is exported at the end; git is never touched.
"""

from __future__ import annotations

import os
import re
import shlex
import subprocess
from typing import Any

from . import policy as policy_mod
from .clock import Clock

BEAD_IN_SUBJECT = re.compile(r"\[([A-Za-z0-9._:-]{1,64})\]")


class Engine:
    def __init__(self, root: str, scope: str, policy: dict[str, Any],
                 doc: dict[str, Any], tracker: Any, transport: Any,
                 placement: Any, vcs: Any, state: Any, wait: Any = None) -> None:
        self.root = root
        self.scope = scope
        self.policy = policy
        self.doc = doc
        self.tracker = tracker
        self.transport = transport
        self.placement = placement
        self.vcs = vcs
        self.state = state
        self.wait = wait
        self.clock = Clock(dict(policy.get("budgets") or {}))
        self.steps = dict(doc.get("steps") or {})
        self.ordered = [str(bead) for phase in doc.get("phases") or []
                        for bead in (phase.get("beads") or [])]
        self.asked: list[str] = []

    # -- decision -------------------------------------------------------
    def plan_next(self, now: float = 0.0) -> tuple[str, dict[str, Any]]:
        import time
        now = now or time.time()
        data = self.state.load()
        held = dict(data.get("beads") or {})
        reports = self._reports()
        # A report is evidence of work even when the run state was lost (crash,
        # resume from a fresh file): acceptance still has to pass before close.
        for bead in self.ordered:
            if bead in reports:
                return "verify", {"bead": bead, "path": reports[bead]}
        pending = self._pending_gate(data)
        if pending:
            return "gate", {"phase": pending}
        ready = set(self.tracker.ready())
        for bead in self.ordered:
            if self._closed(bead) or bead in held or bead not in ready:
                continue
            step = dict(self.steps.get(bead) or {})
            role = self.placement.pick(str(step.get("capability") or "default"))
            if not role:
                return "blocked", {"bead": bead,
                                   "reason": "tidak ada role hidup untuk capability "
                                             f"{step.get('capability') or 'default'}"}
            return "dispatch", {"bead": bead, "role": role,
                                "order": str(step.get("order") or ""),
                                "acceptance": str(step.get("acceptance") or ""),
                                "size": str(step.get("size") or "M")}
        if all(self._closed(bead) for bead in self.ordered):
            return "done", {"exported": self.tracker.export()}
        if held:
            return "wait", {"deadline": self.clock.stall_seconds}
        return "idle", {"reason": "tidak ada bead siap dan tidak ada yang dipegang"}

    # -- action ---------------------------------------------------------
    def apply(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        import time
        data = self.state.load()
        beads = data.setdefault("beads", {})
        if action == "dispatch":
            bead = payload["bead"]
            self.tracker.claim(bead, "orcflow")
            self.transport.order(payload["role"], payload["order"], bead)
            entry = beads.setdefault(bead, {"attempt": 0, "role": ""})
            entry.update({"role": payload["role"], "started": time.time(),
                          "worktree": str(payload.get("worktree") or ""),
                          "checked": time.time(), "extensions": 0,
                          "size": payload.get("size") or "M",
                          "fingerprint": self.vcs.fingerprint(),
                          "acceptance": payload.get("acceptance") or "",
                          "budget": entry.get("budget")
                          or self.clock.budget(payload.get("size") or "M")})
            entry["attempt"] = int(entry.get("attempt") or 0) + 1
            self.state.save(data)
            return {"dispatched": bead, "role": payload["role"]}
        if action == "verify":
            bead = payload["bead"]
            entry = dict(beads.get(bead) or {})
            acceptance = str(entry.get("acceptance") or "")
            verdict = self._run_acceptance(acceptance,
                                           str(entry.get("worktree") or ""))
            if verdict == 0:
                entry["verified"] = True
                self._consume(data, payload.get("path"))
                beads[bead] = entry
                self._close(bead, entry)
                beads.pop(bead, None)
                self.state.save(data)
                return {"verified": bead, "closed": True}
            entry["attempt"] = int(entry.get("attempt") or 0) + 1
            max_attempts = int((self.steps.get(bead, {}) or {}).get("retry", {}).get("max", 2))
            if entry["attempt"] > max_attempts:
                self._consume(data, payload.get("path"))
                self.tracker.block(bead, "acceptance gagal")
                self._ask(f"BLOCKED: {bead} gagal acceptance setelah {entry['attempt']} attempt")
                beads.pop(bead, None)
                self.state.save(data)
                return {"verified": bead, "closed": False, "blocked": True}
            entry["role"] = ""
            entry["message"] = ""
            beads[bead] = entry
            self.state.save(data)
            return {"verified": bead, "closed": False, "retry": True}
        if action == "done":
            verify = str((self.policy.get("verify") or {}).get("global") or "")
            if verify:
                code = self._run_acceptance(verify)
                if code != 0:
                    # The global gate runs in the main checkout, after merges, and
                    # a red tree means the run is not done, whatever the tracker says.
                    return {"done": False, "failed": True, "verify": code}
            return {"done": True, "exported": self.tracker.export()}
        if action in ("blocked", "gate"):
            self._ask(f"{action.upper()}: {payload}")
            return {"asked": True}
        if action == "wait":
            if self.wait is None:
                return {"event": "idle"}
            kind, line = self.wait.wait(float(payload.get("deadline") or 30))
            return {"event": kind, "line": line}
        return {"idle": True}

    # -- helpers --------------------------------------------------------
    def _consume(self, data: dict[str, Any], path: Any) -> None:
        """A report is processed once; otherwise the inbox re-verifies forever."""
        if not path:
            return
        consumed = list(data.get("consumed") or [])
        if str(path) not in consumed:
            consumed.append(str(path))
        data["consumed"] = consumed

    def _close(self, bead: str, entry: dict[str, Any]) -> None:
        authority = dict(self.policy.get("authority") or {})
        owner = str(authority.get("close") or "none")
        if owner == "orcflow" and authority.get("autonomy"):
            self.tracker.close(bead)
            return
        self._ask(f"siap close: {bead} (acceptance lulus, attempt "
                  f"{entry.get('attempt')})")

    def _ask(self, text: str) -> None:
        self.asked.append(text)
        try:
            self.transport.ask(text)
        except Exception:  # noqa: BLE001 - a failed ask must not stop the loop
            pass

    def _run_acceptance(self, acceptance: str, cwd: str = "") -> int:
        if not acceptance:
            return 1
        where = cwd or self.root
        argv = shlex.split(acceptance)
        if len(argv) == 1 and os.path.exists(os.path.join(where, argv[0])):
            argv = ["sh", os.path.join(where, argv[0])]
        try:
            return subprocess.run(argv, cwd=where, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, check=False,
                                  timeout=600).returncode
        except (OSError, subprocess.SubprocessError):
            return 127

    def _closed(self, bead: str) -> bool:
        status = getattr(self.tracker, "status", None)
        if callable(status):
            return str(status(bead)) == "CLOSED"
        return False

    def _reports(self) -> dict[str, str]:
        found: dict[str, str] = {}
        consumed = set(self.state.load().get("consumed") or [])
        base = policy_mod.mailbox_root(self.root, self.policy)
        directory = os.path.join(base, "inbox", self.scope)
        if not os.path.isdir(directory):
            return found
        for name in sorted(os.listdir(directory)):
            if not name.endswith(".md"):
                continue
            path = os.path.join(directory, name)
            try:
                with open(path, encoding="utf-8") as handle:
                    text = handle.read()
            except OSError:
                continue
            if path in consumed:
                continue
            bead = _bead_of(text)
            if bead:
                found[bead] = path
        return found

    def _pending_gate(self, data: dict[str, Any]) -> str:
        approved = {str(item.get("phase")) for item in data.get("approvals") or []
                    if item.get("action") != "revoke"}
        gates = dict(self.policy.get("gates") or {})
        wanted = set(str(phase) for phase in (gates.get("phases") or []))
        for phase in self.doc.get("phases") or []:
            phase_id = str(phase.get("id") or "")
            gated = bool(phase.get("gate")) or phase_id in wanted
            if gated and phase_id not in approved:
                return phase_id
        return ""


def _bead_of(text: str) -> str:
    """The bead id a report carries, in any of the three accepted shapes.

    Workers write `bead:` in the front matter (orcmail report --bead), `BEAD:` as
    the first body line, or `[id]` at the start of the subject. The machine should
    be tolerant here: forcing every order template to use one spelling is a
    documentation problem, not a correctness guarantee.
    """
    front = ""
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            front = text[3:end]
    if front:
        fields: dict[str, str] = {}
        for line in front.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                fields[key.strip()] = value.strip()
        if fields.get("bead"):
            return fields["bead"]
        match = BEAD_IN_SUBJECT.search(fields.get("subject", ""))
        if match:
            return match.group(1)
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("BEAD:"):
            return stripped.split(":", 1)[1].strip()
        if stripped.startswith("[") and stripped.endswith("]") and "" not in stripped:
            return stripped[1:-1]
    return ""
