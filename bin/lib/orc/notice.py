"""One-line wake-up notices to the Orc.

A notice is one line with a stable prefix and a timestamp. The timestamp is not
decoration: notices are injected as keystrokes and queue behind whatever the Orc
is doing, so without a clock the Orc cannot tell a stale notice from a fresh one.

Delivery is verified. Submitting a prompt only proves it was accepted; the Orc
pane must leave its settled state within the timeout, otherwise the caller gets
exit 4 instead of a silent swallow.
"""

from __future__ import annotations

import os
import sys
import time

from . import scope as scope_mod
from .errors import BridgeError, UNVERIFIED, USAGE

PREFIXES = ("done", "blocked", "ask", "report", "idle")

HELP = """orc-notice — bangunkan Orc dengan satu baris (dari pane mana pun).

Pemakaian:
  orc-notice <done|blocked|ask|report|idle> "<satu baris>" [opsi]

Opsi:
  --scope <slug>     pilih Orc scope itu (orc-<slug>); default dari workspace pane
  --print, -n        cetak target + pesan, jangan kirim
  -h, --help         tampilkan bantuan ini

Contoh:
  orc-notice done    "ORDER 1 selesai: 3 file, tes hijau"
  orc-notice blocked "butuh token gateway untuk webhook"
  orc-notice --print done "uji resolusi target"

Resolusi Orc: ORC_PANE (divalidasi) -> orc-<scope> -> agen bernama 'orc' -> satu-satunya pane pi.
Ambiguitas tidak pernah ditebak: perintah berhenti dan mencetak kandidat.

Exit code:
  0 terkirim + terverifikasi    2 Orc tidak dapat di-resolve / argumen salah
  4 terkirim tapi pane Orc tidak berubah status dalam batas waktu

Dokumentasi: README.md. Skrip saudara: bin/orcmail, bin/orcinit.
"""


def build_message(prefix: str, pane: str, body: str, now: str | None = None) -> str:
    stamp = now or time.strftime("%H:%M:%S")
    return f"{prefix} from {pane or 'unknown-pane'} @ {stamp} :: {body}"


def resolve_orc(client, scope: str) -> str:
    explicit = os.environ.get("ORC_PANE", "").strip()
    if explicit and client.agent_get(explicit) is not None:
        return explicit
    if scope:
        name = f"orc-{scope}"
        if client.agent_get(name) is not None:
            return name
    named = client.agent_get("orc")
    if named is not None and str(named.get("agent") or "") == "pi":
        return "orc"
    panes = client.pane_list()
    # A pane whose agent name starts with "orc-" IS an Orc by definition; when
    # there is exactly one, two idle pi panes must not make resolution ambiguous.
    orcs: list[tuple[str, str]] = []
    for pane in panes:
        if str(pane.get("agent") or "") != "pi":
            continue
        pane_id = str(pane.get("pane_id") or "")
        info = client.agent_get(pane_id) or {}
        name = str(info.get("name") or "")
        if name.startswith("orc-"):
            orcs.append((pane_id, name))
    if len(orcs) == 1:
        return orcs[0][0]
    candidates = [str(p.get("pane_id")) for p in panes
                  if str(p.get("agent") or "") == "pi"]
    if not candidates:
        raise BridgeError(
            "orc-notice: no pi agent pane found; set ORC_PANE=<pane id> to name the "
            "Orc explicitly", USAGE)
    if len(candidates) > 1:
        detail = "\n".join(
            f"  {p.get('pane_id')} name={p.get('name') or '-'} cwd={p.get('cwd') or '-'}"
            for p in panes if str(p.get("agent") or "") == "pi")
        raise BridgeError(
            f"orc-notice: ambiguous — {len(candidates)} pi panes found:\n{detail}\n"
            "set ORC_PANE=<pane id> or stop the extra Orc; refusing to guess", USAGE)
    return candidates[0]


def send(client, prefix: str, body: str, scope: str = "", pane: str = "",
         print_only: bool = False, settle_timeout: float | None = None) -> int:
    if prefix not in PREFIXES:
        raise BridgeError('usage: orc-notice done|blocked|ask|report|idle "one line"', USAGE)
    if not body.strip():
        raise BridgeError("empty notice body; say what happened in one line", USAGE)

    message = build_message(prefix.upper(), pane or os.environ.get("HERDR_PANE_ID", ""), body)
    target = resolve_orc(client, scope)
    if print_only:
        print(f"orc={target}")
        print(f"self={pane or os.environ.get('HERDR_PANE_ID', '')}")
        print(f"msg={message}")
        return 0

    try:
        client.agent_prompt(target, message)
    except BridgeError as exc:
        raise BridgeError(f"orc-notice: failed to submit notice to {target}: {exc}",
                          UNVERIFIED) from exc

    timeout = float(os.environ.get("ORC_NOTICE_SETTLE_TIMEOUT", "5")) \
        if settle_timeout is None else settle_timeout
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if client.agent_status(target) in ("working", "blocked"):
            return 0
        time.sleep(1)
    raise BridgeError(
        f"orc-notice: notice written to {target} but no activity observed in "
        f"{int(timeout)}s (pane may be stuck on a queued prompt; send esc and retry)",
        UNVERIFIED)


def main(argv: list[str]) -> int:
    from . import herdr as herdr_mod

    if not argv or argv[0] in ("-h", "--help", "help"):
        print(HELP, end="")
        return 0 if argv else USAGE

    args = list(argv)
    print_only = False
    override = ""
    rest: list[str] = []
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in ("-n", "--print"):
            print_only = True
            index += 1
            continue
        if arg == "--scope" and index + 1 < len(args):
            override = args[index + 1]
            index += 2
            continue
        if arg.startswith("--scope="):
            override = arg.split("=", 1)[1]
            index += 1
            continue
        rest.append(arg)
        index += 1

    if not rest or rest[0].lower() not in PREFIXES:
        print('usage: orc-notice done|blocked|ask|report|idle "one line"', file=sys.stderr)
        return USAGE
    prefix = rest[0].lower()
    body = " ".join(rest[1:]).strip()
    if not body:
        print("empty notice body; say what happened in one line", file=sys.stderr)
        return USAGE

    client = herdr_mod.Herdr()
    scope = scope_mod.resolve_scope(client, override=override)
    try:
        return send(client, prefix, body, scope=scope, print_only=print_only)
    except BridgeError as exc:
        print(str(exc), file=sys.stderr)
        return exc.code


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main(sys.argv[1:]))
