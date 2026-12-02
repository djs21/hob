"""Tool manifest: what exists, why it exists, and whether it is required.

`orcinit` embeds a short form in the brief and `orcflow doctor` fails when a
required tool is missing, so an agent initialised as Orc learns the toolchain from
the system itself instead of from a stale paragraph.
"""

from __future__ import annotations

import json
import sys

TOOLS = [
    {"name": "orcflow", "required": True,
     "purpose": "jadwal, verifikasi acceptance, gerbang, status",
     "example": "orcflow next"},
    {"name": "orcmail", "required": True,
     "purpose": "order, report, ask, deal, inbox",
     "example": 'orcmail report "[bead] hasil" --file laporan.md'},
    {"name": "orcinit", "required": False,
     "purpose": "jadikan pane ini Orc/pekerja dan tulis kontrak AGENTS.md",
     "example": "orcinit orc pig"},
    {"name": "sbeads", "required": False,
     "purpose": "tracker bead (kalau policy memilih sbeads)",
     "example": "sbeads ready"},
    {"name": "herdr", "required": False,
     "purpose": "pane, agen, liveness",
     "example": "herdr agent list"},
]


def manifest() -> list[dict[str, object]]:
    return [dict(tool) for tool in TOOLS]


def names(required_only: bool = False) -> list[str]:
    return [str(tool["name"]) for tool in TOOLS
            if not required_only or tool["required"]]


def main(argv: list[str]) -> int:
    if "-h" in argv or "--help" in argv:
        print("Usage: python3 -m orc.flow.tools [--json]\n"
              "\n"
              "Cetak manifest tool (nama, kegunaan, wajib/opsional, contoh).\n"
              "Dipakai orcinit untuk brief dan orcflow doctor untuk gerbang.")
        return 0
    if "--json" in argv:
        print(json.dumps(manifest(), indent=2))
        return 0
    for tool in TOOLS:
        flag = "wajib" if tool["required"] else "opsional"
        print(f"{tool['name']:<10} {flag:<9} {tool['purpose']}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main(sys.argv[1:]))
