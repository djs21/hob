"""Policy: the committed, deny-by-default rule file for one repo.

Authority is not a property of the bridge, it is a property of the project: the
sibling repositories disagree (firegoal-mini forbids the Orc to commit, firesql
uses bd, fireSOC demands one writer per worktree). So every run reads
``.orcflow/policy.yaml``; without it the run is denied — no close, no commit, no
push, and every phase gated.

``.orcflow/local.yaml`` may only override how THIS machine works (placement,
wait, log paths). It can never widen authority; an attempt to do so is an error,
because a gitignored file must not be able to grant powers the committed policy
withholds.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any

from . import yamlish

POLICY_FILE = os.path.join(".orcflow", "policy.yaml")
LOCAL_FILE = os.path.join(".orcflow", "local.yaml")

DEFAULTS: dict[str, Any] = {
    "version": 1,
    "project": "",
    "tracker": {"kind": "none"},
    "vcs": {"kind": "none", "commit_by": "none", "push_by": "none",
            "worktree_per_bead": False},
    "authority": {"close": "none", "autonomy": False, "allow_push": False},
    "verify": {"global": "", "per_bead": True},
    "wait": {"kind": "auto"},
    "gates": {"phases": [], "auto": False},
    "placement": {},
    "paths": {"mailbox": ".agents/mailbox"},
    "budgets": {"S": "15m", "M": "60m", "L": "240m", "stall": "12m",
                "max_extension": 2},
}

SCHEMA: dict[str, Any] = {
    "version": "int",
    "project": "str",
    "tracker": {"kind": "str", "ready": "str", "show": "str", "claim": "str",
                "close": "str", "block": "str", "export": "str", "db": "str"},
    "vcs": {"kind": "str", "commit_by": "str", "push_by": "str",
            "worktree_per_bead": "bool"},
    "authority": {"close": "str", "autonomy": "bool", "allow_push": "bool"},
    "verify": {"global": "str", "per_bead": "bool"},
    "wait": {"kind": "str", "path": "str"},
    "gates": {"phases": "list", "auto": "bool"},
    "placement": "map",
    "log": "map",
    "paths": {"mailbox": "str"},
    "budgets": {"S": "str", "M": "str", "L": "str", "stall": "str",
                "max_extension": "int"},
}

# local.yaml may tune these and nothing else.
LOCAL_ALLOWED = {"placement", "wait", "log", "paths"}


class PolicyError(ValueError):
    pass


def load(root: str, allow_close: bool = False) -> dict[str, Any]:
    """Effective policy for ``root``; deny-all when the file is absent."""
    policy: dict[str, Any] = {}
    policy_path = os.path.join(root, POLICY_FILE)
    if os.path.exists(policy_path):
        policy = _read(policy_path)
        _validate(policy, SCHEMA, "")
    effective = _merge(DEFAULTS, policy)

    local_path = os.path.join(root, LOCAL_FILE)
    if os.path.exists(local_path):
        local = _read(local_path)
        for key in local:
            if key not in LOCAL_ALLOWED:
                raise PolicyError(
                    f"{LOCAL_FILE}: '{key}' is not allowed here; local.yaml may only "
                    f"set {sorted(LOCAL_ALLOWED)} and cannot widen authority")
        local_schema = {key: SCHEMA[key] for key in LOCAL_ALLOWED
                        if key in SCHEMA}
        _validate(local, local_schema, "")
        effective = _merge(effective, local)

    if allow_close and not effective["authority"]["autonomy"]:
        raise PolicyError(
            "--allow-close ditolak: policy authority.autonomy=false "
            "(hanya policy committed yang boleh memberi wewenang ini)")
    return effective


def mailbox_root(root: str, policy: dict[str, Any]) -> str:
    """Where the mailbox lives: <project>/state by default, never the bridge's.

    A project is where the work happens; the bridge only carries messages. The
    path is relative to the project root unless the policy makes it absolute.
    """
    relative = str((policy.get("paths") or {}).get("mailbox") or ".agents/mailbox")
    return relative if os.path.isabs(relative) else os.path.join(root, relative)


def permits_autonomy(policy: dict[str, Any], requested: bool) -> bool:
    return bool(requested) and bool(policy["authority"]["autonomy"])


def _read(path: str) -> dict[str, Any]:
    try:
        with open(path, encoding="utf-8") as handle:
            data = yamlish.parse(handle.read())
    except yamlish.YamlError as exc:
        raise PolicyError(f"{path}: {exc}") from exc
    if not isinstance(data, dict):
        raise PolicyError(f"{path}: top level must be a map")
    return data


def _validate(node: Any, schema: Any, path: str) -> None:
    where = path or "<root>"
    if schema == "map":
        if not isinstance(node, dict):
            raise PolicyError(f"{where} harus map")
        for key, value in node.items():
            if not isinstance(value, str):
                raise PolicyError(f"{_join(path, key)} harus string")
        return
    if isinstance(schema, dict):
        if not isinstance(node, dict):
            raise PolicyError(f"{where} harus map")
        for key, value in node.items():
            if key not in schema:
                raise PolicyError(f"kunci tak dikenal: {_join(path, key)}")
            _validate(value, schema[key], _join(path, key))
        return
    if schema == "str":
        if not isinstance(node, str):
            raise PolicyError(f"{where} harus string")
    elif schema == "int":
        if isinstance(node, bool) or not isinstance(node, int):
            raise PolicyError(f"{where} harus integer")
    elif schema == "bool":
        if not isinstance(node, bool):
            raise PolicyError(f"{where} harus true/false")
    elif schema == "list":
        if not isinstance(node, list):
            raise PolicyError(f"{where} harus list")


def _join(path: str, key: str) -> str:
    return f"{path}.{key}" if path else key


def _merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in overlay.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value)
        else:
            result[key] = value
    return result


def main(argv: list[str]) -> int:
    root = ""
    as_json = False
    allow_close = False
    for arg in argv:
        if arg in ("-h", "--help"):
            print("Usage: python3 -m orc.flow.policy [--json] [--allow-close] <root>\n"
                  "\n"
                  "Muat .orcflow/policy.yaml (dan local.yaml) untuk <root>, lalu cetak\n"
                  "policy efektif. Tanpa berkas policy: deny-all (close=none, autonomy\n"
                  "false, semua fase bergerbang). Kunci tak dikenal = error exit 2, dan\n"
                  "local.yaml tidak boleh menaikkan wewenang.")
            return 0
        if arg == "--json":
            as_json = True
        elif arg == "--allow-close":
            allow_close = True
        elif arg.startswith("-"):
            print(f"policy: argumen tak dikenal: {arg}", file=sys.stderr)
            return 2
        else:
            root = arg
    if not root:
        print("policy: butuh <root>", file=sys.stderr)
        return 2
    try:
        policy = load(root, allow_close=allow_close)
    except PolicyError as exc:
        print(f"policy: {exc}", file=sys.stderr)
        return 2
    if as_json:
        print(json.dumps(policy, indent=2, sort_keys=True))
    else:
        print(f"policy {os.path.abspath(root)}: close={policy['authority']['close']} "
              f"autonomy={str(policy['authority']['autonomy']).lower()} "
              f"commit_by={policy['vcs']['commit_by']}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main(sys.argv[1:]))
