"""Run state: only what cannot be derived, written atomically.

Status lives in the tracker, structure in the workflow; this file holds attempts,
deadlines, the role holding a bead, message ids and approvals. A crash must not
leave a half-written file, so every write goes to a temporary file and is renamed
into place, and resume reconciles with the tracker, the inbox and liveness rather
than trusting memory.
"""

from __future__ import annotations

import json
import os
from typing import Any

STATE_DIR = ".orcflow"


class RunState:
    def __init__(self, root: str, scope: str) -> None:
        self.root = root
        self.scope = scope
        self.dir = os.path.join(root, STATE_DIR)
        self.path = os.path.join(self.dir, f"run-{scope}.json")
        self.lock_path = os.path.join(self.dir, f"{scope}.lock")
        self._locked = False

    def load(self, run_id: str = "") -> dict[str, Any]:
        try:
            with open(self.path, encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, dict):
                return data
        except (OSError, ValueError):
            pass
        return {"run": run_id or f"run-{self.scope}", "scope": self.scope,
                "beads": {}, "approvals": [], "cursor": 0}

    def save(self, data: dict[str, Any]) -> None:
        os.makedirs(self.dir, exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, self.path)

    def lock(self) -> bool:
        os.makedirs(self.dir, exist_ok=True)
        try:
            descriptor = os.open(self.lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            return False
        os.write(descriptor, str(os.getpid()).encode())
        os.close(descriptor)
        self._locked = True
        return True

    def unlock(self) -> None:
        if self._locked:
            try:
                os.unlink(self.lock_path)
            except OSError:
                pass
            self._locked = False

    def reconcile(self, data: dict[str, Any], claimed: list[str],
                  reported: list[str], alive) -> dict[str, Any]:
        """Keep claims that still make sense; drop dead or answered holders."""
        beads = data.setdefault("beads", {})
        for bead, info in list(beads.items()):
            if bead in reported or bead not in claimed:
                beads.pop(bead, None)
                continue
            role = str(info.get("role") or "")
            if role and not alive(role):
                # The holder is gone, not the work: clear the holder so the bead
                # is re-dispatched, keep the attempt count so retries stay bounded.
                info["role"] = ""
                info["message"] = ""
        for bead in claimed:
            beads.setdefault(bead, {"role": "", "attempt": 0, "message": ""})
        return data
