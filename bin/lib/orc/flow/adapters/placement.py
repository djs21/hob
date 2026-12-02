"""Placement: which living role should receive a bead.

`pick()` maps a capability (from the workflow step) to a role name from the
policy, then checks that the role is actually alive through Herdr. A role that
is not running is not a placement, it is a promise.
"""

from __future__ import annotations

import os
from typing import Any


class Placement:
    def __init__(self, policy: dict[str, Any], client: Any = None) -> None:
        self.roles = dict(policy.get("placement") or {})
        self.kind = os.environ.get("ORCFLOW_PLACEMENT", "herdr")
        self.client = client

    def _agent(self, role: str) -> dict[str, Any] | None:
        if self.kind == "none" or self.client is None:
            return {"name": role}
        return self.client.agent_get(role)

    def pick(self, capability: str) -> str:
        role = str(self.roles.get(capability) or "")
        if not role:
            return ""
        return role if self._agent(role) is not None else ""

    def alive(self, role: str) -> bool:
        return bool(role) and self._agent(role) is not None
