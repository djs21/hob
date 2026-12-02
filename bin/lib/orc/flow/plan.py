"""``orcflow plan``: check a workflow before any agent is woken.

Prints a human summary and, with ``--json``, a stable shape:
``{beads, errors, ok, phases, scope, warnings}``. Exit 2 when anything is
rejected; exit 0 with warnings printed when the run may proceed.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any

from . import policy as policy_mod
from . import workflow as workflow_mod

EXIT_REJECTED = 2


def build(root: str, scope: str) -> dict[str, Any]:
    result: dict[str, Any] = {"ok": False, "scope": scope, "phases": [],
                              "beads": [], "errors": [], "warnings": []}
    try:
        effective = policy_mod.load(root)
    except policy_mod.PolicyError as exc:
        result["errors"].append(f"policy: {exc}")
        return result
    try:
        doc = workflow_mod.load(root, scope)
    except workflow_mod.WorkflowError as exc:
        result["errors"].append(str(exc))
        return result
    errors, warnings, ordered = workflow_mod.check(doc, root, effective)
    result["errors"] = errors
    result["warnings"] = warnings
    result["beads"] = ordered
    result["phases"] = [str(p.get("id")) for p in doc.get("phases") or []
                        if isinstance(p, dict) and p.get("id")]
    result["ok"] = not errors
    return result


def render(result: dict[str, Any]) -> str:
    lines = [f"PLAN scope={result['scope']} ok={str(result['ok']).lower()} "
             f"fase={len(result['phases'])} bead={len(result['beads'])}"]
    for phase in result["phases"]:
        lines.append(f"  fase {phase}")
    for warning in result["warnings"]:
        lines.append(f"  peringatan: {warning}")
    for error in result["errors"]:
        lines.append(f"  tolak: {error}")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    root = ""
    scope = ""
    as_json = False
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg in ("-h", "--help"):
            print("Usage: python3 -m orc.flow.plan [--json] [--scope <slug>] <root>\n"
                  "\n"
                  "Validasi workflow/<scope>.yaml terhadap policy dan tracker. Menolak\n"
                  "bead ganda, siklus dependensi, acceptance/order hilang, fase kosong,\n"
                  "kunci tak dikenal, dan bead yang tidak dikenal tracker. Memberi\n"
                  "peringatan untuk bead L tanpa dekomposisi, wip>1 tanpa worktree, dan\n"
                  "kontradiksi policy vs AGENTS.md. Exit 2 bila ada yang ditolak.")
            return 0
        if arg == "--json":
            as_json = True
            index += 1
            continue
        if arg == "--scope" and index + 1 < len(argv):
            scope = argv[index + 1]
            index += 2
            continue
        if arg.startswith("-"):
            print(f"plan: argumen tak dikenal: {arg}", file=sys.stderr)
            return EXIT_REJECTED
        root = arg
        index += 1
    if not root:
        print("plan: butuh <root>", file=sys.stderr)
        return EXIT_REJECTED
    if not scope:
        scope = os.path.basename(os.path.abspath(root))
        try:
            effective = policy_mod.load(root)
            scope = str(effective.get("project") or scope)
        except policy_mod.PolicyError:
            pass
    result = build(root, scope)
    print(json.dumps(result, indent=2, sort_keys=True) if as_json else render(result))
    return 0 if result["ok"] else EXIT_REJECTED


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main(sys.argv[1:]))
