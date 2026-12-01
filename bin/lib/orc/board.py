"""Order board and availability view.

Two boards, two questions: ``board`` answers "who is working on what", ``idle``
answers "who is free right now". Both read pane status from the structured API,
never from screen text.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any

from . import state, target
from .errors import BridgeError, PENDING, USAGE

VALID_KEY = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:-")


def _valid_key(key: str) -> bool:
    return bool(key) and set(key) <= VALID_KEY


def find_active(root: str, scope: str, *keys: str) -> str | None:
    """Look a board row up by any of the given keys (agent name, pane id)."""
    for key in keys:
        if not key:
            continue
        for directory in state.board_dirs(root, "active", scope):
            path = os.path.join(directory, f"{key}.json")
            if os.path.isfile(path):
                return path
    return None


def _read(path: str) -> dict[str, Any]:
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {}


def board_set(root: str, scope: str, key: str, text: str, force: bool = False,
              client: Any | None = None) -> int:
    if not key:
        raise BridgeError("orcmail board set: pane/nama agen wajib diisi", USAGE)
    pane_id = ""
    canonical = key
    if client is not None:
        try:
            pane_id, canonical = target.resolve(client, key)
        except BridgeError:
            canonical = key
    if not _valid_key(canonical):
        raise BridgeError(f"orcmail board set: pane '{key}' tidak valid", USAGE)
    key = canonical
    if not text:
        raise BridgeError('orcmail board set: teks order wajib diisi (--text "...")', USAGE)
    existing = find_active(root, scope, key)
    if existing:
        if not force:
            raise BridgeError(
                f"orcmail board set: pane '{key}' sudah memiliki order aktif; gunakan "
                "--force untuk menimpa", USAGE)
        archive = state.board_dir(root, "archive", scope)
        os.makedirs(archive, exist_ok=True)
        stamp, _ = state.now_stamps()
        try:
            os.replace(existing, os.path.join(archive, f"{stamp}-{key}-superseded.json"))
        except OSError:
            pass
    active = state.board_dir(root, "active", scope)
    os.makedirs(active, exist_ok=True)
    now = time.time()
    payload = {
        "pane": key,
        "pane_id": pane_id or key,
        "order": text,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
        "created_ts": int(now),
    }
    with open(os.path.join(active, f"{key}.json"), "w", encoding="utf-8") as handle:
        json.dump(payload, handle)
    print(f"[BOARD] Order aktif dicatat untuk pane '{key}': {text}")
    return 0


def _pane_status(client: Any | None) -> dict[str, str]:
    mapping: dict[str, str] = {}
    if client is None:
        return mapping
    try:
        panes = client.pane_statuses()
    except BridgeError:
        return mapping
    for pane in panes:
        mapping[str(pane.get("pane_id"))] = str(pane.get("agent_status") or "")
    return mapping


def board_ls(root: str, scope: str, client: Any | None = None) -> int:
    import sys

    files = state.collect(state.board_dirs(root, "active", scope), "*.json")
    if not files:
        print("(papan order kosong)")
        return 0
    statuses: dict[str, str] = {}
    reachable = True
    if client is not None:
        try:
            _require_herdr(client, "orcmail board ls")
        except BridgeError:
            reachable = False
    if reachable and client is not None:
        statuses = _pane_status(client)
    else:
        print("orcmail board ls: daemon herdr tidak dapat dijangkau; kolom STATUS "
              "ditampilkan sebagai '-'", file=sys.stderr)
    rows = []
    for path in files:
        data = _read(path)
        key = str(data.get("pane") or os.path.basename(path)[:-5])
        pane_id = str(data.get("pane_id") or key)
        created = float(data.get("created_ts") or 0) or time.time()
        rows.append((created, key, state.relative_age(created),
                     statuses.get(pane_id) or statuses.get(key) or "-",
                     str(data.get("order") or "")))
    header = "%-12s %-8s %-12s %s"
    print(header % ("PANE", "AGE", "STATUS", "ORDER"))
    print(header % ("----", "---", "------", "-----"))
    for _, key, age, status, text in sorted(rows):
        print(header % (key, age, status, text))
    return 0


def board_done(root: str, scope: str, key: str, client: Any | None = None) -> int:
    if not key:
        raise BridgeError(f"orcmail board done: target pane tidak valid atau tidak diisi: '{key}'",
                          USAGE)
    active = find_active(root, scope, key,
                         target.canonical_name(client, key) if client else "")
    if active:
        key = os.path.basename(active)[:-5]
    if active is None and not _valid_key(key):
        raise BridgeError(f"orcmail board done: target pane tidak valid atau tidak diisi: '{key}'",
                          USAGE)
    if not active:
        raise BridgeError(f"orcmail board done: pane '{key}' tidak memiliki order aktif", PENDING)
    data = _read(active)
    now = time.time()
    data["closed_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))
    data["closed_ts"] = int(now)
    archive = state.board_dir(root, "archive", scope)
    os.makedirs(archive, exist_ok=True)
    stamp, _ = state.now_stamps()
    with open(os.path.join(archive, f"{stamp}-{key}.json"), "w", encoding="utf-8") as handle:
        json.dump(data, handle)
    os.remove(active)
    print(f"[BOARD] Order untuk pane '{key}' telah ditutup dan diarsipkan.")
    return 0


def latest_report(root: str, scope: str, key: str) -> str:
    slug = key.replace(":", "-")
    names: list[str] = []
    for kind in ("inbox", "archive"):
        for directory in state.kind_dirs(root, kind, scope):
            if not os.path.isdir(directory):
                continue
            names += [os.path.join(directory, n) for n in os.listdir(directory)
                      if slug in n and n.endswith(".md")]
    if not names:
        return "(belum ada laporan)"
    name = max(names, key=os.path.getmtime)
    return os.path.basename(name)


def board_show(root: str, scope: str, key: str, client: Any | None = None) -> int:
    if not key:
        raise BridgeError(f"orcmail board show: target pane tidak valid atau tidak diisi: '{key}'",
                          USAGE)
    active = find_active(root, scope, key,
                         target.canonical_name(client, key) if client else "")
    if active:
        key = os.path.basename(active)[:-5]
    if active is None and not _valid_key(key):
        raise BridgeError(f"orcmail board show: target pane tidak valid atau tidak diisi: '{key}'",
                          USAGE)
    if not active:
        raise BridgeError(f"orcmail board show: pane '{key}' tidak memiliki order aktif", PENDING)
    data = _read(active)
    created = float(data.get("created_ts") or time.time())
    print(f"Pane       : {data.get('pane') or key}")
    print(f"Order      : {data.get('order') or '-'}")
    print(f"Dibuat     : {data.get('created_at') or '-'} ({state.relative_age(created)})")
    print(f"Laporan    : {latest_report(root, scope, key)}")
    return 0


def _require_herdr(client: Any, prefix: str) -> None:
    """Mirror the bash precondition: fixture override, usable binary, live socket."""
    if client._override("HERDR_STATUS_CMD"):
        return
    if not client._available():
        raise BridgeError(
            f"{prefix}: biner herdr tidak ditemukan atau tidak executable di "
            f"'{client.binary or ''}'", USAGE)
    if not os.path.exists(client.socket_path):
        raise BridgeError(
            f"{prefix}: socket herdr tidak aktif di '{client.socket_path}'", USAGE)


def idle(client: Any, root: str, scope: str) -> int:
    _require_herdr(client, "orcmail idle")
    try:
        panes = client.pane_statuses()
    except BridgeError as exc:
        raise BridgeError(
            f"orcmail idle: {exc}", USAGE) from exc
    if not panes:
        print("(tidak ada pane)")
        return 0
    priority = {"idle": 1, "working": 2, "blocked": 3}
    rows = []
    for pane in panes:
        key = str(pane.get("pane_id") or "")
        status = str(pane.get("agent_status") or "")
        agent_name = str(pane.get("name") or "")
        order_path = find_active(root, scope, agent_name, key)
        text = str(_read(order_path).get("order") or "") if order_path else ""
        rows.append((priority.get(status.lower(), 4), key, str(pane.get("agent") or ""),
                     status, text))
    header = "%-12s %-10s %-12s %s"
    print(header % ("PANE", "AGENT", "STATUS", "ORDER"))
    print(header % ("----", "-----", "------", "-----"))
    for _, key, agent, status, text in sorted(rows, key=lambda row: (row[0], row[1])):
        print(header % (key, agent, status, text))
    return 0
