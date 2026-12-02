# orcflow — orchestration control loop over a tracker, a mailbox and a role policy

**Status:** approved design (2026-12-01)
**Depends on:** `orcmail` (transport), `orcinit` (roles), `sbeads`/`bd` (tracker),
Herdr (placement). None of those are hard requirements: each is an adapter.

## Problem

`orcmail` moves mail and `orcinit` creates roles, but nothing owns *progress*.
A human still decides which bead is next, which pane gets it, whether the report
is true, and when a task is dead. That is the missing control loop: workflow is
written down (`AGENTS.md`, the sbeads board) but not executed.

## Goals

1. `orcflow run` drives a workflow to completion without a human in the loop for
   mechanical steps: pick ready bead → place it → wait for a report → verify →
   close (per policy) → next.
2. The engine is generic. sbeads, `bd`, GitHub Issues, git, Herdr and `orcmail`
   are adapters selected by a committed policy, because sibling repos disagree
   (`firegoal-mini` forbids the Orc from committing; `firesql` uses `bd` and
   Dolt; `fireSOC` demands one writer per worktree).
3. **Agent-first.** An agent initialised as Orc must know, without searching,
   that `orcflow`, `orcmail`, `sbeads` and `herdr` exist, must be used, and in
   what order. Bypassing them must not produce a result that passes verification.
4. No external binaries, no polling: standard library only, blocking waits with
   deadlines.
5. Crash-safe: `run` resumes by reconciling with the tracker, the inbox and
   pane liveness, never from memory.

## Non-goals (MVP)

No LangGraph, no web dashboard, no cost accounting, no GitHub Issues adapter, no
multi-repo run, no approval UI, and `orcflow` never pushes or commits.

## Decisions (grilled 2026-12-01)

1. **Done** = every bead named by the workflow is `CLOSED`, none is `BLOCKED` or
   in progress, and the global `verify` command exits 0 after the last close.
2. **One source of truth per level**: status lives in the tracker, structure in
   the workflow file, and `.orcflow/<run-id>.json` holds only what cannot be
   derived (attempt, role holder, message ids, deadlines, cursor, approvals).
   `orcflow` runs the tracker's export at the end; `git commit` stays with the
   role the policy names.
3. **Authority comes from policy**, not from this repo's `AGENTS.md`. Without a
   policy the run is denied: no close, no commit, no push, every phase gated.
4. **One run = one repo = one scope.** Cross-repo coordination stays a job for
   several `orcflow` processes plus the Orc over `orcmail`.
5. **Wait primitive**: an AF_UNIX socket created by `orcflow`; `orcmail` writes
   `MAIL <abs-path>` to it when `ORCMAIL_EVENT_SINK` is set. `select` + timeout
   handles mail arrival and lease expiry with one primitive. `inotify` via
   `ctypes` is a fallback; no `inotifywait`, no `sleep` loops.
6. **Timeout is an alarm, not a punishment.** Two clocks: `stall` (no progress
   evidence for N minutes) and `budget` (hard cap per size S/M/L). Progress is
   judged mechanically (git status/diffstat fingerprint), extensions are bounded.
   Two workers failing on the same bead means the bead is mis-sized: stop and ask
   the Orc to split it. Retrying a mis-sized bead is forbidden.
7. **Resume reconciles**: atomically written run state, tracker claims, inbox
   matched by bead id, and pane liveness (a dead holder is re-dispatched
   immediately, not after a timeout). Matching is by bead id, never pane id.
8. **Gates**: phase gates declared in policy, approved with
   `orcflow approve <run> --phase <p> --by <who> --note <text>`, recorded
   append-only (`revoke` records too). `--yes` is valid only when the policy says
   `gates.auto: true`. Authorisation gates are separate and policy-owned.
   Approval is cooperative, not cryptographically secure.
9. **Validation**: `plan` rejects unknown beads, beads in two phases, dependency
   cycles, missing acceptance, empty phases, missing order templates, missing or
   unknown policy keys, and failing adapter commands. It warns on `L` beads
   without decomposition, `wip > 1` without per-bead worktrees, policy/AGENTS
   contradictions, and acceptance slower than the budget. `plan --json` exists
   for tests.
