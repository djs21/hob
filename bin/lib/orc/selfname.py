"""Give a pane its role name from inside that pane.

`orcinit` can exec the agent into the caller's own pane so the pane itself
becomes the Orc. After the exec, orcinit no longer exists, so this helper runs
detached beforehand: it waits for Herdr to see the agent, renames it to the role
name, and optionally sends the one-line brief pointer.
"""

from __future__ import annotations

import sys
import time

from . import herdr as herdr_mod


def main(argv: list[str]) -> int:
    pane = ""
    name = ""
    brief = ""
    timeout = 25.0
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg in ("-h", "--help"):
            print("Usage: python3 -m orc.selfname --pane <id> --name <agent> "
                  "[--brief <path>] [--timeout SECONDS]\n"
                  "\n"
                  "Menunggu agen muncul di pane lalu menamainya. Dijalankan latar oleh\n"
                  "`orcinit` sebelum exec, karena exec menghapus proses orcinit.")
            return 0
        if arg == "--pane" and index + 1 < len(argv):
            pane = argv[index + 1]
            index += 2
            continue
        if arg == "--name" and index + 1 < len(argv):
            name = argv[index + 1]
            index += 2
            continue
        if arg == "--brief" and index + 1 < len(argv):
            brief = argv[index + 1]
            index += 2
            continue
        if arg == "--timeout" and index + 1 < len(argv):
            timeout = float(argv[index + 1])
            index += 2
            continue
        index += 1
    if not pane or not name:
        print("selfname: --pane dan --name wajib", file=sys.stderr)
        return 2

    client = herdr_mod.Herdr()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        info = client.agent_get(pane)
        if info is not None:
            try:
                client.agent_rename(pane, name)
            except Exception:  # noqa: BLE001 - detached helper must not crash loudly
                pass
            if client.agent_get(name) is not None:
                if brief:
                    try:
                        client.agent_prompt(pane, f"BRIEF {brief} :: baca dan ikuti")
                    except Exception:  # noqa: BLE001
                        pass
                return 0
        time.sleep(0.5)
    return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main(sys.argv[1:]))
