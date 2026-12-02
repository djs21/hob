"""`orcflow` command line: one entry point, one engine, no hidden state.

Subcommands mirror the plan: init (detect), plan, run, status, next, tools,
approve, revoke, doctor. The engine is built from the committed policy and the
workflow file, so the CLI never decides authority on its own.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any

from . import agents_md, brief, doctor, gates, next as next_mod, plan, policy as policy_mod
from . import status as status_mod
from . import tools as tools_mod
from . import workflow as workflow_mod
from .adapters.placement import Placement
from .adapters.tracker import Tracker
from .adapters.transport import Transport
from .adapters.vcs import Vcs
from .engine import Engine
from .state import RunState
from .wait import Sink

HELP = """orcflow — jalankan workflow sampai selesai, dengan verifikasi dan gerbang.

Pemakaian:
  orcflow <subperintah> [opsi] [root]

Subperintah:
  init [--detect]            tulis .orcflow/policy.yaml (deteksi), tidak menimpa
  plan [--scope S] [--json]  validasi workflow/<scope>.yaml (exit 2 bila ditolak)
  run [--scope S] [--fresh] [--allow-close] [--yes] [--max-steps N]
      [--once|--step] [--timeout SECONDS]
                             loop: pilih bead -> order -> tunggu -> acceptance -> tutup/ask
  next [--as worker]         cetak SATU direktif untuk agen (jangan menebak)
  status [--audit]           ringkasan run; --audit melaporkan close tanpa acceptance
  approve <fase> --by <nama> [--note T]   catat persetujuan gerbang (append-only)
  revoke  <fase> --by <nama> [--note T]   cabut persetujuan (juga tercatat)
  tools [--json]             manifest tool (wajib/opsional, contoh)
  doctor                     vonis ORCFLOW SIAP / ORCFLOW TIDAK SIAP: <alasan>

Prinsip:
  * wewenang dari .orcflow/policy.yaml; tanpa policy = deny-all
  * satu run = satu repo = satu scope; lock mencegah dua orkestrator
  * tidak ada sleep/polling: tunggu lewat socket (select) dengan deadline
  * orcflow tidak pernah commit/push; ia mengekspor tracker di akhir
  * run tanpa batas memang menunggu sampai deadline stall; untuk peran
    dispatcher pakai --once (satu transisi) atau --step (alias eksplisit)
  * close hanya oleh pemilik wewenang di policy, selain itu `orcmail ask`

Exit code:
  0 siap/selesai    2 argumen, policy, atau workflow tidak valid
  3 konflik (Orc lain, blok ganda, gate ditolak)    4 pengiriman tak terverifikasi