10. **LangGraph is deferred.** Reconsider only when (a) the control loop exceeds
    ~500 lines and its bugs come from the state machine, (b) an LLM planner runs
    *inside* the loop, (c) time-travel of decisions is needed, or (d) nested
    human interrupts plus fan-out reducers become real. The engine sits behind
    `Engine.step(state, event) -> action` so `--engine langgraph` can be added
    without touching adapters.

## Artifacts

```
.orcflow/policy.yaml        # committed; authority, adapters, gates, budgets
.orcflow/local.yaml         # gitignored; paths/pane names only, cannot widen authority
.orcflow/<run-id>.json      # run state: attempt, deadlines, holder role, approvals
workflow/<scope>.yaml       # phases, beads, order templates, acceptance, size
orders/<bead>.md            # order body (contains "BEAD: <id>")
bin/orcflow                 # init | plan | run | status | next | tools | approve | revoke | doctor
```

## Policy (v1)

```yaml
project: firegoal-mini
tracker:
  kind: bd                  # sbeads | bd | github | file | none
  ready: "bd ready --json"
  show:  "bd show {id} --json"
  claim: "bd update {id} --claim --assignee {agent}"
  close: "bd close {id}"
  export: "bd dolt push"    # or "sbeads export", or none
vcs:   {kind: git, commit_by: worker, push_by: worker, worktree_per_bead: true}
authority: {close: orc, autonomy: false, allow_push: false}
verify: {global: "make test"}
wait: {kind: auto}          # sink | inotify | auto
gates: {phases: [inti, penutup], auto: false}
placement: {python: worker-kalender, review: reviewer-kalender}
budgets: {S: 15m, M: 60m, L: 240m, stall: 12m, max_extension: 2}
```

Precedence: CLI flag > environment > `.orcflow/policy.yaml` > deny-all default.
`local.yaml` may not raise authority. Unknown keys are errors.

## Agent-first contract

The Orchestrator is an agent, so the machine must be discoverable and the
instructions must be executable:

1. `orcinit` writes `state/brief/<scope>/brief-<role>.md` from the policy and
   workflow, and `--brief` sends one pointer line. The brief starts with a
   mandatory bootstrap: `orcflow doctor && orcmail doctor`; anything but
   `SIAP` means stop and report, matching `AGENTS.md` §2.
2. The brief lists the tools that **must** be used, with one line each:
   `orcflow` (schedule, verify, gate), `orcmail` (order/report/ask/deal),
   `sbeads` or `bd` (claim/close), `herdr` (panes). It then lists the
   prohibitions that apply *in this repo*, taken from the policy: no direct
   `.sbeads/*.db` edits, no close when policy keeps it, no commit where the
   policy forbids it, no `sleep` waiting.
3. The agent never guesses the next task: `orcflow next` prints one directive
   (`NEXT bead=… action=dispatch role=… order=… acceptance=…`, `NEXT action=gate`,
   or `NEXT action=done`). `orcflow next --as worker` prints what the worker owes
   (`read inbox`, `work`, `report subject "[<bead>] …"`).
4. `orcflow tools --json` is the manifest: name, purpose, required/optional,
   one example. `orcinit` embeds a short form in the brief; `orcflow doctor`
   fails when a required tool is missing.
5. `orcinit` owns a **managed block in the repo-root `AGENTS.md`** (see below).
6. Bypass cannot pass verification: only `orcflow` records acceptance, only the
   policy owner closes, and a close without an acceptance record is reported by
   `orcflow status --audit`. A worker that closes its own bead gains nothing,
   because the run checks the tracker for a verified record, not gratitude.

## AGENTS.md managed block (owned by `orcinit`)

`orcinit` makes the contract discoverable to *any* agent that opens the repo, not
only to the one it started. It never rewrites human prose: it owns one marked
block and nothing else.

