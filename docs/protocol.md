# Protocol

## Purpose

Defines the file-based mailbox message format, single-line `MAIL` notification pointer, bead matching, and `ack`/`archive` lifecycle.

## Contract / Invariants

- **Pointer-only notification**: `orcmail report` and `orcmail ask` write the full body to a markdown file in `state/inbox/<scope>/` and send only a single-line pointer to Orc:
  `MAIL <abs-path> :: <kind> :: <subject> :: from <pane>`
- **Never copy-paste body**: Message bodies stay in the file; Orc reads the file directly.
- **Bead matching**: Subjects and bodies use `BEAD: <id>` or `[<bead>]` prefixes so `orcflow` and Orc can correlate reports with tracker beads.
- **Ack / Archive**: `orcmail ack <id|path>` moves a message from `inbox` to `archive`.

## Fields & Kinds

| Field / Kind | Default | Interaction |
|---|---|---|
| `from_pane` | Resolved `HERDR_PANE_ID` | Identifies sender pane |
| `from_agent` | Resolved agent name | Stable sender identity |
| `ts` | UTC ISO-8601 (`%Y-%m-%dT%H:%M:%SZ`) | Ordering and age |
| `kind` | `report` / `decision` / `order` | `report` (`orcmail report`), `decision` (`orcmail ask`), `order` (`orcmail order`) |
| `subject` | Required on `report`/`ask` | Scannable 1-line summary |

## Minimal Example

```bash
bin/orcmail report "[docs-agent] P1 selesai" --text "Audit tersimpan."
```

## Full Example

```bash
# Worker reports completion from a file
bin/orcmail report "[docs-agent] P1-P3 selesai" --file docs/.penulis-report.md

# Orc reads and acknowledges
bin/orcmail inbox
bin/orcmail read 20261202_072945-wJ-pE.md
bin/orcmail ack 20261202_072945-wJ-pE.md
```

## Failure Modes

- **Unresolved identity**: Calling `report` without `HERDR_PANE_ID` or `--from` exits `2`.
- **Busy target on `order`**: Sending `order` to a non-idle pane exits `3` (`PENDING`) without overwriting.
- **Unverified delivery**: If target does not transition to `working`, `order` exits `4` (`UNVERIFIED`).

## Verification

```bash
bin/orcmail-test
```

## Source `file:line`

- `bin/lib/orc/state.py:81-84` — UTC timestamp format
- `bin/lib/orc/state.py:105-133` — `write_message` front matter
- `bin/lib/orc/errors.py:17-22` — Exit codes `0, 1, 2, 3, 4, 127`

## Related

- [state-layout.md](state-layout.md)
- [commands.md](commands.md)
