# Testing

## Purpose

Documents all 7 test suites, exact test counts, `HERDR_*` / `ORCMAIL_*` fixture patterns, and the executable-bit (`chmod +x`) invariant.

## Contract / Invariants

- **Executable bit**: Patching scripts in `bin/*` or `test/*` can strip `+x` (`100755 => 100644`), breaking `make test` with `Permission denied`. Always run `chmod +x` and verify `git diff --summary` shows no mode change.
- **Isolated state**: Always set `ORCMAIL_STATE_DIR` in tests so live `state/` is untouched.
- **No machine paths**: `test/lib-orc-test` asserts no hardcoded machine paths exist in `bin/lib/orc/`.

## Test Suites

| Suite | Runner | Test Count | Scope |
|---|---|---|---|
| `test/herdr-watch-test` | TAP (bash) | 13 | Debounce, blocked/idle notices, `ORCMAIL_SCOPE` |
| `bin/orcmail-test` | TAP (bash) | 33 | `whoami`, `report`/`inbox`/`ack`, `order`, `deal`, `board`, `migrate-state` |
| `bin/orcinit-test` | TAP (bash) | 28 | `orcinit`, `AGENTS.md` contract, `--worktree`, `--takeover` |
| `bin/orc-notice-test` | TAP (bash) | 6 | `MAIL` pointer formatting & target resolution |
| `bin/orcflow-test` | TAP (bash) | 68 | `policy`, `engine`, `gates`, `clock`, `next`, `doctor`, `init` |
| `test/help-test` | TAP (bash) | 10 | `--help` output & exit `0` for all CLIs |
| `test/lib-orc-test` | `unittest` (python3) | 30 | `env`, `scope`, `socket`, `override` |

## Minimal Example

```bash
make test
```

## Full Example

```bash
# Run a single suite
bin/orcflow-test

# Run python unit tests
PYTHONPATH=bin/lib python3 test/lib-orc-test
```

## Failure Modes

- **`Permission denied` on `make test`**: Mode changed from `100755` to `100644` after editing a script. Fix with `chmod +x <file>`.
- **Chaining gates with `;`**: `make test ; git commit` commits even when tests fail. Always use `&&`.

## Verification

```bash
make test
```

## Source `file:line`

- `Makefile:74-95` — All 7 test targets
- `AGENTS.md` — `chmod +x` and `&&` gate rules

## Related

- [troubleshooting.md](troubleshooting.md)
- [commands.md](commands.md)
