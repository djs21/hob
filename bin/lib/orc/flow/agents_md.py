"""The AGENTS.md contract block, owned by orcinit and never the prose.

An agent that opens the repo must find the contract without being told: bootstrap
first, the must-use tools, and the prohibitions that apply *in this repo* (taken
from the policy, because sibling repos disagree). Only one marked block is ours;
human prose before and after it is left byte for byte, and a hand edit inside the
block is refused instead of silently overwritten.
"""

from __future__ import annotations

import hashlib
import os
import re
from typing import Any

BEGIN = "<!-- orcflow:begin"
END = "<!-- orcflow:end -->"
VERSION = "1"
BLOCK_RE = re.compile(re.escape(BEGIN) + r"([^>]*)-->(.*?)" + re.escape(END), re.S)
MANUAL_HINTS = ("cara pakai", "how to use", "usage:")


class AgentsError(ValueError):
    pass


def render_block(scope: str, policy: dict[str, Any]) -> str:
    body = _body(scope, policy)
    digest = hashlib.sha256(body.encode()).hexdigest()[:16]
    return (f'{BEGIN} scope={scope} version={VERSION} hash=sha256:{digest} -->\n'
            f"{body}{END}\n")


def apply(root: str, scope: str, policy: dict[str, Any],
          force: bool = False) -> tuple[str, str]:
    """Return (action, note). Raises AgentsError when the file must not change."""
    path = os.path.join(root, "AGENTS.md")
    block = render_block(scope, policy)
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("# AGENTS.md\n\n" + block)
        return "created", "AGENTS.md dibuat dengan blok kontrak"

    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    matches = list(BLOCK_RE.finditer(text))
    if len(matches) > 1:
        raise AgentsError("AGENTS.md punya lebih dari satu blok orcflow: "
                          "kepemilikan ambigu, rapikan manual")
    note = _manual_note(text)
    if not matches:
        separator = "" if text.endswith("\n\n") else ("\n" if text.endswith("\n") else "\n\n")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text + separator + block)
        return "appended", note

    match = matches[0]
    attrs = dict(re.findall(r"(\w+)=(\S+)", match.group(1)))
    current = match.group(2)
    # The block is written as "-->\n" + body, so the captured text starts with
    # that newline; hash the body as it was rendered.
    if current.startswith("\n"):
        current = current[1:]
    expected = hashlib.sha256(current.encode()).hexdigest()[:16]
    recorded = str(attrs.get("hash") or "").split(":", 1)[-1]
    version = str(attrs.get("version") or "")
    if version == VERSION and recorded == expected:
        return "unchanged", note
    if version == VERSION and not force:
        raise AgentsError(
            "blok kontrak AGENTS.md diedit tangan (hash tidak cocok); "
            "pakai --force-agents untuk menimpanya")
    updated = text[:match.start()] + block.strip("\n") + text[match.end():]
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(updated)
    return ("replaced-forced" if force and version == VERSION else "updated",
            "blok kontrak AGENTS.md diperbarui" if not note else note)


def _body(scope: str, policy: dict[str, Any]) -> str:
    from . import tools as tools_mod
    lines = [
        "## Orc contract (generated — do not hand-edit inside this block)",
        "",
        "1. Bootstrap: `orcflow doctor && orcmail doctor`. Selain `SIAP`: berhenti "
        "dan lapor, jangan lanjut.",
        "2. Tugas berikutnya: `orcflow next` — jangan menebak. Worker: "
        "`orcflow next --as worker`.",
        "3. Tool yang wajib dipakai:",
    ]
    for tool in tools_mod.manifest():
        flag = "wajib" if tool["required"] else "opsional"
        lines.append(f"   - `{tool['name']}` ({flag}): {tool['purpose']} "
                     f"— contoh `{tool['example']}`")
    lines.append("4. Larangan untuk repo INI:")
    for rule in prohibitions(policy):
        lines.append(f"   - {rule}")
    lines.append("5. Report: subjek diawali `[<bead>]`, akhiri giliran setelah "
                 "melapor; dilarang menunggu dengan `sleep`.")
    lines.append(f"   Scope: `{scope}` — `export ORCMAIL_SCOPE={scope}`.")
    lines.append("")
    return "\n".join(lines)


def prohibitions(policy: dict[str, Any]) -> list[str]:
    rules: list[str] = []
    authority = dict(policy.get("authority") or {})
    vcs = dict(policy.get("vcs") or {})
    tracker = dict(policy.get("tracker") or {})
    if str(authority.get("close") or "none") != "orcflow":
        rules.append("jangan menutup bead sendiri; hanya pemilik wewenang di "
                     "policy yang menutup (`orcmail ask` bila perlu)")
    if str(vcs.get("commit_by") or "none") != "agent":
        rules.append(f"commit oleh: {vcs.get('commit_by') or 'none'} — "
                     "jangan commit di luar itu")
    if not vcs.get("allow_push"):
        rules.append("jangan push")
    if str(tracker.get("kind") or "none") in ("sbeads", "bd"):
        rules.append("jangan menyentuh berkas database tracker langsung; "
                     "semua mutasi lewat CLI-nya")
    rules.append("jangan menunggu dengan loop `sleep`; akhiri giliran")
    return rules


def _manual_note(text: str) -> str:
    lowered = text.lower()
    if any(hint in lowered for hint in MANUAL_HINTS):
        return ("AGENTS.md sudah punya bagian 'cara pakai' manual di luar blok; "
                "dibiarkan apa adanya")
    return ""
