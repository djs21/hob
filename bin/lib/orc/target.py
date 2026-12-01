"""Resolve a board/order target that may be a pane id or an agent name.

Agent names are the stable address: a worker that restarts lands in a new pane
but keeps its name, so the board must not lose its row when the pane id changes.
Pane ids stay valid as aliases.
"""

from __future__ import annotations

import sys
from typing import Any

from .errors import BridgeError, USAGE


def resolve(client: Any, key: str) -> tuple[str, str]:
    """(pane_id, canonical name) for a pane id or agent name."""
    if not key:
        raise BridgeError("orcmail: target pane/nama agen wajib diisi", USAGE)
    info = client.agent_get(key)
    if info is not None:
        pane = str(info.get("pane_id") or key)
        name = str(info.get("name") or "")
        # A pane id stays the canonical key unless the pane really has a name;
        # otherwise a stale fixture could rename a board row behind our back.
        return pane, (name or key)
    for pane in client.pane_list():
        if str(pane.get("pane_id")) == key:
            name = str(pane.get("name") or "")
            return key, (name or key)
    candidates = []
    for pane in client.pane_list():
        name = pane.get("name")
        if name:
            candidates.append(f"{name} ({pane.get('pane_id')})")
    hint = ", ".join(candidates) if candidates else "(tidak ada agen bernama)"
    raise BridgeError(
        f"orcmail: target '{key}' tidak ditemukan sebagai pane id maupun nama agen; "
        f"kandidat: {hint}", USAGE)


def canonical_name(client: Any, key: str) -> str:
    """Board key for a target: the agent name when known, else the raw key."""
    try:
        info = client.agent_get(key)
    except Exception:  # noqa: BLE001 - addressing must not break on a dead socket
        return key
    if info is not None:
        name = str(info.get("name") or "")
        if name:
            return name
        return key
    return key
