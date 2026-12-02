"""Event sink: one line to a UNIX socket that an orchestrator blocks on.

`orcmail` writes here after a message is durably on disk, so a waiting control
loop does not have to poll the inbox directory (and cannot race a half-written
file). Best effort: a closed or missing sink must never fail the delivery.
"""

from __future__ import annotations

import os
import socket
import sys
import time


def emit(path: str, line: str) -> bool:
    if not path:
        return False
    deadline = time.monotonic() + 2.0
    while True:
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                client.settimeout(1.0)
                client.connect(path)
                client.sendall((line.rstrip("\n") + "\n").encode())
            return True
        except OSError:
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.02)


def main(argv: list[str]) -> int:
    path = ""
    line = ""
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg in ("-h", "--help"):
            print("Usage: python3 -m orc.sink --path <socket> --msg <line>\n"
                  "\n"
                  "Kirim satu baris ke event sink orcflow. Best effort: gagal konek\n"
                  "tidak pernah menggagalkan pengiriman surat.")
            return 0
        if arg == "--path" and index + 1 < len(argv):
            path = argv[index + 1]
            index += 2
            continue
        if arg == "--msg" and index + 1 < len(argv):
            line = argv[index + 1]
            index += 2
            continue
        index += 1
    if not path or not line:
        print("sink: --path dan --msg wajib", file=sys.stderr)
        return 2
    return 0 if emit(path, line) else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main(sys.argv[1:]))