```md
<!-- orcflow:begin scope=kalender version=1 hash=sha256:… -->
## Orc contract (generated — do not hand-edit inside this block)
1. Bootstrap: `orcflow doctor && orcmail doctor`; anything but SIAP: stop, report.
2. Next task: `orcflow next` (never guess). Worker: `orcflow next --as worker`.
3. Must-use tools: orcflow, orcmail, sbeads|bd, herdr — one line each below.
4. Prohibitions for THIS repo: <from policy>.
5. Report: subject `[<bead>] …`; no sleep loops; end the turn after reporting.
<!-- orcflow:end -->
```

Cases, all mechanical and byte-stable (version + hash, no timestamp):

1. **No `AGENTS.md`** → create it with a one-line title and the block.
2. **`AGENTS.md` without a block** → append the block at the end, preserving
   every existing byte ahead of it.
3. **Block present, version and hash match** → no-op (idempotent).
4. **Block present, body hand-edited (hash mismatch)** → refuse, print the diff
   and exit 3; `--force-agents` regenerates and records that it overwrote local
   edits.
5. **Block present at an older version** → replace only the block contents; prose
   before and after is untouched.
6. **Two or more blocks** → error (ambiguous ownership, fix by hand).
7. **Manual "how to use" prose outside the block** → leave it alone, print an
   advisory, and never duplicate the contract: the block is the only generated
   part.
8. Only the repo-root `AGENTS.md` is touched; nested `AGENTS.md` files are
   closer docs under DOX and stay human-owned.

Flags: `--no-agents` (skip), `--force-agents` (regenerate on hash mismatch).
`orcflow doctor` fails when the block is missing or older than the tool's
contract version, so drift is caught before a run, not after.

## Loop

```
lock scope; load or reconcile run state
loop:
  ready = tracker.ready() filtered by workflow beads and phase order
  if no ready and nothing held: final verify -> done (or blocked -> ask Orc)
  for bead in pick(ready, wip - held):
      role = placement.pick(bead.capability)      # no role -> backpressure, stop
      tracker.claim(bead, orcflow)
      sink -> transport.order(role, orders/<bead>.md)   # exit 3/4 = placement, not attempt
  event = wait.select(deadline_in())              # mail, or timeout
  on mail: parse bead id, run acceptance, close per policy, free role
  on timeout: fingerprint check -> extend, or unclaim + re-dispatch
  on holder dead: unclaim + re-dispatch now
  on attempt > max or mis-sized: tracker.block(bead) + orcmail ask Orc + stop
  on phase gate: wait for orcflow approve, recorded append-only
```

## Adapters

| Layer | Interface | MVP implementations |
|---|---|---|
| tracker | `ready/show/claim/close/block/export` (shell templates) | `sbeads`, `file`, `none` |
| vcs | `status_fingerprint`, `worktree_ensure` | `git`, `none` |
| transport | `order(role, path)`, `inbox(bead)`, `ask(text)` | `orcmail`, `file` |
| placement | `pick(capability)`, `alive(role)` | `herdr`, `none` |
| wait | `select(deadline)` | `sink`, `inotify-ctypes` |

## Tests (TAP, before implementation)

1. policy loader: deny-all when missing; unknown key is an error; `local.yaml`
   cannot raise `authority`.
2. `plan`: rejects each failure case in decision 9; `--json` shape is stable.
3. `next`: dispatch directive, gate directive, done directive, worker directive.
4. `run` sequential: fake tracker + fake transport + replay events → one bead
   closed only after acceptance passes; acceptance failure → retry then block.
5. two clocks: fingerprint unchanged → re-dispatch; fingerprint changed →
   extension, bounded; budget exceeded → block + ask, not infinite retry.
6. resume: run state lost mid-run → reconcile from tracker + inbox; dead holder
   → immediate re-dispatch.
7. authority: `close: orc` → run asks instead of closing; `autonomy: false`
   refuses `--allow-close`; export runs, commit never runs.
8. agent-first: brief contains bootstrap, tool list, prohibitions from policy;
   `doctor` fails on a missing required tool; `status --audit` reports a bead
   closed without an acceptance record.
9. AGENTS.md block: create when absent; append when no block; idempotent when
    unchanged; replace in place on version bump; refuse on hash mismatch unless
   `--force-agents`; error on duplicate blocks; nested AGENTS.md untouched.
