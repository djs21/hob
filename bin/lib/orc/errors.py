"""Exit codes and the one exception type the CLIs translate.

The numbers are a public contract: scripts and agents branch on them, and the
TAP suites assert them. Never renumber without changing the docs and tests in
the same commit.

  0  success (notification verified, verdict ready)
  1  file / write / dispatch error
  2  usage, unresolved identity or Orc, ORCMAIL TIDAK SIAP
  3  order pending (target busy), pane has no active order, conflict
  4  delivery not verified, agent failed to start
  127 command not found (wrapper scripts)
"""

from __future__ import annotations

OK = 0
FILE_ERROR = 1
USAGE = 2
PENDING = 3
UNVERIFIED = 4
NOT_FOUND = 127


class BridgeError(Exception):
    """An error with an exit code the CLI can return verbatim."""

    def __init__(self, message: str, code: int = USAGE) -> None:
        super().__init__(message)
        self.code = code

    def __str__(self) -> str:  # pragma: no cover - trivial
        return super().__str__()


class HerdrUnavailable(BridgeError):
    """The herdr binary or its socket cannot be used."""

    def __init__(self, message: str) -> None:
        super().__init__(message, USAGE)


class HerdrError(BridgeError):
    """The Herdr API answered with an error object."""

    def __init__(self, message: str, code: int = FILE_ERROR) -> None:
        super().__init__(message, code)
