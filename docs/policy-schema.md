# Policy Schema

## Purpose

Reference for every key in `.orcflow/policy.yaml` and `.orcflow/local.yaml`, including types, defaults, deny-all behavior, and precedence.

## Contract / Invariants

- **Deny-all default**: When `.orcflow/policy.yaml` is absent, `policy.load()` returns `DEFAULTS` where `tracker.kind`, `vcs.kind`, `vcs.commit_by`, `vcs.push_by`, and `authority.close` are `"none"`, and `authority.autonomy` and `authority.allow_push` are `false`.
- **Local allowlist**: `.orcflow/local.yaml` may only set `LOCAL_ALLOWED = {"placement", "wait", "log", "paths"}`. Setting any other key (e.g., `authority` or `gates`) raises `PolicyError`.
- **Precedence**: CLI flags > environment variables > `local.yaml` > `policy.yaml` > `DEFAULTS` (deny-all).
- **Autonomy guard**: `--allow-close` is rejected unless `authority.autonomy` is `true` in the committed policy.

## Schema & Defaults

| Key | Type | Default | Interaction |
|---|---|---|---|
| `version` | `int` | `1` | Schema version |
| `project` | `str` | `""` | Project scope/name |
| `paths.mailbox` | `str` | `".agents/mailbox"` | Mailbox root relative to the project (not the bridge) |
| `tracker.kind` | `str` | `"none"` | Tracker adapter (`none`, `sbeads`, or custom) |
| `tracker.{ready,show,claim,close,block,export,db}` | `str` | Unset | Command templates / DB path |
| `vcs.kind` | `str` | `"none"` | VCS adapter (`none`, `git`) |
| `vcs.commit_by` | `str` | `"none"` | Who may commit (`orc`, `none`) |
| `vcs.push_by` | `str` | `"none"` | Who may push (`orc`, `none`) |
| `vcs.worktree_per_bead` | `bool` | `false` | Isolate worktrees per bead |
| `authority.close` | `str` | `"none"` | Who may close beads |
| `authority.autonomy` | `bool` | `false` | Required for `--allow-close` |
| `authority.allow_push` | `bool` | `false` | Must be `true` to permit push |
| `verify.global` | `str` | `""` | Global verification command |
| `verify.per_bead` | `bool` | `true` | Run per-bead verification |
| `wait.kind` | `str` | `"auto"` | Wait adapter (`auto`, `herdr`, `poll`) |
| `wait.path` | `str` | Unset | Custom wait binary/socket path |
| `gates.phases` | `list` | `[]` | Phase gates requiring approval |
| `gates.auto` | `bool` | `false` | Required for `approve --yes` |
| `placement` | `map` | `{}` | Role-to-agent placement map |
| `budgets.{S,M,L}` | `str` | `"15m"`, `"60m"`, `"240m"` | Per-size bead time budgets |
| `budgets.stall` | `str` | `"12m"` | Stall detection threshold |
| `budgets.max_extension` | `int` | `2` | Max budget extensions |

## Minimal Example

```yaml
version: 1
project: demo
tracker:
  kind: sbeads
```

## Full Example

```yaml
version: 1
project: herdr-orc-bridge
tracker:
  kind: sbeads
vcs:
  kind: git
  commit_by: orc
  push_by: none
authority:
  close: orc
  autonomy: false
  allow_push: false
verify:
  global: make test
  per_bead: true
gates:
  phases: [review]
  auto: false
```

## Failure Modes

- **Disallowed key in `local.yaml`**: Raises `PolicyError` naming `LOCAL_ALLOWED`.
- **`--allow-close` with `autonomy: false`**: Rejected by `policy.load()`.

## Verification

```bash
bin/orcflow-test
```

## Source `file:line`

- `bin/lib/orc/flow/policy.py:24-40` — `POLICY_FILE`, `LOCAL_FILE`, `DEFAULTS`
- `bin/lib/orc/flow/policy.py:42-59` — `SCHEMA`, `LOCAL_ALLOWED`
- `bin/lib/orc/flow/policy.py:66-92` — `load()` and `--allow-close` guard

## Related

- [adapters.md](adapters.md)
- [engine.md](engine.md)
