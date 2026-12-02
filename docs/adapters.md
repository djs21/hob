# Adapters

## Purpose

Describes the pluggable adapter interfaces in `orcflow` (tracker, transport, placement, VCS, wait), the `none` contract, and command templates.

## Contract / Invariants

- **`none` contract**: When an adapter's `kind` is `"none"`, it performs no external mutations and `orcflow doctor` flags `tracker.kind=none` as `ORCFLOW TIDAK SIAP`.
- **Command templates**: Custom tracker commands in `policy.yaml` (`ready`, `show`, `claim`, `close`, `block`, `export`) are executed with bead/agent placeholders.
- **Wait adapter**: `wait.kind` defaults to `"auto"`.

## Adapter Surface

| Adapter | Policy Section | Default `kind` | Interaction |
|---|---|---|---|
| Tracker | `tracker` | `"none"` | Lists ready beads, claims, closes, exports |
| VCS | `vcs` | `"none"` | Enforces `commit_by`, `push_by`, `worktree_per_bead` |
| Placement | `placement` | `{}` | Maps bead roles to Herdr agent names |
| Wait | `wait` | `"auto"` | Waits for pane/agent state transitions |

## Minimal Example

```yaml
tracker:
  kind: sbeads
```

## Full Example

```yaml
tracker:
  kind: custom
  ready: "my-tracker ready --json"
  show: "my-tracker show {id} --json"
  claim: "my-tracker claim {id} --agent {agent}"
  close: "my-tracker close {id}"
```

## Failure Modes

- **Empty `placement`**: `orcflow doctor` reports `ORCFLOW TIDAK SIAP` when `placement` is empty.
- **`tracker.kind=none`**: `orcflow doctor` rejects `none` tracker.

## Verification

```bash
bin/orcflow doctor
bin/orcflow-test
```

## Source `file:line`

- `bin/lib/orc/flow/policy.py:30-35` — Default adapter configs
- `bin/lib/orc/flow/doctor.py:24-45` — Doctor checks for tracker and placement
- `bin/lib/orc/flow/wait.py:1` — Wait adapter

## Related

- [policy-schema.md](policy-schema.md)
- [engine.md](engine.md)