Dokumentasi: README.md, AGENTS.md, docs/superpowers/specs/2026-12-01-orcflow-design.md.
"""


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(HELP, end="")
        return 0
    command, rest = argv[0], argv[1:]
    if command == "plan":
        return plan.main(rest)
    if command == "doctor":
        return doctor.main(rest or [os.getcwd()])
    if command == "tools":
        return tools_mod.main(rest)
    if command == "init":
        return _init(rest)
    if command == "next":
        return _next(rest)
    if command == "status":
        return _status(rest)
    if command in ("approve", "revoke"):
        return _gate(command, rest)
    if command == "run":
        return _run(rest)
    print(f"orcflow: subperintah tak dikenal: {command}", file=sys.stderr)
    return 2


# ----------------------------------------------------------------- helpers
def _split(argv: list[str]) -> tuple[dict[str, str], list[str]]:
    flags: dict[str, str] = {}
    positional: list[str] = []
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg.startswith("--"):
            name = arg[2:]
            value = "1"
            if "=" in name:
                name, value = name.split("=", 1)
            elif index + 1 < len(argv) and not argv[index + 1].startswith("--") \
                    and name in {"scope", "by", "note", "max-steps", "timeout"}:
                value = argv[index + 1]
                index += 1
            flags[name] = value
        elif arg.startswith("-"):
            flags[arg.lstrip("-")] = "1"
        else:
            positional.append(arg)
        index += 1
    return flags, positional


def _root(positional: list[str]) -> str:
    return positional[0] if positional else os.getcwd()


def _scope(root: str) -> str:
    try:
        effective = policy_mod.load(root)
    except policy_mod.PolicyError:
        return os.path.basename(os.path.abspath(root))
    return str(effective.get("project") or os.path.basename(os.path.abspath(root)))


def _engine(root: str, scope: str, allow_close: bool = False) -> Engine:
    effective = policy_mod.load(root, allow_close=allow_close)
    doc = workflow_mod.load(root, scope)
    client = None
    if os.environ.get("ORCFLOW_PLACEMENT", "herdr") != "none":
        from ..herdr import Herdr
        client = Herdr()
    return Engine(root, scope, effective, doc, Tracker(effective, root),
                  Transport(effective, root, scope), Placement(effective, client),
                  Vcs(effective, root), RunState(root, scope))


# ------------------------------------------------------------- subcommands
def _init(argv: list[str]) -> int:
    flags, positional = _split(argv)
    root = _root(positional)
    path = os.path.join(root, ".orcflow", "policy.yaml")
    if os.path.exists(path) and "force" not in flags:
        print(f"orcflow init: {path} sudah ada (pakai --force untuk menimpa)",
              file=sys.stderr)
        return 3
    text = _detect_policy(root)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    print(f"orcflow init: menulis {path} (deteksi; periksa placement dan authority)")
    return 0


def _detect_policy(root: str) -> str:
    if os.path.exists(os.path.join(root, ".sbeads", "sbeads.db")):
        tracker = "sbeads"
    elif os.path.exists(os.path.join(root, ".beads")):
        tracker = "bd"
    else:
        tracker = "file"
    lines = [f"project: {os.path.basename(os.path.abspath(root))}",
             "version: 1",
             "# Mailbox tinggal di root project ini, bukan state/* milik repo bridge.",
             "paths:",
             '  mailbox: ".agents/mailbox"',
             "tracker:",
             f"  kind: {tracker}"]
    if tracker == "sbeads":
        lines += ['  ready: "sbeads ready"', '  show: "sbeads show {id}"',
                  '  claim: "sbeads claim {id} --agent {agent}"',
                  '  close: "sbeads close {id}"', '  export: "sbeads export"']
    lines += ["vcs:", "  kind: " + ("git" if os.path.exists(os.path.join(root, ".git")) else "none"),
              "  commit_by: none", "  push_by: none", "  worktree_per_bead: false",
              "authority:", "  close: none", "  autonomy: false", "  allow_push: false",
              "verify:",
              "  global: " + ('"make test"' if os.path.exists(os.path.join(root, "Makefile")) else '""'),
              "placement: {}", "gates:", "  phases: []", "  auto: false"]
    return "\n".join(lines) + "\n"


def _next(argv: list[str]) -> int:
    flags, positional = _split(argv)
    root = _root(positional)
    engine = _engine(root, _scope(root))
    print(next_mod.directive(engine, as_worker=bool(flags.get("as"))))
    return 0


def _status(argv: list[str]) -> int:
    flags, positional = _split(argv)
    root = _root(positional)
    scope = _scope(root)
    engine = _engine(root, scope)
    data = engine.state.load()
    report = status_mod.summary(data, engine.doc, engine.tracker)
    problems = status_mod.audit(data, engine.doc, engine.tracker) if flags.get("audit") else None
    print(status_mod.render(report, problems))
    return 2 if problems else 0


def _gate(command: str, argv: list[str]) -> int:
    flags, positional = _split(argv)
    if not positional:
        print(f"orcflow {command}: butuh <fase>", file=sys.stderr)
        return 2
    root = _root(positional[1:])
    scope = _scope(root)
    state = RunState(root, scope)
    data = state.load()
    try:
        if command == "approve":
            data = gates.approve(data, positional[0], flags.get("by", ""), flags.get("note", ""))
        else:
            data = gates.revoke(data, positional[0], flags.get("by", ""), flags.get("note", ""))
    except gates.GateError as exc:
        print(f"orcflow {command}: {exc}", file=sys.stderr)
        return 2
    state.save(data)
    print(f"orcflow {command}: {positional[0]} oleh {flags.get('by')}")
    return 0


def _run(argv: list[str]) -> int:
    flags, positional = _split(argv)
    root = _root(positional)
    scope = flags.get("scope") or _scope(root)
    try:
        if flags.get("allow-close"):
            policy_mod.load(root, allow_close=True)
        gates.require_yes(policy_mod.load(root), bool(flags.get("yes")))
    except (policy_mod.PolicyError, gates.GateError) as exc:
        print(f"orcflow run: {exc}", file=sys.stderr)
        return 2
    engine = _engine(root, scope, allow_close=bool(flags.get("allow-close")))
    state = engine.state
    if flags.get("fresh"):
        state.save({"run": f"run-{scope}", "scope": scope, "beads": {},
                    "approvals": [], "cursor": 0})
    if not state.lock():
        print("orcflow run: scope ini sudah punya orkestrator (lock)", file=sys.stderr)
        return 3
    sink = Sink(os.path.join(root, ".orcflow", f"{scope}.sock"))
    engine.wait = sink  # the loop blocks on this; without it wait returns at once
    os.environ["ORCMAIL_EVENT_SINK"] = sink.path
    mailbox = policy_mod.mailbox_root(root, engine.policy)
    os.makedirs(mailbox, exist_ok=True)
    sink_file = os.path.join(mailbox, f"{scope}.sink")
    with open(sink_file, "w", encoding="utf-8") as handle:
        handle.write(sink.path + "\n")
    once = bool(flags.get("once") or flags.get("step"))
    timeout = float(flags.get("timeout") or 0)
    limit = 1 if once else int(flags.get("max-steps", "200"))
    import signal

    def _stop(signum: int, _frame: object) -> None:
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    try:
        for _ in range(limit):
            action, payload = engine.plan_next()
            if action in ("done", "idle"):
                engine.apply(action, payload)
                print(f"orcflow run: {action}")
                return 0
            if action == "wait" and timeout:
                payload = dict(payload, deadline=timeout)
            if action in ("blocked", "gate"):
                engine.apply(action, payload)
                print(next_mod.directive(engine))
                return 3
            engine.apply(action, payload)
            if action == "dispatch":
                print(f"dispatch {payload['bead']} -> {payload['role']}")
            elif action == "verify":
                print(f"verify {payload['bead']}")
            elif action == "wait":
                print(f"wait deadline={int(payload.get('deadline') or 0)}s")
            if once:
                return 0
        print("orcflow run: batas langkah tercapai", file=sys.stderr)
        return 1
    finally:
        sink.close()
        try:
            os.unlink(sink_file)
        except OSError:
            pass
        state.unlock()


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main(sys.argv[1:]))
