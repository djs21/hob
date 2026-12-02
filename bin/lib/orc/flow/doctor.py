"""`orcflow doctor`: one verdict before a run, so drift is caught early.

Checks the policy, the adapters it names, the required tools on PATH and the
AGENTS.md contract block. The verdict line is stable on purpose:
`ORCFLOW SIAP` (exit 0) or `ORCFLOW TIDAK SIAP: <alasan>` (exit 2).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from typing import Any

from . import policy as policy_mod
from . import tools as tools_mod
from .adapters import tracker as tracker_mod

BLOCK_BEGIN = "<!-- orcflow:begin"
CONTRACT_VERSION = "1"


def check(root: str, policy: dict[str, Any] | None = None) -> tuple[bool, list[str]]:
    problems: list[str] = []
    try:
        effective = policy or policy_mod.load(root)
    except policy_mod.PolicyError as exc:
        return False, [f"policy: {exc}"]
    kind = str(effective.get("tracker", {}).get("kind") or "none")
    if not tracker_mod.available(effective):
        problems.append("policy tracker.kind=none: tidak ada tracker, tidak ada status")
    elif kind != "file" and not effective.get("tracker", {}).get("show"):
        problems.append("policy tracker.show kosong")
    if not effective.get("placement"):
        problems.append("policy placement kosong: tidak ada role untuk dibangunkan")
    for name in tools_mod.names(required_only=True):
        if not _on_path(name):
            problems.append(f"tool wajib tidak ditemukan di PATH: {name}")
    env_state = os.environ.get("ORCMAIL_STATE_DIR", "")
    if env_state:
        expected = policy_mod.mailbox_root(root, effective)
        if os.path.abspath(env_state) != os.path.abspath(expected):
            problems.append(
                f"ORCMAIL_STATE_DIR ({env_state}) berbeda dengan paths.mailbox "
                f"({expected}): penulis dan pembaca surat akan terpisah")
    block_problem = _agents_block(root)
    if block_problem:
        problems.append(block_problem)
    return not problems, problems


def verdict(ok: bool, problems: list[str]) -> str:
    return "ORCFLOW SIAP" if ok else "ORCFLOW TIDAK SIAP: " + "; ".join(problems)


def main(argv: list[str]) -> int:
    root = ""
    for arg in argv:
        if arg in ("-h", "--help"):
            print("Usage: python3 -m orc.flow.doctor <root>\n"
                  "\n"
                  "Periksa policy, adapter, tool wajib di PATH, dan blok kontrak\n"
                  "AGENTS.md. Vonis: ORCFLOW SIAP (exit 0) atau\n"
                  "ORCFLOW TIDAK SIAP: <alasan> (exit 2).")
            return 0
        if not arg.startswith("-"):
            root = arg
    if not root:
        print("doctor: butuh <root>", file=sys.stderr)
        return 2
    ok, problems = check(root)
    print(verdict(ok, problems))
    return 0 if ok else 2


def _on_path(name: str) -> bool:
    if name == "orcflow":
        # The doctor runs inside orcflow itself, so its own binary is by definition
        # available; checking PATH here would fail before the CLI is installed.
        return True
    if name == "orcmail":
        return shutil.which(os.environ.get("ORCMAIL_BIN", "orcmail")) is not None
    return shutil.which(name) is not None


def _agents_block(root: str) -> str:
    path = os.path.join(root, "AGENTS.md")
    if not os.path.exists(path):
        return "AGENTS.md tidak ada: kontrak Orc belum ditulis (jalankan orcinit)"
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except OSError:
        return "AGENTS.md tidak bisa dibaca"
    if BLOCK_BEGIN not in text:
        return "blok kontrak orcflow tidak ada di AGENTS.md (jalankan orcinit)"
    for line in text.splitlines():
        if line.startswith(BLOCK_BEGIN):
            if f"version={CONTRACT_VERSION}" in line:
                return ""
            return "blok kontrak AGENTS.md versinya lebih tua: jalankan orcinit"
    return "blok kontrak AGENTS.md rusak: penanda tidak lengkap"


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main(sys.argv[1:]))
