"""Command dispatch for the orcmail CLI.

The CLI contract is public: subcommand names, output lines, and exit codes are
asserted by the TAP suites and relied on by agents. Change them only together
with tests and docs.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from . import board, doctor as doctor_mod, herdr, mail, order as order_mod, scope as scope_mod, state, target as target_mod
from .errors import BridgeError, USAGE

REPO_ROOT = Path(__file__).resolve().parents[3]

HELP = """orcmail — kotak surat berbasis berkas antara pane Herdr dan Orc.

Pemakaian:
  orcmail <subperintah> [opsi] [--scope <slug>]

Subperintah:
  whoami                        Cetak identitas pane (HERDR_PANE_ID tervalidasi).
  orc [--explain]               Cetak target Orc yang di-resolve (ORC_PANE -> orc-<scope> -> 'orc' -> pi tunggal).
  report <subjek> [--file F|--text T|stdin] [--no-notify] [--from PANE] [--bead ID]
                                Tulis laporan ke state/inbox/<scope>/ lalu kirim satu baris MAIL ke Orc.
  ask <subjek> [--file F|--text T] [--no-notify] [--from PANE]
                                Sama seperti report, dengan kind "decision".
  order <target> [--file F|--text T|stdin] [--deliver=auto|never]
                                Tulis order ke outbox, tolak target sibuk (exit 3), verifikasi transisi working (exit 4 bila gagal).
  deal <pane> <1|2|3|4>         Jawab dialog izin, hanya bila pane memang blocked.
  board ls|set|done|show ...    Papan order: ls, set <pane> --text "..." [--force], done <pane>, show <pane>.
  inbox                         Daftar pesan yang belum di-ack.
  read <id|path>                Baca pesan dari inbox, outbox, atau archive.
  ack <id|path>                 Pindahkan pesan dari inbox ke archive.
  status                        Ringkasan pane Herdr + statistik kotak surat.
  idle                          Papan ketersediaan: siapa bebas sekarang.
  doctor                        Lima pemeriksaan + vonis ORCMAIL SIAP / TIDAK SIAP.
  migrate-state [--apply]       Pindahkan surat lama ke state/<jenis>/<scope>/ (dry-run default).

Global:
  --scope <slug>                Pilih kotak surat satu project (atau ORCMAIL_SCOPE).
                                Tanpa scope, layout datar lama dipakai (kompatibel).

Exit code:
  0 sukses / SIAP        1 galat berkas atau pengiriman        2 pemakaian/identitas/Orc
  3 order tertunda / konflik        4 pengiriman tak terverifikasi

Dokumentasi: docs/commands.md, docs/protocol.md, AGENTS.md. Skrip saudara: bin/orcinit, bin/orcflow.
"""


def _repo_state_root() -> str:
    return os.environ.get("ORCMAIL_STATE_DIR") or state.mailbox_root() or str(REPO_ROOT / "state")


def _body(args: list[str], text: str = "", file_path: str = "") -> str:
    if file_path:
        if not os.path.isfile(file_path):
            raise BridgeError(f"orcmail: file tidak ditemukan: {file_path}", 1)
        return Path(file_path).read_text(encoding="utf-8")
    if text:
        return text
    if not sys.stdin.isatty():
        return sys.stdin.read()
    return ""


def _take(args: list[str], name: str) -> tuple[str, list[str]]:
    """Extract ``--name value`` or ``--name=value`` from args."""
    rest: list[str] = []
    value = ""
    index = 0
    while index < len(args):
        arg = args[index]
        if arg == name and index + 1 < len(args):
            value = args[index + 1]
            index += 2
            continue
        if arg.startswith(name + "="):
            value = arg[len(name) + 1:]
            index += 1
            continue
        rest.append(arg)
        index += 1
    return value, rest


def _flag(args: list[str], name: str) -> tuple[bool, list[str]]:
    return (name in args), [a for a in args if a != name]


def main(argv: list[str]) -> int:
    override, args = _take(argv, "--scope")
    if not args or args[0] in ("-h", "--help", "help"):
        print(HELP, end="")
        return 0 if args else USAGE

    command, rest = args[0], args[1:]
    client = herdr.Herdr()
    scope = scope_mod.resolve_scope(client, override=override)
    root = _repo_state_root()
    state.ensure(root, scope)

    try:
        if command == "whoami":
            print(mail.whoami(client))
            return 0
        if command == "orc":
            target = mail.resolve_orc(client, scope)
            print(target)
            return 0
        if command in ("report", "ask"):
            subject = rest[0] if rest and not rest[0].startswith("-") else ""
            rest = rest[1:] if subject else rest
            text, rest = _take(rest, "--text")
            file_path, rest = _take(rest, "--file")
            no_notify, rest = _flag(rest, "--no-notify")
            from_pane, rest = _take(rest, "--from")
            bead, rest = _take(rest, "--bead")
            kind = "report" if command == "report" else "decision"
            return mail.post(client, root, kind, scope, subject,
                             _body(rest, text, file_path),
                             from_pane=from_pane, no_notify=no_notify,
                             bead=bead)
        if command == "order":
            target = rest[0] if rest and not rest[0].startswith("-") else ""
            rest = rest[1:] if target else rest
            text, rest = _take(rest, "--text")
            file_path, rest = _take(rest, "--file")
            deliver, rest = _take(rest, "--deliver")
            no_notify, rest = _flag(rest, "--no-notify")
            return order_mod.order(client, root, scope, target,
                                   _body(rest, text, file_path),
                                   deliver_mode="never" if no_notify else (deliver or "auto"))
        if command == "deal":
            pane = rest[0] if rest else ""
            if pane:
                try:
                    pane, _ = target_mod.resolve(client, pane)
                except BridgeError:
                    pass
            return order_mod.deal(client, pane, rest[1] if len(rest) > 1 else "")
        if command == "board":
            sub = rest[0] if rest else "ls"
            tail = rest[1:]
            if sub == "ls":
                return board.board_ls(root, scope, client)
            if sub == "set":
                key = tail[0] if tail else ""
                text, tail = _take(tail[1:], "--text")
                force, _ = _flag(tail, "--force")
                return board.board_set(root, scope, key, text, force, client=client)
            if sub == "done":
                return board.board_done(root, scope, tail[0] if tail else "", client=client)
            if sub == "show":
                return board.board_show(root, scope, tail[0] if tail else "", client=client)
            raise BridgeError(f"orcmail board: subperintah tidak dikenal: {sub}", USAGE)
        if command == "inbox":
            return mail.inbox(root, scope)
        if command == "read":
            return mail.read(root, scope, rest[0] if rest else "")
        if command == "ack":
            return mail.ack(root, scope, rest[0] if rest else "")
        if command == "status":
            return mail.status(client, root, scope)
        if command == "idle":
            return board.idle(client, root, scope)
        if command == "doctor":
            return doctor_mod.doctor(client, root, scope)
        if command == "migrate-state":
            apply = "--apply" in rest
            return doctor_mod.migrate(root, client, apply=apply)
        print(f"orcmail: subperintah tidak dikenal: {command}", file=sys.stderr)
        print(HELP, end="", file=sys.stderr)
        return USAGE
    except BridgeError as exc:
        print(str(exc), file=sys.stderr)
        return exc.code if exc.code is not None else USAGE
