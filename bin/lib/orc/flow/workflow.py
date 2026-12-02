"""Workflow file: structure only, never status.

``workflow/<scope>.yaml`` says which beads exist, in which phase, in what order,
who should get them, which order file to send and which command proves the work.
It must not record whether a bead is open or closed — the tracker owns that.

The checks here are the ones a human cannot be trusted to do by eye: duplicate
beads across phases, dependency cycles, missing acceptance, empty phases, missing
order templates, unknown keys, and beads that the tracker does not know.
"""

from __future__ import annotations

import os
import shlex
import subprocess
from typing import Any

from . import yamlish

WORKFLOW_DIR = "workflow"

TOP = {"scope", "wip", "verify", "phases", "steps"}
PHASE = {"id", "beads", "needs", "gate"}
STEP = {"role", "capability", "order", "acceptance", "size", "retry", "timeout",
        "gate", "long_running", "needs", "children"}


class WorkflowError(ValueError):
    pass


def load(root: str, scope: str) -> dict[str, Any]:
    path = os.path.join(root, WORKFLOW_DIR, f"{scope}.yaml")
    if not os.path.exists(path):
        raise WorkflowError(f"workflow tidak ada: {WORKFLOW_DIR}/{scope}.yaml")
    try:
        with open(path, encoding="utf-8") as handle:
            data = yamlish.parse(handle.read())
    except yamlish.YamlError as exc:
        raise WorkflowError(f"{path}: {exc}") from exc
    if not isinstance(data, dict):
        raise WorkflowError(f"{path}: top level harus map")
    return data


def check(workflow: dict[str, Any], root: str, policy: dict[str, Any]) -> tuple[
        list[str], list[str], list[str]]:
    """Return (errors, warnings, ordered bead ids)."""
    errors: list[str] = []
    warnings: list[str] = []

    for key in workflow:
        if key not in TOP:
            errors.append(f"kunci tak dikenal di workflow: {key}")

    phases = workflow.get("phases") or []
    if not isinstance(phases, list):
        errors.append("phases harus list")
        phases = []
    steps = workflow.get("steps") or {}
    if not isinstance(steps, dict):
        errors.append("steps harus map")
        steps = {}

    seen_ids: list[str] = []
    seen_beads: dict[str, str] = {}
    ordered: list[str] = []
    phase_ids = set()

    for index, phase in enumerate(phases):
        if not isinstance(phase, dict):
            errors.append(f"fase #{index + 1} harus map")
            continue
        for key in phase:
            if key not in PHASE:
                errors.append(f"kunci tak dikenal di fase #{index + 1}: {key}")
        phase_id = str(phase.get("id") or "")
        if not phase_id:
            errors.append(f"fase #{index + 1} tanpa id")
            continue
        if phase_id in phase_ids:
            errors.append(f"fase ganda: {phase_id}")
        phase_ids.add(phase_id)
        seen_ids.append(phase_id)
        beads = phase.get("beads") or []
        if not isinstance(beads, list) or not beads:
            errors.append(f"fase kosong: {phase_id}")
            beads = []
        for bead in beads:
            bead = str(bead)
            if bead in seen_beads:
                errors.append(f"bead ganda: {bead} (fase {seen_beads[bead]} dan {phase_id})")
                continue
            seen_beads[bead] = phase_id
            ordered.append(bead)

    for phase in phases:
        if not isinstance(phase, dict):
            continue
        for need in phase.get("needs") or []:
            if str(need) not in phase_ids:
                errors.append(f"fase {phase.get('id')} bergantung pada fase yang tidak ada: {need}")

    cycle = _find_cycle({str(p.get("id")): [str(n) for n in (p.get("needs") or [])]
                         for p in phases if isinstance(p, dict) and p.get("id")})
    if cycle:
        errors.append("siklus dependensi fase: " + " -> ".join(cycle))

    for bead in ordered:
        step = steps.get(bead)
        if not isinstance(step, dict):
            errors.append(f"bead {bead} tanpa entri steps")
            continue
        for key in step:
            if key not in STEP:
                errors.append(f"kunci tak dikenal di steps.{bead}: {key}")
        order = str(step.get("order") or "")
        if not order:
            errors.append(f"steps.{bead} tanpa order")
        elif not os.path.exists(os.path.join(root, order)):
            errors.append(f"order template tidak ada: {order}")
        acceptance = str(step.get("acceptance") or "")
        if not acceptance:
            errors.append(f"bead {bead} tanpa acceptance")
        elif " " not in acceptance and not os.path.exists(os.path.join(root, acceptance)):
            errors.append(f"acceptance tidak ditemukan: {acceptance}")
        if step.get("needs"):
            for need in step["needs"]:
                if str(need) not in seen_beads:
                    errors.append(f"steps.{bead} bergantung pada bead yang tidak ada: {need}")

    steps_cycle = _find_cycle({bead: [str(n) for n in (steps.get(bead, {}).get("needs") or [])]
                               for bead in ordered})
    if steps_cycle:
        errors.append("siklus dependensi bead: " + " -> ".join(steps_cycle))

    wip = workflow.get("wip", 1)
    worktrees = bool(policy.get("vcs", {}).get("worktree_per_bead"))
    if isinstance(wip, int) and wip > 1 and not worktrees:
        warnings.append(
            f"wip={wip} tapi vcs.worktree_per_bead=false: dua writer di satu checkout "
            "menghasilkan kegagalan yang menyerupai flake")

    for bead in ordered:
        step = steps.get(bead)
        if not isinstance(step, dict):
            continue
        if str(step.get("size") or "").upper() == "L" and not step.get("children") \
                and not step.get("gate"):
            warnings.append(f"bead {bead} size L tanpa dekomposisi dan tanpa gate: "
                            "pecah atau tandai gate: human sebelum dijalankan")

    for bead in ordered:
        if not _tracker_has(policy, bead):
            errors.append(f"bead tidak ada di tracker: {bead}")

    warnings.extend(_agents_md_warnings(root, policy))
    return errors, warnings, ordered


def _tracker_has(policy: dict[str, Any], bead: str) -> bool:
    template = str(policy.get("tracker", {}).get("show") or "")
    if not template:
        return True
    command = shlex.split(template.replace("{id}", bead))
    try:
        proc = subprocess.run(command, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=20, check=False)
    except (OSError, subprocess.SubprocessError):
        return False
    return proc.returncode == 0


def _agents_md_warnings(root: str, policy: dict[str, Any]) -> list[str]:
    path = os.path.join(root, "AGENTS.md")
    if not os.path.exists(path) or policy.get("vcs", {}).get("commit_by") != "orc":
        return []
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read().lower()
    except OSError:
        return []
    if "orc tidak boleh commit" in text or "orc tidak boleh commit/push" in text:
        return ["policy bilang commit_by=orc tapi AGENTS.md melarang Orc commit: "
                "periksa policy sebelum run"]
    return []


def _find_cycle(graph: dict[str, list[str]]) -> list[str]:
    state: dict[str, int] = {}
    stack: list[str] = []

    def visit(node: str) -> list[str]:
        if state.get(node) == 1:
            return stack[stack.index(node):] + [node]
        if state.get(node) == 2:
            return []
        state[node] = 1
        stack.append(node)
        for neighbour in graph.get(node, []):
            if neighbour in graph:
                found = visit(neighbour)
                if found:
                    return found
        stack.pop()
        state[node] = 2
        return []

    for node in graph:
        found = visit(node)
        if found:
            return found
    return []
