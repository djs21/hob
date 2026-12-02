"""VCS adapter: is the worker moving, and where does it work.

The fingerprint is the cheap, mechanical answer to "stall or slow?" — git status
plus the diffstat plus the mtimes of changed files. It needs no cooperation from
the agent, which is the point: a worker cannot forget to send a heartbeat.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
from typing import Any


class Vcs:
    def __init__(self, policy: dict[str, Any], root: str) -> None:
        self.root = root
        self.kind = str(policy.get("vcs", {}).get("kind") or "none")
        self.worktree_per_bead = bool(policy.get("vcs", {}).get("worktree_per_bead"))

    def fingerprint(self) -> str:
        if self.kind != "git":
            return ""
        status = self._git("status", "--porcelain")
        diffstat = self._git("diff", "--stat", "HEAD")
        changed = []
        for line in status.splitlines():
            name = line[3:].strip()
            if not name:
                continue
            path = os.path.join(self.root, name.split(" -> ")[-1])
            try:
                changed.append(f"{name}:{os.path.getmtime(path):.3f}")
            except OSError:
                changed.append(name)
        payload = "\n".join([status, diffstat, "|".join(changed)])
        return hashlib.sha256(payload.encode()).hexdigest()[:16]

    def worktree_ensure(self, branch: str, path: str) -> str:
        if self.kind != "git":
            return ""
        if os.path.isdir(path):
            return path
        self._git_run(["worktree", "add", path, branch])
        return path

    def _git(self, *args: str) -> str:
        try:
            proc = subprocess.run(["git", "-C", self.root, *args],
                                  capture_output=True, text=True, check=False,
                                  timeout=30)
        except (OSError, subprocess.SubprocessError):
            return ""
        return proc.stdout if proc.returncode == 0 else ""

    def _git_run(self, args: list[str]) -> None:
        subprocess.run(["git", "-C", self.root, *args], check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
