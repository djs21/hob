"""Mailbox layout on disk.

Layout with a scope:

    state/<kind>/<scope>/      kind in inbox|outbox|archive|brief
    state/board/<kind>/<scope>/

Without a scope the legacy flat directories are used. When a scope is active the
flat directory is still searched, because mail written before scoping existed
must never disappear from ``inbox``/``read``/``ack``.
"""

from __future__ import annotations

import os
import re
import time
from datetime import datetime, timezone

KINDS = ("inbox", "outbox", "archive", "brief")


def state_root(explicit: str = "") -> str:
    return explicit or os.environ.get("ORCMAIL_STATE_DIR") or ""


def mailbox_root(cwd: str = "") -> str:
    """Mailbox for a call made from ``cwd``.

    Order: an explicit ORCMAIL_STATE_DIR (tests, isolated runs, orcflow child
    processes), then the nearest `.orcflow/policy.yaml` and its paths.mailbox
    (the project being worked on), then `<cwd>/state` when it exists. An empty
    string means "no project mailbox here" and the caller falls back to the
    bridge's own state directory.
    """
    explicit = os.environ.get("ORCMAIL_STATE_DIR", "")
    if explicit:
        return explicit
    here = os.path.abspath(cwd or os.getcwd())
    directory = here
    while True:
        policy = os.path.join(directory, ".orcflow", "policy.yaml")
        if os.path.exists(policy):
            relative = _policy_mailbox(policy)
            return relative if os.path.isabs(relative) else os.path.join(directory, relative)
        parent = os.path.dirname(directory)
        if parent == directory:
            break
        directory = parent
    for candidate in (".agents/mailbox", "state"):
        local = os.path.join(here, candidate)
        if os.path.isdir(local):
            return local
    return ""


def _policy_mailbox(path: str) -> str:
    from .flow import yamlish
    try:
        with open(path, encoding="utf-8") as handle:
            data = yamlish.parse(handle.read())
    except (OSError, ValueError):
        return ".agents/mailbox"
    paths = data.get("paths") if isinstance(data, dict) else None
    value = (paths or {}).get("mailbox") if isinstance(paths, dict) else None
    return str(value or ".agents/mailbox")


def _scoped(base: str, scope: str) -> str:
    return os.path.join(base, scope) if scope else base


def kind_dir(root: str, kind: str, scope: str) -> str:
    """Primary directory for writes."""
    return _scoped(os.path.join(root, kind), scope)


def kind_dirs(root: str, kind: str, scope: str) -> list[str]:
    """Search order: scoped first, then the legacy flat directory."""
    primary = kind_dir(root, kind, scope)
    flat = os.path.join(root, kind)
    return [primary, flat] if scope and primary != flat else [primary]


def board_dir(root: str, kind: str, scope: str) -> str:
    return _scoped(os.path.join(root, "board", kind), scope)


def board_dirs(root: str, kind: str, scope: str) -> list[str]:
    primary = board_dir(root, kind, scope)
    flat = os.path.join(root, "board", kind)
    return [primary, flat] if scope and primary != flat else [primary]


def ensure(root: str, scope: str) -> None:
    """Create every directory a run may write to (runtime, not tracked)."""
    for kind in KINDS:
        os.makedirs(kind_dir(root, kind, scope), exist_ok=True)
    for kind in ("active", "archive"):
        os.makedirs(board_dir(root, kind, scope), exist_ok=True)


def collect(directories: list[str], pattern: str = "*.md") -> list[str]:
    """Files in those directories (flat, non-recursive), oldest first."""
    import fnmatch

    found: list[str] = []
    for directory in directories:
        if not os.path.isdir(directory):
            continue
        for name in sorted(os.listdir(directory)):
            path = os.path.join(directory, name)
            if os.path.isfile(path) and fnmatch.fnmatch(name, pattern):
                found.append(path)
    return found


def slugify(text: str | None) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (text or "").strip().lower()).strip("-")
    return slug[:40]


def now_stamps() -> tuple[str, str]:
    """(file stamp, ISO stamp) in UTC, matching the bash format."""
    now = datetime.now(timezone.utc)
    return now.strftime("%Y%m%d_%H%M%S"), now.strftime("%Y-%m-%dT%H:%M:%SZ")


def front_matter(path: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            lines = handle.read().splitlines()
    except OSError:
        return fields
    if not lines or lines[0].strip() != "---":
        return fields
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()
    return fields


def write_message(root: str, kind: str, scope: str, from_pane: str,
                  from_name: str, subject: str, body: str,
                  extra: dict[str, str] | None = None) -> str:
    """Write one markdown message; returns its absolute path."""
    stamp, iso = now_stamps()
    slug = slugify(subject) or kind
    name = f"{stamp}-{from_pane.replace(':', '-')}-{slug}.md"
    directory = kind_dir(root, kind, scope)
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, name)
    fields = {
        "from_pane": from_pane,
        "from_name": from_name or "-",
        "ts": iso,
        "kind": kind,
        "subject": subject,
        "cwd": os.getcwd(),
    }
    if extra:
        fields.update({k: v for k, v in extra.items() if v is not None})
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("---\n")
        for key, value in fields.items():
            handle.write(f"{key}: {value}\n")
        handle.write("---\n")
        handle.write(body.rstrip("\n") + "\n")
    return os.path.realpath(path)


def age_seconds(created_ts: float) -> float:
    return max(0.0, time.time() - created_ts)


def relative_age(created_ts: float) -> str:
    seconds = int(age_seconds(created_ts))
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    if seconds < 86400:
        return f"{seconds // 3600}h{(seconds % 3600) // 60}m"
    return f"{seconds // 86400}d{(seconds % 86400) // 3600}h"
