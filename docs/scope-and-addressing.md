# Scope and Addressing

## Purpose

Explains how project scopes are derived, how directory basename collisions are resolved, and how agents are addressed without caching pane IDs.

## Contract / Invariants

- **Scope = project slug**: Lowercase alphanumeric slug, collapsed `-`, trimmed, max `SLUG_LIMIT = 40` characters.
- **Precedence**: `--scope` / `ORCMAIL_SCOPE` -> calling pane's workspace label -> `""` (legacy flat layout).
- **Isolated runs**: Setting `ORCMAIL_STATE_DIR` disables workspace auto-detection.
- **Collision rule**: If two workspaces share the same project basename (e.g., `api`), `scope_for_project` appends a suffix (e.g., `api-b`).
- **Agent naming**: `orc-<scope>` for Orc, `<name>-<scope>` for workers. Pane IDs remain valid aliases.

## Addressing Table

| Symbol / Env | Default | Interaction |
|---|---|---|
| `SLUG_LIMIT` | `40` | Max length of `slugify()` output |
| `ORCMAIL_SCOPE` | Unset | Overrides workspace label auto-detection |
| `ORCMAIL_STATE_DIR` | Unset | Isolates state dir & disables auto-scope |
| `target.resolve()` | `(pane_id, name)` | Resolves agent name first, then pane ID |

## Minimal Example

```bash
bin/orcmail orc --scope herdr-orc-bridge
```

## Full Example

```bash
# Address worker by stable agent name
bin/orcmail order penulis-herdr-orc-bridge --file order.md
bin/orcmail board set penulis-herdr-orc-bridge --text "BEAD: docs-agent"
```

## Failure Modes

- **Unknown target**: `target.resolve` exits `2` (`USAGE`) and lists named agent candidates.
- **Ambiguous Orc**: Multiple `pi` candidates without `orc-<scope>` or `orc` exits `2` and prints candidates.

## Verification

```bash
PYTHONPATH=bin/lib python3 test/lib-orc-test
```

## Source `file:line`

- `bin/lib/orc/scope.py:25-31` — `SLUG_LIMIT = 40`, `slugify`
- `bin/lib/orc/scope.py:100-115` — `resolve_scope`
- `bin/lib/orc/scope.py:124-150` — `scope_for_project`, `agent_name_for`
- `bin/lib/orc/target.py:16-53` — `resolve`, `canonical_name`

## Related

- [state-layout.md](state-layout.md)
- [architecture.md](architecture.md)
