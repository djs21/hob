"""Brief: the first thing an agent reads, and it must be executable.

Not prose about the system, but the contract: bootstrap first, one command per
tool that must be used, the prohibitions that apply in *this* repo (from the
policy), and the report format. The agent should be able to work from this file
alone, without searching the repo for how things are done.
"""

from __future__ import annotations

from typing import Any

from . import tools as tools_mod


def render(role: str, scope: str, agent: str, pane: str, project: str,
           policy: dict[str, Any] | None = None) -> str:
    policy = policy or {}
    lines = [
        f"# Brief {role} — scope {scope}",
        "",
        "## Bootstrap (WAJIB, sebelum apa pun)",
        "",
        "```sh",
        "orcflow doctor && orcmail doctor",
        "```",
        "Selain `ORCFLOW SIAP` / `ORCMAIL SIAP`: berhenti dan lapor, jangan lanjut.",
        "",
        f"Peran   : {role} ({agent})",
        f"Scope   : {scope}   (export ORCMAIL_SCOPE={scope})",
        f"Pane    : {pane}",
        f"Proyek  : {project}",
        f"Mailbox : {project}/.agents/mailbox (default paths.mailbox; bukan state/* bridge)",
        "",
        "## Tugas berikutnya",
        "",
        "`orcflow next` — satu direktif. Jangan menebak urutan. Worker memakai "
        "`orcflow next --as worker`.",
        "",
        "## Tool yang wajib dipakai",
        "",
    ]
    for tool in tools_mod.manifest():
        flag = "wajib" if tool["required"] else "opsional"
        lines.append(f"- `{tool['name']}` ({flag}): {tool['purpose']} "
                     f"— contoh `{tool['example']}`")
    lines += [
        "",
        "## Larangan untuk repo ini",
        "",
    ]
    from . import agents_md
    for rule in agents_md.prohibitions(policy):
        lines.append(f"- {rule}")
    lines += [
        "",
        "## Lapor",
        "",
        "- Subjek diawali `[<bead>]`, hasil panjang ke berkas, lalu akhiri giliran.",
        "- Butuh keputusan: `orcmail ask \"<subjek>\" --text \"<rincian>\"`.",
        "- Kalau harus berhenti: `orcmail ask \"BLOCKED: <alasan>\"` lalu diam, "
        "jangan menunggu dengan `sleep`.",
        "",
    ]
    return "\n".join(lines)
