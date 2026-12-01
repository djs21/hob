"""Order delivery and permission dialogs.

The delivery protocol is unchanged from the bash implementation: refuse a busy
target instead of piling prompts on it, then prove the prompt was accepted by
observing the pane leave its settled state. A failure is reported as a failure
(exit 4), never swallowed.
"""

from __future__ import annotations

import os
import time
from typing import Any, Callable

from . import state, target as target_mod
from .errors import BridgeError, PENDING, USAGE, UNVERIFIED

ORDER_PROMPT = "ORDER {path} :: baca dan kerjakan, laporkan lewat orcmail report"


def write_order(root: str, scope: str, target: str, body: str,
                to_agent: str = "") -> str:
    stamp, iso = state.now_stamps()
    directory = state.kind_dir(root, "outbox", scope)
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, f"{stamp}-{target.replace(':', '-')}.md")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("---\n")
        handle.write(f"to: {target}\n")
        if to_agent:
            handle.write(f"to_agent: {to_agent}\n")
        handle.write(f"ts: {iso}\n")
        handle.write("kind: order\n")
        handle.write(f"cwd: {os.getcwd()}\n")
        handle.write("---\n")
        handle.write(body.rstrip("\n") + "\n")
    return os.path.realpath(path)


def deliver(client: Any, target: str, path: str,
            sleep: Callable[[float], None] = time.sleep,
            attempts: int = 5) -> int:
    """Send the pointer and prove it landed; exit codes follow the contract."""
    status = client.agent_status(target)
    if status not in ("idle", "done"):
        print(f"ORDER tertunda: pane '{target}' berstatus '{status}' (bukan idle/done). "
              f"Outbox: {path}")
        return PENDING

    prompt = ORDER_PROMPT.format(path=path)
    try:
        client.agent_prompt(target, prompt)
    except BridgeError:
        pass

    for _ in range(attempts):
        sleep(1)
        if client.agent_status(target) == "working":
            print(f"ORDER terkirim dan diterima: pane '{target}' beralih ke working. "
                  f"Outbox: {path}")
            return 0

    try:
        client.send_esc(target)
    except BridgeError:
        pass
    sleep(1)
    try:
        client.agent_prompt(target, prompt)
    except BridgeError:
        pass
    for _ in range(attempts):
        sleep(1)
        if client.agent_status(target) == "working":
            print(f"ORDER terkirim setelah pemulihan (esc): pane '{target}' beralih "
                  f"ke working. Outbox: {path}")
            return 0

    final = client.agent_status(target)
    raise BridgeError(
        f"ORDER gagal terkirim: pane '{target}' tidak beralih ke working "
        f"(status: '{final}'). Outbox: {path}", UNVERIFIED)


def order(client: Any, root: str, scope: str, target: str, body: str,
          deliver_mode: str = "auto", sleep: Callable[[float], None] = time.sleep) -> int:
    if not target:
        raise BridgeError("orcmail order: target pane wajib diisi", USAGE)
    pane, canonical = target, ""
    if client is not None:
        try:
            pane, canonical = target_mod.resolve(client, target)
        except BridgeError:
            pane, canonical = target, ""
    path = write_order(root, scope, pane, body, to_agent="" if canonical == pane else canonical)
    if deliver_mode == "never":
        print(path)
        return 0
    return deliver(client, pane, path, sleep=sleep)


def deal(client: Any, target: str, choice: str,
         sleep: Callable[[float], None] = time.sleep, attempts: int = 5) -> int:
    if not target or not choice:
        raise BridgeError("orcmail deal: target pane dan pilihan (1..4) wajib diisi", USAGE)
    if choice not in ("1", "2", "3", "4"):
        raise BridgeError(f"orcmail deal: pilihan tidak sah: '{choice}' (harus 1, 2, 3, atau 4)",
                          USAGE)
    status = client.agent_status(target)
    if status != "blocked":
        raise BridgeError(
            f"orcmail deal: ditolak: pane '{target}' tidak sedang berstatus blocked "
            f"(status saat ini: '{status or 'unknown'}')", USAGE)
    try:
        client.send_keys(target, choice, "enter")
    except BridgeError:
        pass
    new_status = status
    for _ in range(attempts):
        sleep(1)
        new_status = client.agent_status(target)
        if new_status != "blocked":
            print(f"DEAL berhasil: pane '{target}' menerima pilihan '{choice}' dan keluar "
                  f"dari status blocked (status baru: '{new_status}').")
            return 0
    raise BridgeError(
        f"DEAL gagal: pane '{target}' masih berstatus blocked setelah {attempts} detik "
        f"(status: '{new_status}').", UNVERIFIED)
