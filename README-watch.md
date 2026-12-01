# herdr-watch — how the Orc learns without asking

The Orc cannot poll forever and agents cannot be trusted to remember to report.
herdr already tracks every pane's agent state, so the watcher subscribes to it
and wakes the Orc only on the transitions that need a human-shaped decision.

Companion tool: `orc-notice` (agent → Orc, one line, self-reported).
This document covers the other direction: herdr-observed state.

## What it does

```
herdr socket ── pane.agent_status_changed ──> herdr-watch ──> orc-notice ──> Orc pane
                    (one connection per pane)      (blocked/done/idle)     (one line)
```

It runs forever as a systemd user unit and writes one log line per transition to
stderr (journal). It does not read scrollback for anything except the blocked
reason, and it never sends an instruction to a pane.

## Why a blocked notice carries the command

`blocked` means the agent is sitting on an approval or question dialog, so the
agent itself cannot report anything — it is not running. A notice that says only
"went blocked" forces the Orc to open the pane to find out what is being asked.
So on `blocked` the watcher reads the pane once and emits:

```
BLOCKED wG:p2K (agy) :: podman rm -f p3-c4 >/dev/null 2>&1 || true ; podman run -d
  --name p3-c4 --network=none --systemd=always --cgroup-manager=cgroupfs
  localhost/firesoc-systemd:local /sbin/init ; sleep 1... | opts: 1=yes 2=yes-conv 3=yes-persist 4=no
```

The options are translated from the dialog's own wording, so the Orc can answer
with `herdr agent send-keys <pane> <n> enter` without reading anything. The
notice is collapsed to a single line because `herdr agent prompt` submits on
Enter: a multi-line notice would submit its own first line.

If the pane cannot be read, the notice still fires and says
`reason unavailable (capture failed: ...)` — a blocked pane that reports nothing
is the exact failure this tool exists to remove.

## Notify policy

| state | when it notifies | why |
|---|---|---|
| `blocked` | always, including panes already blocked at startup | someone must answer or reassign |
| `done` | once per transition, with the last short line of the pane | the order is finished; the Orc verifies or reassigns |
| `idle` | only when the previous observed state was `working` | a pane that was already idle is not news; repeated idle is noise |

Debounce: identical `(pane, state, reason)` is not repeated within 20 s. State
(last known status per pane, last notify times) is persisted to
`${XDG_STATE_HOME:-~/.local/state}/herdr-watch/state.json` so a restart does not
re-report the whole session.

## Discovery, because pane ids move

`wG:p3` today is `wE:p7` tomorrow, workspaces get renamed, and the Orc itself may
start in a different pane. Nothing is hardcoded:

- Watch set comes from `agent.list` (agent panes only) at startup.
- The Orc is excluded by `$ORC_PANE`, else the agent named `orc`, else the single
  `pi` agent; several `pi` agents and no name means it logs the candidates rather
  than guessing.
- Panes opened later are noticed through the global `pane.agent_detected` and
  `pane.created` subscriptions — no polling, and no restart needed.

## Protocol facts (verified against herdr protocol 22)

- newline-delimited JSON, one object per line, both directions
- request `{"id": "...", "method": "...", "params": {...}}`; reply keyed by `id`
- `pane.agent_status_changed` **requires** `pane_id` in the subscription, and one
  subscription per connection (multiplexing breaks the handshake mid-pipe)
- event payload: `data.agent_status`, with `data.pane_id`, `data.agent`
- `pane.read` requires `source` (`visible` | `recent` | `recent_unwrapped` |
  `detection`) and returns `result.read.text`
- `agent.list` is where `agent_status` lives; `pane.list` has no status field

## Running it

```bash
# foreground, observe only
python3 bin/herdr-watch --print-only

# bounded, one state
python3 bin/herdr-watch --notify blocked --seconds 30

# install as a user unit
install -Dm0644 systemd/herdr-watch.service ~/.config/systemd/user/herdr-watch.service
systemctl --user daemon-reload
systemctl --user enable --now herdr-watch
journalctl --user -u herdr-watch -f
```

Flags: `--notify`, `--print-only`, `--include`, `--exclude`, `--orc-pane`,
`--debounce`, `--reason-lines`, `--seconds`, `--no-state`, `--replay-file`.

## Tests

```bash
test/herdr-watch-test      # TAP, no live herdr needed
```

The suite injects everything: `--replay-file` for events, `HERDR_WATCH_READ_FIXTURE`
for pane text (the fixture is a real captured permission dialog from this
session), and a stub `ORC_NOTICE` that records instead of waking anyone. Nine
assertions cover the blocked notice text and options, idle-after-working,
idle-at-start, debounce, a failing notice not killing the loop, `--exclude`, and
the unreadable-pane fallback.

## What is not proven

- Surviving a real herdr server restart: the reconnect path is exercised by the
  reconnect loop and backoff, but no restart was triggered against the live
  server.
- A pane that becomes blocked while the watcher is down is reported on the next
  start (startup sweep), not while it is down. That is a property of events, not
  a bug, but it means the unit should stay up.
- `done` notices carry the pane's last visible line, which can be a UI footer
  rather than a summary; treat it as a hint, and read the report for substance.

## Scope

Each status event carries a `workspace_id`. The watcher maps that workspace to its
project scope (slug of the workspace label) and passes `ORCMAIL_SCOPE` to
`orc-notice`, so a blocked pane in project `firesoc` wakes `orc-firesoc` instead
of whichever pi pane happened to be the only one. When the scope cannot be
resolved, resolution falls back to the global ladder described above.

The watcher shares `bin/lib/orc` with the other tools: one client, one socket
resolution, one exit-code contract. Its own `--help` lists the exit codes and a
finished example for each mode.

`HERDR_WATCH_WORKSPACE_LABELS` injects a `{"<workspace_id>": "<label>"}` map for
tests; the suite uses it so replay runs stay offline.
