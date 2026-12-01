"""Readiness verdict and the one-time mailbox migration."""

from __future__ import annotations

import os
from typing import Any

from . import mail, state, target as target_mod
from .errors import BridgeError, USAGE


def _scope_of_pane(client: Any, pane: str) -> str:
    for entry in client.pane_list():
        if entry.get("pane_id") == pane:
            workspace_id = str(entry.get("workspace_id") or "")
            if not workspace_id:
                return ""
            workspace = client.workspace_get(workspace_id) or {}
            return state.slugify(str(workspace.get("label") or ""))
    return ""


def doctor(client: Any, root: str, scope: str) -> int:
    ready = True
    reason = ""
    print("=== orcmail doctor inspection ===")
    print(f"Scope aktif         : {scope or '(global/legacy)'}")

    try:
        me = mail.whoami(client)
        print(f"Identitas diri      : {me} (OK)")
    except BridgeError:
        me = ""
        print("Identitas diri      : TIDAK DITEMUKAN (HERDR_PANE_ID tidak valid/kosong)")
        ready = False
        reason = "identitas diri tidak ditemukan"

    try:
        target = mail.resolve_orc(client, scope)
        print(f"Orc target          : {target}")
    except BridgeError as exc:
        print("Orc target          : GAGAL RESOLVE")
        ready = False
        reason = reason or str(exc).replace("orcmail: ", "")

    print(f"Herdr binary        : {client.binary or '(tidak ditemukan)'} "
          f"({'tersedia' if client._available() else 'tidak tersedia'})")  # noqa: SLF001
    if not client._available():  # noqa: SLF001
        ready = False
        reason = reason or "biner herdr tidak tersedia"

    socket_exists = os.path.exists(client.socket_path)
    print(f"Herdr socket        : {client.socket_path} "
          f"({'aktif' if socket_exists else 'tidak aktif'})")
    if not socket_exists:
        ready = False
        reason = reason or "socket herdr tidak aktif"

    unread = state.collect(state.kind_dirs(root, "inbox", scope), "*.md")
    print(f"Inbox un-acked      : {len(unread)} message(s)")

    legacy = state.collect([os.path.join(root, "inbox")], "*.md")
    if scope and legacy:
        print(f"Peringatan migrasi  : {len(legacy)} berkas datar; "
              "jalankan 'orcmail migrate-state --apply'")

    if ready:
        print(f"Dry-run notifikasi  : MAIL <path> :: report :: <subjek> :: from {me} "
              f"-> target '{target}' (SIAP)")
    else:
        print("Dry-run notifikasi  : GAGAL (prasyarat belum terpenuhi)")

    print("=================================")
    if ready:
        print("ORCMAIL SIAP")
        return 0
    print(f"ORCMAIL TIDAK SIAP: {reason}")
    return USAGE


def _scope_for_message(client: Any, path: str, kind: str) -> str:
    fields = state.front_matter(path)
    key = fields.get("to") if kind == "outbox" else fields.get("from_pane")
    if not key:
        return "legacy"
    return _scope_of_pane(client, key) or "legacy"


def migrate(root: str, client: Any, apply: bool = False) -> int:
    moved = 0
    for kind in ("inbox", "outbox", "archive"):
        flat = os.path.join(root, kind)
        if not os.path.isdir(flat):
            continue
        for name in sorted(os.listdir(flat)):
            if not name.endswith(".md"):
                continue
            source = os.path.join(flat, name)
            if not os.path.isfile(source):
                continue
            scope = _scope_for_message(client, source, kind)
            destination = os.path.join(flat, scope, name)
            print(f"MOVE {source} -> {destination}")
            if apply:
                os.makedirs(os.path.dirname(destination), exist_ok=True)
                if not os.path.exists(destination):
                    os.replace(source, destination)
            moved += 1

    for kind in ("active", "archive"):
        flat = os.path.join(root, "board", kind)
        if not os.path.isdir(flat):
            continue
        for name in sorted(os.listdir(flat)):
            if not name.endswith(".json"):
                continue
            source = os.path.join(flat, name)
            if not os.path.isfile(source):
                continue
            stem = name[:-5]
            pane = ""
            for token in reversed(stem.split("-")):
                if ":" in token:
                    pane = token
                    break
            scope = _scope_of_pane(client, pane) if pane else "legacy"
            scope = scope or "legacy"
            canonical = target_mod.canonical_name(client, pane) if pane else stem
            if canonical and canonical != stem:
                name = f"{canonical}.json" if kind == "active" else f"{stem.split('-', 1)[0]}-{canonical}.json"
            destination = os.path.join(flat, scope, name)
            print(f"MOVE {source} -> {destination}")
            if apply:
                os.makedirs(os.path.dirname(destination), exist_ok=True)
                if not os.path.exists(destination):
                    os.replace(source, destination)
            moved += 1

    if moved == 0:
        print("migrate-state: tidak ada berkas datar untuk dipindahkan")
    elif apply:
        print(f"migrate-state: {moved} berkas dipindahkan")
    else:
        print(f"migrate-state: {moved} berkas akan dipindahkan (dry-run; pakai --apply)")
    return 0
