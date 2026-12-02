"""Mailbox commands: report/ask, inbox, read, ack, status, and Orc discovery."""

from __future__ import annotations

import os
import shutil
import sys
from typing import Any

from . import state
from .errors import BridgeError, USAGE


def whoami(client: Any, from_override: str = "") -> str:
    """Sender identity. ``--from`` bypasses validation, never validation of shape."""
    if from_override:
        return from_override
    pane = os.environ.get("HERDR_PANE_ID", "").strip()
    if not pane:
        raise BridgeError(
            "orcmail: identitas diri tidak dapat ditemukan; jalankan di dalam pane "
            "herdr atau pakai --from", USAGE)
    if client.agent_get(pane) is None:
        raise BridgeError(
            f"orcmail: identitas diri '{pane}' gagal divalidasi via herdr agent get; "
            "jalankan di dalam pane herdr atau pakai --from", USAGE)
    return pane


def resolve_orc(client: Any, scope: str = "") -> str:
    """Target of a report: explicit pane, the scope's Orc, 'orc', or the only pi."""
    explicit = os.environ.get("ORC_PANE", "").strip()
    if explicit and client.agent_get(explicit) is not None:
        return explicit
    if scope:
        scoped = f"orc-{scope}"
        if client.agent_get(scoped) is not None:
            return scoped
    named = client.agent_get("orc")
    if named is not None and str(named.get("agent") or "") == "pi":
        return "orc"
    panes = client.pane_list()
    candidates = [str(p.get("pane_id")) for p in panes
                  if str(p.get("agent") or "") == "pi"]
    if not candidates:
        raise BridgeError(
            "orcmail: tidak ada agen 'pi' yang ditemukan di herdr pane list", USAGE)
    if len(candidates) > 1:
        detail = "\n".join(
            f"  {p.get('pane_id')} name={p.get('name') or '-'} cwd={p.get('cwd') or '-'}"
            for p in panes if str(p.get("agent") or "") == "pi")
        raise BridgeError(
            f"orcmail: ambigu — {len(candidates)} pane pi ditemukan:\n{detail}\n"
            "set ORC_PANE=<pane id> atau pakai --scope untuk memilih", USAGE)
    return candidates[0]


def emit_sink(path: str, root: str = "", scope: str = "") -> None:
    """Tell a waiting orchestrator that a message is durably on disk.

    The env var only exists in children of `orcflow run`; a worker in another
    pane has it unset, so the run also leaves `<mailbox>/<scope>.sink` behind and
    this function reads the socket path from there. Best effort on purpose: an
    absent or closed sink must never turn a delivered report into a failed one.
    """
    target = os.environ.get("ORCMAIL_EVENT_SINK", "")
    if not target and root and scope:
        try:
            with open(os.path.join(root, f"{scope}.sink"), encoding="utf-8") as handle:
                target = handle.read().strip()
        except OSError:
            target = ""
    if not target:
        return
    from . import sink as sink_mod
    sink_mod.emit(target, f"MAIL {os.path.abspath(path)}")


def post(client: Any, root: str, kind: str, scope: str, subject: str, body: str,
         from_pane: str = "", no_notify: bool = False, bead: str = "") -> int:
    """Write a report/decision and wake the Orc with one pointer line."""
    if not subject:
        raise BridgeError(f"orcmail {kind}: subjek wajib diisi", USAGE)
    sender = from_pane or whoami(client)
    info = client.agent_get(sender) or {}
    from_name = str(info.get("name") or info.get("label") or "-")
    extra = {"from_agent": from_name}
    if bead:
        extra["bead"] = bead
    path = state.write_message(root, "inbox", scope, sender, from_name,
                               subject, body, extra=extra)
    emit_sink(path, root, scope)
    if no_notify:
        print(path)
        return 0
    try:
        target = resolve_orc(client, scope)
    except BridgeError as exc:
        print(f"orcmail {kind}: pesan ditulis ke {path} tetapi gagal menemukan Orc "
              f"untuk notifikasi", file=sys.stderr)
        raise exc
    line = f"MAIL {path} :: {kind} :: {subject} :: from {sender}"
    try:
        client.agent_prompt(target, line)
    except BridgeError as exc:
        print(f"orcmail {kind}: notifikasi gagal terkirim ke '{target}': {exc}",
              file=sys.stderr)
        raise BridgeError(str(exc), 1) from exc
    print(path)
    return 0


