"""Project scopes.

A scope is the slug of a project directory, not a Herdr id: ids change between
sessions, a directory name does not. Nothing here is cached; every call
re-resolves through the client it is given, which keeps the "no pane-id cache"
rule from the README true in code.

Precedence for the active scope (same as the bash implementation):

    --scope / ORCMAIL_SCOPE
      -> the calling pane's workspace label
      -> empty string, meaning the legacy flat mailbox layout

An explicit state directory (``ORCMAIL_STATE_DIR``) marks an isolated run --
tests and demos -- so auto-detection is disabled there and the suite never
reaches for a live session.
"""

from __future__ import annotations

import os
import re
from typing import Any

SLUG_LIMIT = 40


def slugify(text: str | None, limit: int = SLUG_LIMIT) -> str:
    """Lowercase, collapse non-alphanumerics to '-', trim, cut to ``limit``."""
    slug = re.sub(r"[^a-z0-9]+", "-", (text or "").strip().lower()).strip("-")
    return slug[:limit]


def _panes(client: Any) -> list[dict[str, Any]]:
    try:
        return list(client.pane_list())
    except Exception:  # noqa: BLE001 - scope resolution degrades, commands decide
        return []


def pane_workspace(client: Any, pane_id: str) -> str:
    for pane in _panes(client):
        if pane.get("pane_id") == pane_id:
            return str(pane.get("workspace_id") or "")
    return ""


def pane_cwd(client: Any, pane_id: str) -> str:
    for pane in _panes(client):
        if pane.get("pane_id") == pane_id:
            return str(pane.get("foreground_cwd") or pane.get("cwd") or "")
    return ""


def pane_agent_status(client: Any, pane_id: str) -> str:
    for pane in _panes(client):
        if pane.get("pane_id") == pane_id:
            return str(pane.get("agent_status") or "")
    return ""


def panes_in_workspace(client: Any, workspace_id: str) -> list[str]:
    return [str(p.get("pane_id")) for p in _panes(client)
            if p.get("workspace_id") == workspace_id]


def workspace_label(client: Any, workspace_id: str) -> str:
    try:
        workspace = client.workspace_get(workspace_id) or {}
    except Exception:  # noqa: BLE001
        return ""
    return str(workspace.get("label") or "")


def workspaces_with_label(client: Any, label: str) -> list[str]:
    try:
        workspaces = client.workspace_list()
    except Exception:  # noqa: BLE001
        return []
    return [str(w.get("workspace_id")) for w in workspaces
            if str(w.get("label") or "") == label]


def workspace_project_dir(client: Any, workspace_id: str) -> str:
    """Checkout path of the workspace's worktree, or '' when it has none.

    A missing worktree list is not an error: the scope still resolves, it just
    cannot prove a basename collision.
    """
    try:
        worktrees = client.worktree_list(workspace_id)
    except Exception:  # noqa: BLE001 - scope resolution must not depend on it
        return ""
    for worktree in worktrees:
        if worktree.get("open_workspace_id") == workspace_id:
            return str(worktree.get("path") or "")
    return ""


def resolve_scope(client: Any, override: str = "", pane: str = "") -> str:
    """Active scope slug, or '' for the legacy flat layout."""
    explicit = (override or os.environ.get("ORCMAIL_SCOPE") or "").strip()
    if explicit:
        return slugify(explicit)
    if os.environ.get("ORCMAIL_STATE_DIR"):
        return ""
    pane = pane or os.environ.get("HERDR_PANE_ID", "")
    if not pane:
        return ""
    workspace_id = pane_workspace(client, pane)
    if not workspace_id:
        return ""
    label = workspace_label(client, workspace_id)
    return slugify(label) if label else ""


def project_dir(client: Any, pane: str = "") -> str:
    """The pane's foreground directory, else the current directory."""
    pane = pane or os.environ.get("HERDR_PANE_ID", "")
    found = pane_cwd(client, pane) if pane else ""
    return found or os.getcwd()


def scope_for_project(client: Any, directory: str, requested: str = "") -> str:
    """Scope for a project directory, disambiguating equal basenames.

    Two checkouts called ``api`` would otherwise share one mailbox; the second
    one becomes ``api-<parent>`` so the state directories never collide.
    """
    directory = os.path.normpath(directory)
    basename = os.path.basename(directory)
    scope = slugify(requested.strip() or basename)
    existing = workspaces_with_label(client, scope)
    if existing:
        other = workspace_project_dir(client, existing[0])
        # Compare full paths, not basenames: /work/a/api and /work/b/api are two
        # projects that must not share one mailbox.
        if other and os.path.normpath(other) != directory:
            parent = os.path.basename(os.path.dirname(directory))
            scope = slugify(f"{basename}-{parent}")
    return scope


def agent_name_for(role: str, scope: str, name: str = "") -> str:
    """Role naming: orc-<scope> for the coordinator, <name>-<scope> otherwise."""
    if role == "orc":
        return f"orc-{scope}"
    if name:
        return f"{slugify(name)}-{scope}"
    return f"agent-{scope}-1"
