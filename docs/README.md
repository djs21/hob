# Agent Documentation (`docs/`)

Technical reference for AI agents working in `herdr-orc-bridge`.

## Index

| Document | Covers |
|---|---|
| [architecture.md](architecture.md) | Components, message flow, process boundaries |
| [protocol.md](protocol.md) | Mail format, `MAIL` pointer, `BEAD:` matching, `ack`/`archive` |
| [state-layout.md](state-layout.md) | `state/` and `.orcflow/` directories, tracked vs gitignored |
| [scope-and-addressing.md](scope-and-addressing.md) | Project scopes, collision suffixes, agent addressing |
| [policy-schema.md](policy-schema.md) | `.orcflow/policy.yaml` & `local.yaml` keys, defaults, deny-all |
| [adapters.md](adapters.md) | Tracker/VCS/placement/wait adapters and `none` contract |
| [engine.md](engine.md) | `plan_next` vs `apply`, dual clocks, gates, audit |
| [testing.md](testing.md) | 7 test suites, exact counts, `chmod +x` invariant |
| [troubleshooting.md](troubleshooting.md) | `doctor` verdicts, `blocked`/`deal`, exit `3`/`4` |
| [commands.md](commands.md) | CLI index and exit codes `0/1/2/3/4/127` |

## Where to Start by Task

- **Adding a new adapter**: Read [adapters.md](adapters.md) -> [policy-schema.md](policy-schema.md) -> [testing.md](testing.md).
- **Changing policy or gates**: Read [policy-schema.md](policy-schema.md) -> [engine.md](engine.md) -> [troubleshooting.md](troubleshooting.md).
- **Adding a CLI subcommand**: Read [commands.md](commands.md) -> [architecture.md](architecture.md) -> [testing.md](testing.md).
- **Debugging a failed order or doctor check**: Read [troubleshooting.md](troubleshooting.md) -> [protocol.md](protocol.md) -> [scope-and-addressing.md](scope-and-addressing.md).