def inbox(root: str, scope: str) -> int:
    files = state.collect(state.kind_dirs(root, "inbox", scope), "*.md")
    if not files:
        print("(inbox kosong)")
        return 0
    header = "%-32s %-20s %-10s %-10s %-30s %s"
    print(header % ("ID", "TS", "PANE", "KIND", "SUBJECT", "PATH"))
    print(header % ("--", "--", "----", "----", "-------", "----"))
    for path in files:
        fields = state.front_matter(path)
        ident = os.path.basename(path)[:-3]
        print(header % (
            ident,
            fields.get("ts") or "-",
            fields.get("from_pane") or fields.get("pane") or "-",
            fields.get("kind") or "-",
            fields.get("subject") or "-",
            os.path.realpath(path),
        ))
    return 0


def _all_mail_dirs(root: str, scope: str) -> list[str]:
    dirs: list[str] = []
    for kind in ("inbox", "outbox", "archive"):
        for directory in state.kind_dirs(root, kind, scope):
            if directory not in dirs:
                dirs.append(directory)
    return dirs


def read(root: str, scope: str, target: str) -> int:
    if not target:
        raise BridgeError("orcmail read: id atau path wajib diisi", USAGE)
    if os.path.isfile(target):
        print(open(target, encoding="utf-8", errors="replace").read(), end="")
        return 0
    dirs = _all_mail_dirs(root, scope)
    for directory in dirs:
        for candidate in (os.path.join(directory, target),
                          os.path.join(directory, target + ".md")):
            if os.path.isfile(candidate):
                print(open(candidate, encoding="utf-8", errors="replace").read(), end="")
                return 0
    matches = [os.path.join(d, n) for d in dirs if os.path.isdir(d)
               for n in sorted(os.listdir(d))
               if target in n and os.path.isfile(os.path.join(d, n))]
    if len(matches) == 1:
        print(open(matches[0], encoding="utf-8", errors="replace").read(), end="")
        return 0
    raise BridgeError(f"orcmail read: pesan '{target}' tidak ditemukan", USAGE)


def ack(root: str, scope: str, target: str) -> int:
    if not target:
        raise BridgeError("orcmail ack: id atau path wajib diisi", USAGE)
    found = target if os.path.isfile(target) else ""
    if not found:
        dirs = state.kind_dirs(root, "inbox", scope)
        for directory in dirs:
            for candidate in (os.path.join(directory, target),
                              os.path.join(directory, target + ".md")):
                if os.path.isfile(candidate):
                    found = candidate
                    break
            if found:
                break
        if not found:
            matches = [os.path.join(d, n) for d in dirs if os.path.isdir(d)
                       for n in sorted(os.listdir(d))
                       if target in n and os.path.isfile(os.path.join(d, n))]
            if len(matches) == 1:
                found = matches[0]
    if not found:
        raise BridgeError(f"orcmail ack: pesan '{target}' tidak ditemukan di inbox", USAGE)
    archive = state.kind_dir(root, "archive", scope)
    os.makedirs(archive, exist_ok=True)
    destination = os.path.join(archive, os.path.basename(found))
    shutil.move(found, destination)
    print(f"Acknowledged and archived: {os.path.basename(found)}")
    return 0


def status(client: Any, root: str, scope: str) -> int:
    try:
        panes = client.pane_list()
    except BridgeError:
        panes = []
    if panes:
        print("Active Herdr Panes:")
        header = "%-10s %-12s %-10s %-12s %-12s %s"
        print(header % ("PANE_ID", "LABEL", "NAME", "AGENT", "STATUS", "CWD"))
        print(header % ("-------", "-----", "----", "-----", "------", "---"))
        for pane in panes:
            print(header % (
                pane.get("pane_id") or "-",
                pane.get("label") or "-",
                pane.get("name") or "-",
                pane.get("agent") or "-",
                pane.get("agent_status") or "-",
                pane.get("cwd") or "-",
            ))
    print("")
    print("Mailbox Summary:")
    print(f"  Inbox (un-acked) : {len(state.collect(state.kind_dirs(root, 'inbox', scope), '*.md'))} message(s)")
    print(f"  Archive (acked)  : {len(state.collect(state.kind_dirs(root, 'archive', scope), '*.md'))} message(s)")
    print(f"  Outbox           : {len(state.collect(state.kind_dirs(root, 'outbox', scope), '*.md'))} message(s)")
    print(f"  Board (active)   : {len(state.collect(state.board_dirs(root, 'active', scope), '*.json'))} order(s)")
    return 0
