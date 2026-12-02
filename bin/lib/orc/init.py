"""Role initiation: turn a pane into an Orc or a worker for one project scope.

`orcinit` is its own command (not an `orcmail` subcommand). It wires together
what a human used to do by hand: pick the scope, create or open the workspace,
start or rename the agent, enforce one Orc per scope, and write a brief.

Two Herdr facts shape the flow:

* Herdr only starts an agent in a pane whose shell sits at the prompt, so a
  start always needs a fresh pane -- while `orcinit` runs, its own pane is busy.
* `kind` must be a Herdr agent kind. A wrapper command such as `pig-herdr` is
  not a kind, so it runs through `--bin` (or the `pig` shorthand) with
  `HERDR_AGENT` telling Herdr which screen manifest to use.
"""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
import time
from typing import Any

from . import herdr, scope as scope_mod, state
from .errors import BridgeError, USAGE, UNVERIFIED

KINDS = ("pi claude codex gemini cursor devin agy cline omp mastracode opencode "
         "copilot kimi kiro droid amp grok hermes kilo qodercli qwen letta maki muse").split()
SHORTHANDS = {"pig": ("pig-herdr", "pi")}

HELP = """orcinit — jadikan pane ini Orc atau pekerja untuk satu project (scope).

Pemakaian:
  orcinit <orc|agent> <agent-kind> [scope] [opsi]
  orcinit <orc|agent> --bin <perintah> [scope] [opsi]
  orcinit <orc|agent> pig [scope] [opsi]          # shorthand wrapper pig-herdr

Argumen:
  orc|agent        peran pane ini
  agent-kind       kind Herdr (pi, codex, claude, agy, ...); lihat `herdr agent --help`
  scope            slug project; default: nama folder project pane ini
  --bin <cmd>      jalankan perintah wrapper di pane (HERDR_AGENT=<manifest>)
                   jangan pakai `pig -c`: itu melanjutkan sesi yang sama, bukan
                   memulai agen baru untuk Orc
  --manifest <m>   manifest untuk --bin (default pi)
  --name <slug>    nama peran eksplisit (suffix -<scope> selalu ditempel)
  --worktree <b>   buat/buka worktree branch <b> dan jalankan agen di sana
  --bind           jangan buat/buka workspace; pane harus sudah di scope itu
  --split          paksa pane saudara (default: pane ini sendiri jadi peran)
  --takeover       ganti Orc lama (di-rename retired-orc-<scope>-<HHMMSS>)
  --brief          kirim satu baris "BRIEF <path> :: baca dan ikuti"
  --no-agents      jangan sentuh AGENTS.md (blok kontrak tidak ditulis)
  --force-agents   timpa blok AGENTS.md yang diedit tangan (hash tidak cocok)
  --dry-run        cetak rencana, tidak mengubah apa pun
  -- <arg...>      argumen tambahan untuk agen (mis. profil agy)

Perilaku:
  * satu Orc per scope: idempoten di pane yang sama, exit 3 bila pane lain memegangnya
  * default: pane tempat orcinit dijalankan MENJADI Orc/pekerja (exec);
    pakai --split bila ingin pane saudara, dan fallback ke pane baru terjadi
    bila pane ini belum berada di workspace scope-nya
  * brief selalu ditulis ke state/brief/<scope>/brief-<peran>.md

Exit code:
  0 siap    2 argumen/scope tak valid    3 konflik peran    4 agen gagal start

Dokumentasi: README.md (bagian 2b), AGENTS.md. Skrip saudara: bin/orcmail.
"""


def _flag(args: list[str], name: str) -> tuple[bool, list[str]]:
    return (name in args), [a for a in args if a != name]


def _take(args: list[str], name: str) -> tuple[str, list[str]]:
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


def _agent_pane(client: Any, name: str) -> str:
    info = client.agent_get(name)
    return str((info or {}).get("pane_id") or "")


def _panes(client: Any) -> list[dict[str, Any]]:
    try:
        return list(client.pane_list())
    except BridgeError:
        return []


def _pane_record(client: Any, pane_id: str) -> dict[str, Any] | None:
    for pane in _panes(client):
        if pane.get("pane_id") == pane_id:
            return pane
    return None


