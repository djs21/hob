"""Tracker adapter: status is the tracker's job, never the run state's.

Kinds: ``sbeads``/``bd``/``github`` use the command templates in the policy;
``file`` keeps a JSONL board for systems without a tracker; ``none`` refuses to
pretend, so a policy that forgot to name a tracker fails loudly instead of
silently never closing anything.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
from typing import Any

STATE_FILE = os.path.join(".orcflow", "tracker.jsonl")
OPEN_STATES = ("OPEN", "IN_PROGRESS", "BLOCKED")


class TrackerError(RuntimeError):
    pass


class Tracker:
    def __init__(self, policy: dict[str, Any], root: str) -> None:
        self.root = root
        self.kind = str(policy.get("tracker", {}).get("kind") or "none")
        self.commands = dict(policy.get("tracker", {}))

    # -- public ---------------------------------------------------------
    def ready(self) -> list[str]:
        if self.kind == "file":
            return [row["id"] for row in self._rows() if row["status"] == "OPEN"]
        if self.kind == "none":
            return []
        text = self._run("ready")
        return [match.group(1) for match in re.finditer(
            r"^(\S+)\s+\[(?:OPEN|IN_PROGRESS|BLOCKED)\]", text, re.MULTILINE)]

    def show(self, bead: str) -> bool:
        if self.kind == "file":
            return any(row["id"] == bead for row in self._rows())
        if self.kind == "none":
            return False
        return self._run_rc("show", bead) == 0

    def status(self, bead: str) -> str:
        if self.kind == "file":
            for row in self._rows():
                if row["id"] == bead:
                    return str(row.get("status") or "")
            return ""
        if self.kind == "none":
            return ""
        text = self._run_rc_text("show", bead)
        for word in ("CLOSED", "BLOCKED", "IN_PROGRESS", "OPEN"):
            if word in text:
                return word
        return ""

    def claim(self, bead: str, agent: str) -> None:
        if self.kind == "file":
            self._set_status(bead, "IN_PROGRESS")
            return
        if self.kind == "none":
            raise TrackerError("tracker kind=none: klaim tidak bisa dilakukan")
        self._run("claim", bead, agent)

    def close(self, bead: str) -> None:
        if self.kind == "file":
            self._set_status(bead, "CLOSED")
            return
        if self.kind == "none":
            raise TrackerError("tracker kind=none: close tidak bisa dilakukan")
        self._run("close", bead)

    def block(self, bead: str, reason: str = "") -> None:
        if self.kind == "file":
            self._set_status(bead, "BLOCKED", reason)
            return
        if self.kind == "none":
            raise TrackerError("tracker kind=none: block tidak bisa dilakukan")
        if self.commands.get("block"):
            self._run("block", bead)

    def export(self) -> int:
        if self.kind == "file":
            rows = self._rows()
            path = os.path.join(self.root, STATE_FILE)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as handle:
                for row in rows:
                    handle.write(json.dumps(row, sort_keys=True) + "\n")
            return len(rows)
        if self.kind == "none" or not self.commands.get("export"):
            return 0
        self._run("export")
        return 0

    # -- internals ------------------------------------------------------
    def _rows(self) -> list[dict[str, Any]]:
        path = os.path.join(self.root, STATE_FILE)
        rows: list[dict[str, Any]] = []
        if not os.path.exists(path):
            return rows
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
        return rows

    def _write_rows(self, rows: list[dict[str, Any]]) -> None:
        path = os.path.join(self.root, STATE_FILE)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, sort_keys=True) + "\n")
        os.replace(tmp, path)

    def _set_status(self, bead: str, status: str, reason: str = "") -> None:
        rows = self._rows()
        found = False
        for row in rows:
            if row["id"] == bead:
                row["status"] = status
                if reason:
                    row["reason"] = reason
                found = True
        if not found:
            rows.append({"id": bead, "status": status, "reason": reason})
        self._write_rows(rows)

    def _run(self, name: str, bead: str = "", agent: str = "") -> str:
        command = str(self.commands.get(name) or "")
        if not command:
            raise TrackerError(f"policy tracker.{name} kosong")
        argv = shlex.split(command.replace("{id}", bead).replace("{agent}", agent))
        proc = subprocess.run(argv, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise TrackerError(f"tracker.{name} exit {proc.returncode}: "
                               f"{proc.stderr.strip()[:200]}")
        return proc.stdout

    def _run_rc_text(self, name: str, bead: str) -> str:
        command = str(self.commands.get(name) or "")
        if not command:
            return ""
        argv = shlex.split(command.replace("{id}", bead))
        proc = subprocess.run(argv, capture_output=True, text=True, check=False)
        return proc.stdout if proc.returncode == 0 else ""

    def _run_rc(self, name: str, bead: str) -> int:
        command = str(self.commands.get(name) or "")
        if not command:
            return 1
        argv = shlex.split(command.replace("{id}", bead))
        return subprocess.run(argv, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, check=False).returncode


def available(policy: dict[str, Any]) -> bool:
    return str(policy.get("tracker", {}).get("kind") or "none") != "none"
