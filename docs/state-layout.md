# State Layout

## Purpose

Documents the on-disk directory structure for `state/` (mailbox & board) and `.orcflow/` (policy, run state, locks), including what is tracked in git vs gitignored.

## Contract / Invariants

- **Mailbox lives in the project root**: the default is `<project>/.agents/mailbox/`
  (`paths.mailbox`), never the bridge's own `state/`. Agents work in the project;
  the bridge only carries messages.
- **Resolution order** (`state.mailbox_root`): `ORCMAIL_STATE_DIR` → nearest
  `.orcflow/policy.yaml` `paths.mailbox` → `<cwd>/.agents/mailbox` → `<cwd>/state`
  (legacy) → the bridge's state directory.
- **Scoped directories**: when a scope is active, `orcmail` writes to
  `<mailbox>/<kind>/<scope>/` and `<mailbox>/board/<kind>/<scope>/`.
- **Legacy fallback**: `kind_dirs` and `board_dirs` search the scoped directory first, then fall back to the flat `state/<kind>/` directory so older mail is never lost.
- **Git tracking**: Only `state/*/.gitkeep` is tracked; all runtime files under `state/**` are gitignored.

## This repository: state/ is a frozen archive

`state/` predates the `.agents/mailbox` default and is kept **read-only**: 35 old
messages stay there, no new mail is written into it. New mail goes to
`.agents/mailbox/`, which is gitignored. Do not "fix" the old directory by hand;
if someone needs those messages, read them with
`ORCMAIL_STATE_DIR=state bin/orcmail inbox`.

## Directory Map

| Path | Default / Scope | Tracked in Git |
|---|---|---|
| `.agents/mailbox/inbox/<scope>/` | Reports/asks (default `paths.mailbox`) | No |
| `.agents/mailbox/outbox/<scope>/` | Orders | No |
| `.agents/mailbox/archive/<scope>/` | Acked messages | No |
| `.agents/mailbox/brief/<scope>/` | Agent briefs | No |
| `.agents/mailbox/board/{active,archive}/<scope>/` | Board rows | No |
| `state/inbox/…` | Legacy layout, still read | No (`.gitkeep` only) |
| `.orcflow/policy.yaml` | Committed repo policy | Yes |
| `.orcflow/local.yaml` | Local overrides (`LOCAL_ALLOWED`) | Optional / local |
| `.orcflow/run-<scope>.json` | `orcflow` run state (cursor, attempt, approval) | Runtime |
| `.orcflow/<scope>.sink` | Socket path for `orcflow run` events | Runtime |
| `.orcflow/<scope>.lock` | One orchestrator per scope | Runtime |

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