def resolve_fresh_pane(client: Any, stale: str, workspace_id: str, project: str,
                       self_pane: str) -> str:
    """A pane that is really free, even if Herdr renumbered panes since the split.

    Pane ids are opaque handles, not identity: a split or move can change them,
    so a remembered id may now name a different pane (or none). Prefer the id
    when it still points at a free pane, otherwise pick the free pane in this
    workspace whose cwd is the project -- never the caller's own pane.
    """
    record = _pane_record(client, stale)
    if record is not None and not record.get("agent") and stale != self_pane:
        return stale
    candidate = ""
    for pane in _panes(client):
        pane_id = str(pane.get("pane_id") or "")
        if not pane_id or pane_id == self_pane:
            continue
        if workspace_id and pane.get("workspace_id") != workspace_id:
            continue
        if pane.get("agent"):
            continue
        cwd = os.path.normpath(str(pane.get("foreground_cwd") or pane.get("cwd") or ""))
        if project and cwd and cwd != os.path.normpath(project):
            continue
        candidate = pane_id
        break
    if candidate:
        return candidate
    return stale if stale and stale != self_pane else ""


def name_started_agent(client: Any, workspace_id: str, manifest: str, self_pane: str,
                       desired: str, timeout: float = 20.0) -> bool:
    """Find the agent this call started and give it the role name.

    Discovery, not the recalled pane id: the role name must land on the pane that
    actually runs the new agent, and the caller's pane must never be renamed.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _agent_pane(client, desired):
            return True
        for pane in _panes(client):
            pane_id = str(pane.get("pane_id") or "")
            if not pane_id or pane_id == self_pane:
                continue
            if workspace_id and pane.get("workspace_id") != workspace_id:
                continue
            if str(pane.get("agent") or "") != manifest:
                continue
            if str(pane.get("name") or ""):
                continue
            try:
                client.agent_rename(pane_id, desired)
            except BridgeError:
                continue
            for _ in range(20):
                if _agent_pane(client, desired):
                    return True
                time.sleep(0.25)
        time.sleep(0.5)
    return False


def wait_and_name(client: Any, pane: str, desired: str, timeout: float = 20.0) -> bool:
    """Give the pane its role name once Herdr can see an agent in it.

    A wrapper (`--bin`) registers itself a moment after `pane run`, so renaming
    right after the run is a race the old code lost: the pane was left as an
    unnamed `pi` and `orcinit` reported "agent tidak muncul".
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _agent_pane(client, desired):
            return True
        info = client.agent_get(pane)
        if info is not None:
            try:
                client.agent_rename(pane, desired)
            except BridgeError:
                pass
            for _ in range(20):
                if _agent_pane(client, desired):
                    return True
                time.sleep(0.25)
        time.sleep(0.5)
    return False




def _policy(project: str) -> dict:
    """Effective policy for the project, or deny-all defaults when unreadable."""
    try:
        from .flow import policy as policy_mod
        return policy_mod.load(project)
    except Exception:  # noqa: BLE001 - a broken policy must not block role setup
        return {}


def _brief_text(role: str, scope: str, agent: str, pane: str, project: str) -> str:
    from .flow import brief as brief_mod
    return brief_mod.render(role, scope, agent, pane, project, _policy(project))


def _brief_path(scope: str, role: str) -> str:
    return os.path.join(state.kind_dir(os.environ.get("ORCMAIL_STATE_DIR") or
                                     str(_repo_state()), "brief", scope),
                        f"brief-{role}.md")


def _write_brief(scope: str, role: str, agent: str, pane: str, project: str) -> str:
    path = _brief_path(scope, role)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(_brief_text(role, scope, agent, pane, project))
    return path


def _apply_agents(project: str, scope: str, no_agents: bool,
                  force_agents: bool) -> int:
    """Write the AGENTS.md contract block; 0 ok, 3 conflict (hand edit)."""
    if no_agents:
        return 0
    from .flow import agents_md as agents_md_mod
    try:
        action, note = agents_md_mod.apply(project, scope, _policy(project),
                                           force=force_agents)
    except agents_md_mod.AgentsError as exc:
        print(f"orcinit: {exc}", file=sys.stderr)
        return 3
    except OSError as exc:
        print(f"orcinit: AGENTS.md dilewati: {exc}", file=sys.stderr)
        return 0
    print(f"AGENTS.md: {action}" + (f" ({note})" if note else ""))
    return 0


