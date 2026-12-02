# State Layout

## Purpose

Documents the on-disk directory structure for `state/` (mailbox & board) and `.orcflow/` (policy, run state, locks), including what is tracked in git vs gitignored.

## Contract / Invariants

- **Scoped directories**: When a scope is active, `orcmail` writes to `state/<kind>/<scope>/` and `state/board/<kind>/<scope>/`.
- **Legacy fallback**: `kind_dirs` and `board_dirs` search the scoped directory first, then fall back to the flat `state/<kind>/` directory so older mail is never lost.
- **Git tracking**: Only `state/*/.gitkeep` is tracked; all runtime files under `state/**` are gitignored.

## Directory Map

| Path | Default / Scope | Tracked in Git |
|---|---|---|
| `state/inbox/<scope>/` | Runtime reports/asks | No (`.gitkeep` only) |
| `state/outbox/<scope>/` | Runtime orders | No (`.gitkeep` only) |
| `state/archive/<scope>/` | Acked messages | No (`.gitkeep` only) |
| `state/brief/<scope>/` | Agent briefs | No (`.gitkeep` only) |
| `state/board/{active,archive}/<scope>/` | Active/archived board rows | No |
| `.orcflow/policy.yaml` | Committed repo policy | Yes |
| `.orcflow/local.yaml` | Local overrides (`LOCAL_ALLOWED`) | Optional / local |
| `.orcflow/run-<scope>.json` | `orcflow` run state | Runtime |

## Minimal Example

```bash
ORCMAIL_STATE_DIR=/tmp/test-state bin/orcmail inbox --scope demo
```

## Full Example

```bash
# Migrate legacy flat files into scoped directories
bin/orcmail migrate-state
bin/orcmail migrate-state --apply
```

## Failure Modes

- **Accidental commit of runtime state**: `.gitignore` ignores `state/**` while keeping `!state/*/.gitkeep`. Do not force-add runtime `.md` or `.json` files.
- **Direct SQLite edits**: Never touch `.sbeads/*.db` directly; use `sbeads` CLI.

## Verification

```bash
bin/orcmail-test
```

## Source `file:line`

- `bin/lib/orc/state.py:20` — `KINDS = ("inbox", "outbox", "archive", "brief")`
- `bin/lib/orc/state.py:31-58` — `kind_dir`, `kind_dirs`, `board_dir`, `ensure`
- `bin/lib/orc/flow/state.py:16` — `STATE_DIR = ".orcflow"`
- `.gitignore:4-6` — `state/**` ignored, `!state/*/.gitkeep` tracked

## Related

- [scope-and-addressing.md](scope-and-addressing.md)
- [policy-schema.md](policy-schema.md)
