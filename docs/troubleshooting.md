# Troubleshooting

## Purpose

Diagnoses `ORCMAIL TIDAK SIAP` / `ORCFLOW TIDAK SIAP` verdicts, `blocked`/`deal` races, `order` exit `3`/`4`, and orchestrator lock/contract issues.

## Contract / Invariants

- **Bootstrap gate**: If `orcmail doctor` or `orcflow doctor` does not output `SIAP` (exit `0`), stop immediately and report.
- **No `deal` race**: `orcmail deal` re-verifies that the target pane is `blocked` before sending the keystroke; if not `blocked`, it exits `2`.

## Common Verdicts & Errors

| Symptom | Exit Code | Cause & Fix |
|---|---|---|
| `ORCMAIL TIDAK SIAP: ...` | `2` | Missing `HERDR_PANE_ID`, missing `herdr` binary/socket, or unresolvable Orc |
| `ORCFLOW TIDAK SIAP` (`tracker.kind=none`) | `2` | Policy missing or `tracker.kind=none`; run `orcflow init --detect` |
| `ORCFLOW TIDAK SIAP` (`AGENTS.md` block) | `2` | Missing or outdated `<!-- orcflow:begin` block; run `orcinit` |
| `ORCFLOW TIDAK SIAP` (`placement` empty) | `2` | Empty `placement` map in `.orcflow/policy.yaml` |
| `order` exits `3` (`PENDING`) | `3` | Target pane is busy (`working`/`blocked`); wait for `idle` |
| `order` exits `4` (`UNVERIFIED`) | `4` | Target did not transition to `working` after delivery |

## Minimal Example

```bash
bin/orcmail doctor
bin/orcflow doctor
```

## Full Example

```bash
# Check daemon and watcher status
make status

# Answer a blocked permission dialog
bin/orcmail deal <pane> 3
```

## Failure Modes

- **Repeated permission dialogs**: Always choose option `3` (persist) for narrow command prefixes instead of `1` (yes once).
- **Hand-edited `AGENTS.md` contract block**: `orcinit` rejects manual edits inside `<!-- orcflow:begin ... -->` unless `--force-agents` is passed.

## Verification

```bash
bin/orcmail doctor && bin/orcflow doctor
```

## Source `file:line`

- `bin/lib/orc/doctor.py:23-80` — `orcmail doctor`
- `bin/lib/orc/flow/doctor.py:24-50` — `orcflow doctor`
- `bin/lib/orc/errors.py:17-22` — Exit codes

## Related

- [commands.md](commands.md)
- [testing.md](testing.md)