def main(argv: list[str]) -> int:
    from . import herdr as herdr_mod

    if not argv or argv[0] in ("-h", "--help", "help"):
        print(HELP, end="")
        return 0 if argv else USAGE

    role = argv[0]
    if role not in ("orc", "agent"):
        print(f"orcinit: peran tidak sah: '{role}' (orc|agent)", file=sys.stderr)
        return USAGE
    args = argv[1:]

    extra: list[str] = []
    if "--" in args:
        cut = args.index("--")
        extra = args[cut + 1:]
        args = args[:cut]

    binary, args = _take(args, "--bin")
    manifest, args = _take(args, "--manifest")
    name, args = _take(args, "--name")
    worktree, args = _take(args, "--worktree")
    bind, args = _flag(args, "--bind")
    force_split, args = _flag(args, "--split")
    takeover, args = _flag(args, "--takeover")
    brief, args = _flag(args, "--brief")
    no_agents, args = _flag(args, "--no-agents")
    force_agents, args = _flag(args, "--force-agents")
    dry_run, args = _flag(args, "--dry-run")
    scoped_flag, args = _take(args, "--scope")

    positional = [a for a in args if not a.startswith("-")]
    kind = ""
    if positional:
        candidate = positional[0]
        if candidate in KINDS:
            kind = candidate
            positional = positional[1:]
        elif candidate in SHORTHANDS:
            binary, manifest = SHORTHANDS[candidate]
            positional = positional[1:]
        elif not binary:
            print(f"orcinit: kind tidak didukung: '{candidate}'. Untuk wrapper gunakan "
                  "--bin <perintah> (mis. --bin pig-herdr --manifest pi), atau pakai "
                  "salah satu kind: " + ", ".join(KINDS[:6]) + ", ...",
                  file=sys.stderr)
            return USAGE
        else:
            positional = positional[1:]
    if not kind and not binary:
        print("orcinit: butuh <agent-kind> atau --bin <perintah>", file=sys.stderr)
        return USAGE
    if binary and not kind:
        kind = manifest or "pi"
    if positional:
        scope_arg = positional[0]
        positional = positional[1:]
    else:
        scope_arg = ""
    if positional:
        print(f"orcinit: argumen tak dikenal: {' '.join(positional)}", file=sys.stderr)
        return USAGE

    client = herdr_mod.Herdr()
    self_pane = os.environ.get("HERDR_PANE_ID", "").strip()
    if not self_pane:
        print("orcinit: HERDR_PANE_ID kosong; jalankan di dalam pane Herdr", file=sys.stderr)
        return USAGE

    project = scope_mod.project_dir(client, self_pane)
    scope = scope_mod.slugify(scoped_flag) or scope_mod.scope_for_project(
        client, project, requested=scope_arg)
    if not scope:
        print(f"orcinit: tidak bisa menentukan scope dari '{project}'", file=sys.stderr)
        return USAGE

    # --- in-place or sibling -------------------------------------------
    # The default is the pane the human ran this in: exec the agent there so the
    # pane itself becomes the role. `--split` asks for a sibling pane instead.
    caller_ws = scope_mod.pane_workspace(client, self_pane)
    caller_label = scope_mod.slugify(scope_mod.workspace_label(client, caller_ws)) if caller_ws else ""
    caller_has_agent = client.agent_get(self_pane) is not None
    in_place = (not force_split and not bind and not worktree
                and not caller_has_agent and caller_ws and caller_label == scope)
    if in_place:
        workspace_id = caller_ws

    # --- workspace ------------------------------------------------------
    if not in_place:
        workspace_id = ""
    target = self_pane
    fresh = ""
    created_pane = ""
    if in_place:
        pass
    elif bind:
        workspace_id = scope_mod.pane_workspace(client, self_pane)
        if not workspace_id:
            print(f"orcinit --bind: pane '{self_pane}' tidak punya workspace", file=sys.stderr)
            return USAGE
        label = scope_mod.workspace_label(client, workspace_id)
        if scope_mod.slugify(label) != scope:
            print(f"orcinit --bind: pane di workspace '{label}', bukan scope '{scope}'",
                  file=sys.stderr)
            return 3
    else:
        existing = scope_mod.workspaces_with_label(client, scope)
        if existing:
            workspace_id = existing[0]
            if scope_mod.pane_workspace(client, self_pane) != workspace_id:
                print(f"orcinit: scope '{scope}' sudah punya workspace {workspace_id}; "
                      "jalankan dari pane di workspace itu atau pakai --bind",
                      file=sys.stderr)
                return 3
        elif dry_run:
            target = "<pane-baru>"
        else:
            created = client.workspace_create(project, scope) or {}
            workspace_id = str(((created.get("result") or {}).get("workspace") or {})
                               .get("workspace_id") or "")
            target = str(((created.get("result") or {}).get("root_pane") or {})
                         .get("pane_id") or "")
            if not workspace_id or not target:
                print(f"orcinit: gagal membuat workspace '{scope}'", file=sys.stderr)
                return UNVERIFIED

    # --- worktree -------------------------------------------------------
    if worktree:
        if dry_run:
            print(f"PLAN worktree branch={worktree} cwd={project}")
        else:
            opened = client.worktree_open(worktree, project)
            if not opened or "error" in (opened or {}):
                opened = client.worktree_create(worktree, project)
            result = (opened or {}).get("result") or {}
            ws = (result.get("workspace") or {})
            root = (result.get("root_pane") or {})
            if ws.get("workspace_id"):
                workspace_id = str(ws["workspace_id"])
            if root.get("pane_id"):
                target = str(root["pane_id"])
            if not workspace_id or not target:
                print(f"orcinit: gagal menyiapkan worktree '{worktree}'", file=sys.stderr)
                return UNVERIFIED

    # --- name -----------------------------------------------------------
    if role == "orc":
        desired = f"orc-{scope}"
    elif name:
        desired = f"{scope_mod.slugify(name)}-{scope}"
    else:
        index = 1
        while _agent_pane(client, f"agent-{scope}-{index}"):
            index += 1
        desired = f"agent-{scope}-{index}"

    # --- one Orc per scope ---------------------------------------------
    retired = ""
    if role == "orc":
        holder = _agent_pane(client, f"orc-{scope}")
        if holder and holder == target:
            # Already the role: still make the contract discoverable, because this
            # is the normal path after a /resume or a second orcinit.
            _write_brief(scope, role, desired, target, project)
            code = _apply_agents(project, scope, no_agents, force_agents)
            if code:
                return code
            print(f"ORCINIT SIAP: pane {target} sudah menjadi {desired} (scope {scope})")
            return 0
        if holder:
            if not takeover:
                print(f"orcinit: scope '{scope}' sudah punya Orc di pane {holder}; "
                      "pakai --takeover untuk menggantikan", file=sys.stderr)
                return 3
            retired = f"retired-orc-{scope}-{time.strftime('%H%M%S', time.gmtime())}"

    brief_path = os.path.join(state.kind_dir(os.environ.get("ORCMAIL_STATE_DIR") or
                                             str(_repo_state()), "brief", scope),
                              f"brief-{role}.md")

    if dry_run:
        print(f"PLAN scope={scope} workspace={workspace_id or '<baru>'} "
              f"target={self_pane if in_place else target}"
              f"{' (in-place: pane ini)' if in_place else ''} "
              f"agent={desired} kind={kind} brief={brief_path}"
              + (f" bin={binary}" if binary else ""))
        if retired:
            print(f"PLAN rename-holder orc-{scope} -> {retired}")
        if brief:
            print(f"PLAN prompt {target}: BRIEF {brief_path} :: baca dan ikuti")
        if not no_agents:
            print(f"PLAN agents {os.path.join(project, 'AGENTS.md')} "
                  f"(blok kontrak scope={scope})")
        return 0

    # --- AGENTS.md contract block ---------------------------------------
    code = _apply_agents(project, scope, no_agents, force_agents)
    if code:
        return code

    if retired:
        try:
            client.agent_rename(_agent_pane(client, f"orc-{scope}"), retired)
        except BridgeError:
            pass

    # --- in-place: this pane becomes the agent ---------------------------
    if in_place:
        os.makedirs(os.path.dirname(brief_path), exist_ok=True)
        with open(brief_path, "w", encoding="utf-8") as handle:
            handle.write(_brief_text(role, scope, desired, self_pane, project))
        absolute = os.path.realpath(brief_path)
        if binary:
            command = f"{binary}"
            if extra:
                command += " " + " ".join(shlex.quote(a) for a in extra)
        else:
            command = kind
            if extra:
                command += " " + " ".join(shlex.quote(a) for a in extra)
        libdir = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
        helper_env = dict(os.environ)
        helper_env["PYTHONPATH"] = libdir + (":" + helper_env["PYTHONPATH"]
                                             if helper_env.get("PYTHONPATH") else "")
        helper_args = [sys.executable, "-m", "orc.selfname", "--pane", self_pane,
                       "--name", desired]
        if brief:
            helper_args += ["--brief", absolute]
        try:
            subprocess.Popen(helper_args, env=helper_env, start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass
        print("ORCINIT SIAP")
        print(f"  scope     : {scope}")
        print(f"  workspace : {workspace_id}")
        print(f"  pane      : {self_pane} (pane ini, in-place)")
        print(f"  agen      : {desired} ({kind})")
        print(f"  brief     : {brief_path}")
        print(f"  export    : export ORCMAIL_SCOPE={scope}")
        print(f"  catatan   : pane ini sekarang menjalankan {desired}; "
              "kembali ke shell setelah agen keluar", flush=True)
        agent_env = dict(os.environ)
        agent_env["HERDR_AGENT"] = manifest or kind
        try:
            os.execvpe("sh", ["sh", "-c", command], agent_env)
        except OSError as exc:
            print(f"orcinit: gagal menjalankan '{command}': {exc}", file=sys.stderr)
            return UNVERIFIED

    # --- start or rename ------------------------------------------------
    current = client.agent_get(target)
    if current is not None:
        try:
            client.agent_rename(target, desired)
        except BridgeError as exc:
            print(f"orcinit: gagal menamai ulang agen di pane {target}: {exc}", file=sys.stderr)
            return UNVERIFIED
    else:
        start_target = target
        if target == self_pane:
            sibling = client.pane_split(self_pane, project)
            if sibling:
                start_target = sibling
                created_pane = sibling
                fresh = " (pane baru: pane pemanggil sedang menjalankan orcinit)"
        if binary:
            command = f"HERDR_AGENT={manifest or kind} {binary}"
            if extra:
                command += " " + " ".join(shlex.quote(a) for a in extra)
            start_target = resolve_fresh_pane(client, start_target, workspace_id,
                                              project, self_pane)
            if not start_target or start_target == self_pane:
                print("orcinit: --bin butuh pane baru; pane pemanggil sedang sibuk",
                      file=sys.stderr)
                return UNVERIFIED
            created_pane = start_target
            client.pane_run(start_target, command)
            if not name_started_agent(client, workspace_id, manifest or kind,
                                      self_pane, desired):
                try:
                    client.pane_close(created_pane)
                except BridgeError:
                    pass
                print(f"orcinit: agen '{desired}' tidak muncul setelah inisiasi "
                      f"(pane {created_pane}, pane ditutup); periksa pane itu atau "
                      "jalankan dengan --kind alih-alih --bin", file=sys.stderr)
                return UNVERIFIED
        else:
            try:
                client.agent_start(desired, kind, start_target, extra)
            except BridgeError as exc:
                print(f"orcinit: gagal memulai '{kind}' di pane {start_target}: {exc}",
                      file=sys.stderr)
                return UNVERIFIED
        target = start_target

    if binary:
        target = _agent_pane(client, desired) or target

    if not wait_and_name(client, target, desired):
        # Do not leave a pane we created running an unnamed agent: close it and
        # say which pane it was, so a retry is not confused by the rubble.
        if created_pane:
            try:
                client.pane_close(created_pane)
            except BridgeError:
                pass
        print(f"orcinit: agen '{desired}' tidak muncul setelah inisiasi "
              f"(pane {target}{', pane ditutup' if created_pane else ''}); "
              "periksa pane itu atau jalankan dengan --kind alih-alih --bin",
              file=sys.stderr)
        return UNVERIFIED

    os.makedirs(os.path.dirname(brief_path), exist_ok=True)
    with open(brief_path, "w", encoding="utf-8") as handle:
        handle.write(_brief_text(role, scope, desired, target, project))

    if brief:
        absolute = os.path.realpath(brief_path)
        try:
            client.agent_prompt(target, f"BRIEF {absolute} :: baca dan ikuti")
        except BridgeError:
            pass

    # Re-read the briefing scope: the caller's own export line.
    print("ORCINIT SIAP")
    print(f"  scope     : {scope}")
    print(f"  workspace : {workspace_id or '<baru>'}")
    print(f"  pane      : {target}{fresh}")
    print(f"  agen      : {desired} ({kind})")
    print(f"  brief     : {brief_path}")
    print(f"  export    : export ORCMAIL_SCOPE={scope}")
    return 0


def _repo_state() -> str:
    from pathlib import Path
    return str(Path(__file__).resolve().parents[3] / "state")


def dispatch(argv: list[str]) -> int:
    try:
        return main(argv)
    except BridgeError as exc:
        print(str(exc), file=sys.stderr)
        return exc.code
