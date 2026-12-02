# Commands

## Purpose

Single-page index of all CLIs, subcommands, exit codes, and one-line examples. Use `<cmd> --help` for full flag details.

## Contract / Invariants

- **Public exit codes** (`bin/lib/orc/errors.py:17-22`):
  - `0`: success / `SIAP`
  - `1`: file / write / dispatch error
  - `2`: usage, unresolved identity or Orc, `TIDAK SIAP`
  - `3`: order pending (target busy), pane has no active order, conflict
  - `4`: delivery not verified, agent failed to start
  - `127`: command not found (wrapper scripts)

## CLI Index

| Binary | Key Subcommands | One-Line Example |
|---|---|---|
| `bin/orcmail` | `whoami`, `orc`, `report`, `ask`, `order`, `deal`, `board`, `inbox`, `read`, `ack`, `status`, `idle`, `doctor`, `migrate-state` | `bin/orcmail report "[bead] done" --file r.md` |
| `bin/orcinit` | `orc`, `agent` (`--name`, `--brief`, `--worktree`, `--takeover`, `--dry-run`) | `bin/orcinit agent codex --name reviewer --brief` |
| `bin/orc-notice` | `done`, `ask`, `blocked` (`--print`, `--scope`) | `bin/orc-notice done "make test green"` |
| `bin/herdr-watch` | `--exclude`, `--debounce` | `bin/herdr-watch` |
| `bin/orcflow` | `init`, `plan`, `next`, `run`, `status`, `approve`, `doctor` | `bin/orcflow next --as worker` |

## Minimal Example

```bash
bin/orcmail --help
```

## Full Example

```bash
bin/orcmail doctor && bin/orcflow doctor
bin/orcflow next
bin/orcmail inbox
```

## Failure Modes

- **Running without `--help` or args**: `orcmail` exits `2` (`USAGE`).
- **Missing binary in wrapper**: Exits `127` (`NOT_FOUND`).

## Verification

```bash
test/help-test
```

## Source `file:line`

- `bin/lib/orc/errors.py:17-22` — Exit code constants
- `bin/lib/orc/main.py:19-52` — `orcmail` help & subcommands
- `test/help-test` — Asserts `--help` exits `0` for all 10 CLIs/test runners

## Related

- [architecture.md](architecture.md)
- [troubleshooting.md](troubleshooting.md)
