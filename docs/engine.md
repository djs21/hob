# Engine

## Purpose

Documents `orcflow`'s execution engine: `plan_next` vs `apply`, action types, when `ask` is emitted, dual clocks (stall/budget), and resume/reconciliation.

## Contract / Invariants

- **Pure planning vs side effects**: `plan_next` computes the next action from current state without mutating tracker or mailbox; `apply` executes it.
- **Dual clocks**:
  - **Budget clock**: Per-bead time budget based on size (`S=15m`, `M=60m`, `L=240m`, `DEFAULT_SIZE = "M"`), extendable up to `max_extension` (`2`).
  - **Stall clock**: Detects stalled beads after `budgets.stall` (`12m`) without progress.
- **Gates**: Phase gates in `gates.phases` block progression until `orcflow approve <phase> --by <name>` is recorded (append-only).

## Actions & Clocks

| Concept | Default | Interaction |
|---|---|---|
| `DEFAULT_SIZE` | `"M"` (`60m`) | Used when bead has no explicit size |
| `UNITS` | `s=1, m=60, h=3600` | `clock.parse_seconds()` |
| `next.directive` | `as_worker=False` | Prints single directive (`dispatch`, `gate`, `done`, or worker report format) |
| `gates.approve` | Requires `--by` | Appends approval record; `--yes` requires `gates.auto=true` |

## Minimal Example

```bash
bin/orcflow next
bin/orcflow next --as worker
```

## Full Example

```bash
bin/orcflow plan --scope herdr-orc-bridge
bin/orcflow approve review --by orc
bin/orcflow status --audit
```

## Failure Modes

- **Approval without `--by`**: `gates.approve` rejects missing `--by`.
- **`--yes` without `gates.auto=true`**: `gates.require_yes` rejects `--yes`.
- **Unrecorded close**: `orcflow status --audit` flags beads closed without an acceptance record.

## Verification

```bash
bin/orcflow-test
```

## Source `file:line`

- `bin/lib/orc/flow/engine.py:21` — `Engine`
- `bin/lib/orc/flow/clock.py:16-27` — `UNITS`, `DEFAULT_SIZE`, `Clock`
- `bin/lib/orc/flow/gates.py:20-55` — `approve`, `revoke`, `approved`, `require_yes`
- `bin/lib/orc/flow/next.py:13` — `directive`

## Related

- [policy-schema.md](policy-schema.md)
- [commands.md](commands.md)
