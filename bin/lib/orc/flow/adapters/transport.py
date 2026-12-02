"""Transport adapter: how an order reaches a role, and how the Orc is asked.

``orcmail`` is the default. ``file`` writes the same message into the scope's
inbox for systems without the bridge. ``none`` refuses, so a run cannot pretend
it dispatched anything.
"""

from __future__ import annotations

import os
import subprocess
from typing import Any


class TransportError(RuntimeError):
    pass


class Transport:
    def __init__(self, policy: dict[str, Any], root: str, scope: str) -> None:
        self.root = root
        self.scope = scope
        self.kind = str(policy.get("wait", {}).get("kind") or "orcmail")
        kind = os.environ.get("ORCFLOW_TRANSPORT", "")
        if kind:
            self.kind = kind
        self.commands = dict(policy.get("transport", {}))

    def order(self, role: str, path: str, bead: str = "") -> str:
        if self.kind == "file":
            return self._write("order", bead, f"to: {role}\npath: {path}\n")
        if self.kind == "none":
            raise TransportError("transport kind=none: order tidak bisa dikirim")
        argv = [os.environ.get("ORCMAIL_BIN", "orcmail"), "order", role,
                "--file", path]
        proc = subprocess.run(argv, capture_output=True, text=True, check=False)
        if proc.returncode not in (0, 3):
            raise TransportError(f"orcmail order exit {proc.returncode}: "
                                 f"{proc.stderr.strip()[:200]}")
        return role

    def ask(self, text: str, bead: str = "") -> str:
        if self.kind == "file":
            return self._write("ask", bead, text + "\n")
        if self.kind == "none":
            raise TransportError("transport kind=none: ask tidak bisa dikirim")
        argv = [os.environ.get("ORCMAIL_BIN", "orcmail"), "ask", text[:60],
                "--text", text]
        subprocess.run(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       check=False)
        return "orc"

    def _write(self, kind: str, bead: str, body: str) -> str:
        name = f"{kind}-{bead or 'run'}-{os.getpid()}.md"
        path = os.path.join(self.root, "state", "inbox", self.scope, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            if bead:
                handle.write(f"BEAD: {bead}\n")
            handle.write(body)
        return path
