# Architecture

## Purpose

`herdr-orc-bridge` connects Herdr terminal panes with an Orc coordinator using a file-based mailbox, pane-status verification, and a policy-driven workflow engine.

## Contract / Invariants

- **Dynamic resolution**: No component caches Herdr pane IDs on disk; every invocation resolves targets dynamically via the Herdr socket or `HERDR_*` overrides.
- **Process boundaries**:
  - `bin/orcmail`: Mailbox CLI (`report`, `ask`, `order`, `deal`, `board`, `inbox`, `read`, `ack`, `status`, `idle`, `doctor`, `migrate-state`).
  - `bin/orcinit`: Pane/agent bootstrapper (`orc`, `agent`, `AGENTS.md` contract block, brief).
  - `bin/orc-notice`: Lightweight single-line `MAIL <path> :: <kind> :: <subject> :: from <pane>` notifier.
  - `bin/herdr-watch`: Background daemon watching Herdr events, debouncing `blocked` and `idle` transitions, and invoking `orc-notice`.
  - `bin/orcflow`: Policy-driven workflow orchestrator (`init`, `plan`, `next`, `run`, `status`, `approve`, `doctor`).
- **Isolation**: `ORCMAIL_STATE_DIR` isolates test/demo runs and disables live workspace auto-detection.

## Components

| Component | Default / Entry | Interaction |
|---|---|---|
| `bin/orcmail` | `bin/lib/orc/main.py` | Reads/writes `state/`; queries `herdr.Herdr` |
| `bin/orcinit` | `bin/lib/orc/init.py` | Starts agents, writes `AGENTS.md` contract & briefs |
| `bin/orc-notice` | `bin/lib/orc/notice.py` | Sends 1-line `MAIL` pointer to resolved Orc pane |
| `bin/herdr-watch` | `bin/herdr-watch` | Subscribes to Herdr events; calls `orc-notice` |
| `bin/orcflow` | `bin/lib/orc/flow/cli.py` | Reads `.orcflow/policy.yaml`; drives `Engine` |

## Minimal Example

```bash
bin/orcmail doctor
bin/orcflow doctor
```

## Full Example

```bash
# 1. Initialize Orc in current workspace
bin/orcinit orc pi

# 2. Check readiness
bin/orcmail doctor && bin/orcflow doctor

# 3. Get next directive
bin/orcflow next
```

## Failure Modes

- **Cached pane IDs**: Pane IDs change across sessions; hardcoding them breaks delivery. Always address by agent name or let `orcmail` resolve dynamically.
- **Daemon not running**: `herdr-watch` must run (e.g. via systemd user unit) for automatic `blocked`/`idle` notices.

## Verification

```bash
make test
```

## Source `file:line`

- `bin/lib/orc/main.py:1` — `orcmail` CLI dispatch
- `bin/lib/orc/scope.py:1-16` — Dynamic resolution, no pane-id cache
- `bin/lib/orc/flow/cli.py:1` — `orcflow` CLI dispatch
- `Makefile:74-95` — Full test suite

## Related

- [protocol.md](protocol.md)
- [state-layout.md](state-layout.md)
- [engine.md](engine.md)
