"""The Herdr client.

Two transports, one surface:

  * the CLI (`herdr <group> <command> ...`), which is what most commands need;
  * the socket API (newline-delimited JSON), used when a call has no CLI verb
    or when a caller wants one connection for several requests.

Machine paths are never baked in: the binary comes from ``HERDR_BIN_PATH`` then
``PATH``, the socket from ``HERDR_SOCKET_PATH`` then ``$XDG_CONFIG_HOME`` then
``~/.config``. An earlier split brain between orcmail and herdr-watch on the
socket default is why this lives in one place now.

Every CLI call honours an environment override (``HERDR_*_CMD``) that replaces
the invocation with ``bash -c``. The TAP suites use those to stay offline, so
the argument convention must match the bash implementation exactly:
``bash -c "$CMD" "_" arg...`` puts the first argument in ``$1``.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
from typing import Any, Iterable

from .errors import HerdrError, HerdrUnavailable

DEFAULT_TIMEOUT = 8.0


def resolve_bin() -> str | None:
    """Absolute path of the herdr binary, or None when it is not available."""
    explicit = os.environ.get("HERDR_BIN_PATH", "").strip()
    if explicit:
        # Return it even when absent: callers show the path and decide with
        # _available(), which keeps "not found" diagnostics actionable.
        return explicit
    return shutil.which("herdr")


def resolve_socket() -> str:
    """Socket path, following the same precedence the watcher uses."""
    explicit = os.environ.get("HERDR_SOCKET_PATH", "").strip()
    if explicit:
        return explicit
    config_home = os.environ.get("XDG_CONFIG_HOME") or os.path.join(
        os.path.expanduser("~"), ".config"
    )
    return os.path.join(config_home, "herdr", "herdr.sock")


def _parse_json(raw: str) -> Any:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


class Herdr:
    """Thin client over the herdr CLI and socket API."""

    def __init__(self, binary: str | None = None, socket_path: str | None = None,
                 timeout: float = DEFAULT_TIMEOUT) -> None:
        self.binary = binary if binary is not None else resolve_bin()
        self.socket_path = socket_path or resolve_socket()
        self.timeout = timeout

    # -- plumbing ---------------------------------------------------------

    def _available(self) -> bool:
        return bool(self.binary) and os.path.exists(self.binary)

    def _run(self, argv: list[str], allow_error: bool = True) -> str:
        if not self._available():
            raise HerdrUnavailable("biner herdr tidak ditemukan di PATH")
        try:
            proc = subprocess.run(argv, capture_output=True, text=True,
                                  timeout=self.timeout * 4, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise HerdrUnavailable(f"herdr gagal dijalankan: {exc}") from exc
        if proc.returncode != 0:
            # Herdr writes its JSON errors to stderr, so a failed call is data a
            # caller may inspect, not automatically an exception.
            blob = (proc.stdout or "").strip() or (proc.stderr or "").strip()
            if allow_error and blob:
                return blob
            raise HerdrError(blob or f"herdr {' '.join(argv[1:])} exit {proc.returncode}",
                             code=1)
        return proc.stdout

    def _override(self, env_name: str) -> str | None:
        value = os.environ.get(env_name, "").strip()
        return value or None

    def _exec(self, env_name: str, cli_args: list[str], override_args: list[str],
              zero_is_first: bool = False, allow_error: bool = True) -> str:
        """Run the CLI call, or its ``HERDR_*_CMD`` override.

        ``zero_is_first`` matches the bash convention ``bash -c "$CMD" "$@"``
        (used for agent start/rename/workspace create); otherwise ``$0`` is the
        placeholder ``_`` and the arguments land in ``$1`` onwards.
        """
        override = self._override(env_name)
        if override:
            argv = ["bash", "-c", override]
            argv += override_args if zero_is_first else ["_", *override_args]
            return self._run(argv, allow_error=allow_error)
        if not self._available():
            raise HerdrUnavailable("biner herdr tidak ditemukan di PATH")
        return self._run([self.binary, *cli_args], allow_error=allow_error)

    def call(self, method: str, params: dict[str, Any],
             request_id: str | None = None) -> dict[str, Any]:
        """One JSON-RPC request over the socket; returns the ``result`` object."""
        payload = json.dumps({
            "id": request_id or f"orc:{time.time_ns()}",
            "method": method,
            "params": params,
        }) + "\n"
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        try:
            sock.connect(self.socket_path)
            sock.sendall(payload.encode())
            buf = b""
            while b"\n" not in buf:
                chunk = sock.recv(65536)
                if not chunk:
                    break
                buf += chunk
        except OSError as exc:
            raise HerdrUnavailable(
                f"socket herdr tidak dapat dipakai ({self.socket_path}): {exc}"
            ) from exc
        finally:
            sock.close()
        data = _parse_json(buf.decode(errors="replace").strip())
        if not isinstance(data, dict):
            raise HerdrError(f"balasan socket bukan JSON: {buf[:200]!r}")
        if "error" in data:
            raise HerdrError(f"herdr {method}: {data['error']}")
        return data.get("result") or {}

    # -- pane / agent -----------------------------------------------------

    def pane_list(self) -> list[dict[str, Any]]:
        raw = self._exec("HERDR_PANE_LIST_CMD", ["pane", "list"], [])
        data = _parse_json(raw)
        if isinstance(data, dict):
            if "error" in data:
                return []
            return list(((data.get("result") or {}).get("panes") or []))
        return list(data or []) if isinstance(data, list) else []

    def agent_get(self, target: str) -> dict[str, Any] | None:
        """Agent object, or None when herdr answers with an error."""
        raw = self._exec("HERDR_AGENT_GET_CMD", ["agent", "get", target], [target])
        data = _parse_json(raw)
        if not isinstance(data, dict) or "error" in data:
            return None
        return (data.get("result") or {}).get("agent") or {}

    def agent_prompt(self, target: str, text: str) -> dict[str, Any] | None:
        raw = self._exec("HERDR_AGENT_PROMPT_CMD",
                         ["agent", "prompt", target, text], [target, text])
        data = _parse_json(raw)
        if isinstance(data, dict) and "error" in data:
            raise HerdrError(f"prompt ke {target} ditolak: {data['error']}")
        return data

    def agent_start(self, name: str, kind: str, pane: str,
                    extra: Iterable[str] = ()) -> dict[str, Any] | None:
        args = [name, "--kind", kind, "--pane", pane]
        extra = list(extra)
        if extra:
            args += ["--", *extra]
        raw = self._exec("HERDR_AGENT_START_CMD", ["agent", "start", *args],
                         args, zero_is_first=True)
        data = _parse_json(raw)
        if isinstance(data, dict) and "error" in data:
            raise HerdrError(f"agent start ditolak: {data['error']}")
        return data

    def agent_rename(self, target: str, name: str) -> dict[str, Any] | None:
        args = [target, name]
        raw = self._exec("HERDR_AGENT_RENAME_CMD", ["agent", "rename", *args],
                         args, zero_is_first=True)
        data = _parse_json(raw)
        if isinstance(data, dict) and "error" in data:
            raise HerdrError(f"agent rename ditolak: {data['error']}")
        return data

    def send_keys(self, target: str, *keys: str) -> dict[str, Any] | None:
        args = [target, *keys]
        raw = self._exec("HERDR_SEND_KEYS_CMD", ["agent", "send-keys", *args],
                         args)
        return _parse_json(raw)

    def send_esc(self, target: str) -> dict[str, Any] | None:
        raw = self._exec("HERDR_SEND_ESC_CMD", ["agent", "send-keys", target, "esc"],
                         [target])
        return _parse_json(raw)

    def pane_statuses(self) -> list[dict[str, Any]]:
        """Pane list from the API, or from the HERDR_STATUS_CMD fixture (no args).

        The bash implementation overloaded HERDR_STATUS_CMD: with an argument it
        returns one pane's status text, without arguments it returns the pane
        list JSON. The suites depend on both, so keep the same convention.
        """
        override = self._override("HERDR_STATUS_CMD")
        if override:
            raw = self._run(["bash", "-c", override])
            data = _parse_json(raw)
            if isinstance(data, dict):
                return list(((data.get("result") or {}).get("panes") or []))
            return list(data or []) if isinstance(data, list) else []
        return self.pane_list()

    def agent_status(self, target: str) -> str:
        """Structured status from the API; screen text is never the source."""
        override = self._override("HERDR_STATUS_CMD")
        if override:
            return self._run(["bash", "-c", override, "_", target]).strip()
        info = self.agent_get(target) or {}
        return str(info.get("agent_status") or "").strip()

    # -- workspace / worktree --------------------------------------------

    def workspace_list(self) -> list[dict[str, Any]]:
        raw = self._exec("HERDR_WORKSPACE_LIST_CMD", ["workspace", "list"], [])
        data = _parse_json(raw)
        if not isinstance(data, dict) or "error" in data:
            return []
        return list(((data.get("result") or {}).get("workspaces") or []))

    def workspace_get(self, workspace_id: str) -> dict[str, Any] | None:
        raw = self._exec("HERDR_WORKSPACE_GET_CMD",
                         ["workspace", "get", workspace_id], [workspace_id])
        data = _parse_json(raw)
        if not isinstance(data, dict) or "error" in data:
            return None
        return (data.get("result") or {}).get("workspace") or {}

    def workspace_create(self, cwd: str, label: str) -> dict[str, Any] | None:
        args = ["--cwd", cwd, "--label", label]
        raw = self._exec("HERDR_WORKSPACE_CREATE_CMD",
                         ["workspace", "create", *args], args, zero_is_first=True)
        return _parse_json(raw)

    def worktree_list(self, workspace_id: str) -> list[dict[str, Any]]:
        raw = self._exec("HERDR_WORKTREE_LIST_CMD",
                         ["worktree", "list", "--workspace", workspace_id],
                         [workspace_id])
        data = _parse_json(raw)
        if not isinstance(data, dict) or "error" in data:
            return []
        return list(((data.get("result") or {}).get("worktrees") or []))

    def worktree_create(self, branch: str, cwd: str, label: str = "") -> dict[str, Any] | None:
        args = ["--branch", branch, "--cwd", cwd, "--no-focus"]
        if label:
            args += ["--label", label]
        raw = self._exec("HERDR_WORKTREE_CREATE_CMD", ["worktree", "create", *args],
                         args, zero_is_first=True)
        return _parse_json(raw)

    def worktree_open(self, branch: str, cwd: str) -> dict[str, Any] | None:
        args = ["--branch", branch, "--cwd", cwd, "--no-focus"]
        raw = self._exec("HERDR_WORKTREE_OPEN_CMD", ["worktree", "open", *args],
                         args, zero_is_first=True)
        return _parse_json(raw)

    def pane_run(self, pane: str, command: str) -> dict[str, Any] | None:
        raw = self._exec("HERDR_PANE_RUN_CMD", ["pane", "run", pane, command],
                         [pane, command])
        data = _parse_json(raw)
        if isinstance(data, dict) and "error" in data:
            raise HerdrError(f"pane run ditolak: {data['error']}")
        return data

    def available(self) -> bool:
        """True when a call can reasonably succeed (override, or bin+socket)."""
        if any(self._override(name) for name in
               ("HERDR_PANE_LIST_CMD", "HERDR_STATUS_CMD")):
            return True
        return self._available() and os.path.exists(self.socket_path)

    def pane_close(self, pane: str) -> dict[str, Any] | None:
        raw = self._exec("HERDR_PANE_CLOSE_CMD", ["pane", "close", pane], [pane])
        return _parse_json(raw)

    def pane_split(self, pane: str, cwd: str) -> str:
        args = ["--pane", pane, "--direction", "right", "--cwd", cwd, "--no-focus"]
        raw = self._exec("HERDR_PANE_SPLIT_CMD", ["pane", "split", *args],
                         [pane, cwd])
        data = _parse_json(raw)
        if not isinstance(data, dict) or "error" in data:
            return ""
        return str(((data.get("result") or {}).get("pane") or {}).get("pane_id") or "")

    # -- diagnostics ------------------------------------------------------

    def selftest(self) -> int:
        print(f"herdr binary : {self.binary or '(tidak ditemukan)'}")
        print(f"herdr socket : {self.socket_path} "
              f"({'ada' if os.path.exists(self.socket_path) else 'tidak ada'})")
        if not self._available():
            print("SELFTEST GAGAL: herdr tidak ada di PATH dan HERDR_BIN_PATH kosong")
            return 1
        if os.path.exists(self.socket_path):
            try:
                self.call("ping", {})
                print("ping socket  : ok")
            except HerdrError as exc:
                print(f"ping socket  : {exc}")
        print("SELFTEST OK")
        return 0


def main(argv: list[str]) -> int:
    if "-h" in argv or "--help" in argv:
        print("Usage: python3 -m orc.herdr [--selftest]\n"
              "\n"
              "Memeriksa resolusi biner/socket Herdr tanpa memodifikasi apa pun.\n"
              "  --selftest   cetak biner, socket, dan hasil ping; exit 1 bila biner hilang\n"
              "\n"
              "Dipakai oleh tes dan oleh bin/orcmail doctor sebagai lapisan dasar.")
        return 0
    return Herdr().selftest()


if __name__ == "__main__":  # pragma: no cover - exercised via subprocess
    sys.exit(main(sys.argv[1:]))
