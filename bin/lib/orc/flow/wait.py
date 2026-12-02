"""Blocking wait with a deadline: mail, timeout, or a closed sink.

No polling and no external binaries. `orcflow` creates the socket and hands its
path to `orcmail` through ORCMAIL_EVENT_SINK; `select` turns "a message arrived"
and "the deadline passed" into one primitive.
"""

from __future__ import annotations

import os
import select
import socket
import sys


class Sink:
    def __init__(self, path: str) -> None:
        self.path = path
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        if os.path.exists(path):
            os.unlink(path)
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.bind(path)
        self.sock.listen(8)

    def wait(self, seconds: float) -> tuple[str, str]:
        ready, _, _ = select.select([self.sock], [], [], max(0.0, seconds))
        if not ready:
            return "timeout", ""
        try:
            connection, _ = self.sock.accept()
        except OSError:
            return "closed", ""
        with connection:
            connection.settimeout(2.0)
            try:
                data = connection.makefile("r", encoding="utf-8").readline()
            except OSError:
                return "closed", ""
        line = data.strip()
        return ("mail", line) if line else ("closed", "")

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass
        try:
            os.unlink(self.path)
        except OSError:
            pass


def main(argv: list[str]) -> int:
    path = ""
    deadline = 30.0
    cleanup = False
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg in ("-h", "--help"):
            print("Usage: python3 -m orc.flow.wait --path <socket> "
                  "[--deadline SECONDS] [--cleanup]\n"
                  "\n"
                  "Buat (atau pakai) event sink lalu blokir dengan select sampai ada\n"
                  "MAIL atau deadline lewat. Cetak 'mail <line>' atau 'timeout'.")
            return 0
        if arg == "--path" and index + 1 < len(argv):
            path = argv[index + 1]
            index += 2
            continue
        if arg == "--deadline" and index + 1 < len(argv):
            deadline = float(argv[index + 1])
            index += 2
            continue
        if arg == "--cleanup":
            cleanup = True
            index += 1
            continue
        index += 1
    if not path:
        print("wait: --path wajib", file=sys.stderr)
        return 2
    sink = Sink(path)
    try:
        kind, line = sink.wait(deadline)
    finally:
        if cleanup:
            sink.close()
    print(f"{kind} {line}".strip())
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main(sys.argv[1:]))
