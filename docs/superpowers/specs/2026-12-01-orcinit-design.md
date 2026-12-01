# orcinit — one-command role initiation and per-project scope isolation

**Status:** approved design (2026-12-01)
**Branch:** feat/orcinit

## Problem

Today a human must do four things by hand before the bridge works in a pane:
start the right agent kind, give it a Herdr-recognisable name, know which
workspace it belongs to, and remember which mailbox directory it writes to.
`orcmail` also keeps one flat mailbox (`state/inbox/*.md`) for every project on
the machine, so two projects share one Orc and one inbox.

## Goals

1. `orcinit <role> <agent-kind> [scope]` turns the current pane into an Orc or a
   worker with one command, in one round trip, printing what it did.
2. Every project gets its own mailbox directory, selected by a stable scope.
3. The rest of the system (`orcmail`, `orc-notice`, `herdr-watch`) resolves the
   Orc *for that scope*, not one global Orc.
4. Existing installations keep working: no scope means the legacy flat layout.

## Non-goals

- No container orchestration. Scope isolation is directory- and agent-name
  based; Herdr workspaces already provide the terminal isolation.
- No pane-ID cache. Scope is re-resolved on every call.

## Scope identity

`scope = slug(basename(project_dir))`, where `project_dir` is the pane's
foreground cwd. Two different projects with the same basename are separated by
appending the parent directory slug (`api-a`, `api-b`). The workspace label is
*set to* the scope on creation so humans see the same name in Herdr, but the
label is not the identity: renaming the workspace does not move the mailbox.

Resolution at runtime (no cache):

```text
explicit --scope / ORCMAIL_SCOPE
  -> pane's workspace_id (herdr pane list)
  -> workspace label (herdr workspace get)
  -> slug
```

## CLI

```text
orcinit <orc|agent> <agent-kind> [scope] [options]
  --name <slug>   explicit role name (suffix -<scope> always appended)
  --bind          do not create/open a workspace; the pane must already be in scope
  --takeover      replace an existing Orc for this scope (old agent is renamed)
  --brief         send the one-line pointer "BRIEF <path> :: baca dan ikuti"
  --dry-run       print the plan, change nothing
```

Naming (agent names are unique per Herdr server):

| role  | default name            | with `--name reviewer` |
|-------|-------------------------|------------------------|
| orc   | `orc-<scope>`           | `orc-<scope>`          |
| agent | `agent-<scope>-<n>`     | `reviewer-<scope>`     |

Role detection is by name: an agent named `orc-<scope>` is that scope's Orc.

## Behaviour

1. Resolve `project_dir` and `scope`.
2. Locate the workspace whose label is `scope`; create it
   (`herdr workspace create --cwd <project_dir> --label <scope>`) when missing
   and `--bind` was not given.
3. Choose the target pane: the current pane when it is in that workspace, else a
   free pane in it, else a pane split from its root pane.
4. Start the agent when the pane is a bare shell (`herdr agent start <name>
   --kind <kind> --pane <pane>`); otherwise rename the existing agent.
5. Enforce one Orc per scope:
   - same pane, same role -> exit 0, "sudah siap" (idempotent);
   - another pane holds `orc-<scope>` -> exit 3 with the holder printed;
   - `--takeover` -> rename the holder to `retired-orc-<scope>-<HHMMSS>`.
6. Write `state/brief/<scope>/brief-<role>.md`; with `--brief`, send one line.
7. Print scope, workspace, pane, agent name, brief path, and the export line for
   agents (`export ORCMAIL_SCOPE=<scope>`).

## State layout

```text
state/inbox/<scope>/*.md
state/outbox/<scope>/*.md
state/archive/<scope>/*.md
state/board/active/<scope>/*.json
state/board/archive/<scope>/*.json
state/brief/<scope>/*.md
```

`.gitkeep` exactly one level below `state/`: `state/{inbox,outbox,archive,board,brief}/.gitkeep`.
Deeper directories are created at runtime and stay ignored.

```gitignore
state/**
!state/*/
!state/*/.gitkeep
```

## Backward compatibility

- Without an explicit or derivable scope, all paths are the legacy flat ones and
  the Orc is resolved exactly as today (34 existing tests must stay green).
- With a scope, `inbox`, `read`, `ack`, `status`, and `board` also search the
  flat directory, so unmigrated mail is never hidden.

## Migration

`orcmail migrate-state [--apply]` (dry-run by default):

- `state/inbox/*.md`, `state/outbox/*.md`, `state/archive/*.md` move to
  `state/<kind>/<scope>/`;
- the scope of a message comes from its front matter: `from_pane` (inbox/archive)
  or `to` (outbox) -> workspace -> label -> slug, falling back to `legacy`;
  `cwd` is *not* used, because a pane can run a command in another project;
- `state/board/active/<pane>.json` moves to `state/board/active/<scope>/`;
- the command is idempotent and prints every move.

`orcinit` warns when flat legacy files are still present.

## Resolver changes

- `orcmail`: global `--scope` (stripped in the entrypoint) plus `ORCMAIL_SCOPE`;
  state directories become scope-aware; `orc` resolution prefers `orc-<scope>`.
- `orc-notice`: `--scope`/`ORCMAIL_SCOPE`; with a scope it targets `orc-<scope>`.
- `herdr-watch`: each status event carries `workspace_id`, so the notice for a
  pane is addressed to `orc-<scope-of-that-workspace>`; without a resolvable
  scope it falls back to today's global resolution.

## Error codes

| code | meaning |
|------|---------|
| 0 | ready (including idempotent re-run) |
| 2 | bad arguments, unsupported kind, pane/scope unresolvable |
| 3 | conflict (Orc held by another pane, pane busy, `--bind` mismatch) |
| 4 | agent failed to start, or the state transition was not observed |

## Tests

TAP, offline through the existing `HERDR_*_CMD` injection points:

1. scope slug from label, including the parent-suffix collision rule;
2. `orcinit --dry-run` prints a plan and writes nothing;
3. `--bind` refuses when the pane's workspace label differs;
4. re-running `orcinit orc` in the same pane exits 0 ("sudah siap");
5. a second Orc for the same scope exits 3 and prints the holder;
6. `--takeover` renames the holder to `retired-orc-<scope>-*`;
7. `--name reviewer` produces `reviewer-<scope>`;
8. the brief file is written, and `--brief` sends exactly one pointer line;
9. `migrate-state` dry-run moves nothing; `--apply` maps wG -> `firesoc` and
   sends unroutable messages to `legacy`;
10. the `.gitignore` invariant: `state/*/.gitkeep` is trackable, scoped mail is
    not.

## 8. Follow-up decisions (2026-12-01, after review)

These supersede the corresponding parts above; they are implemented as a
separate, ordered body of work (see the sbeads board).

**D1 — Full port to Python.** `bin/orcmail`, `bin/orcinit`, `bin/orc-notice`
become Python programs (same file names, same CLI contract: subcommands, output
lines, exit codes). `bin/herdr-watch` is already Python and shares the package.
Shell remains only for `bin/install.sh` and the TAP harnesses. Rationale:
`bin/orcmail` had grown to 1860 lines of bash with 11 inline `python3 -c` calls
and 30 `jq` invocations, all for JSON that Python parses natively; the two
existing implementations also disagreed once on the socket default
(hob-1pi).

**D2 — `orcinit` stands alone.** `orcinit <orc|agent> ...` ships as `bin/orcinit`
and is no longer a subcommand of `orcmail`. `orcmail` keeps the mailbox, board,
order and migration responsibilities. Shared code lives in `bin/lib/orc/`.

**D3 — `orcinit` accepts a command, not only a Herdr kind.** `kind` is validated
against Herdr's agent kinds (`pi|claude|codex|...`), which is why
`orcinit orc pig-herdr` fails. Add `--bin <command>` (runs the command in the
pane with `HERDR_AGENT=<manifest>`), the shorthand `pig` (wrapper
`pig-herdr` + manifest `pi`), and `-- <args>` passthrough to the agent binary,
so named profiles such as `agy/agyu/agyl/agys` can differ by arguments.

**D4 — `--worktree <branch>` inherits the project scope.** `orcinit agent codex
--name agent1 --worktree feat-x` creates or opens that worktree
(`herdr worktree create|open`), starts the agent in the worktree workspace's
root pane, and keeps writing to `state/inbox/<project>/`. Only code is
isolated; coordination stays in one mailbox, so one Orc per project still holds.

**D5 — Address agents by name, not by pane.** `order`, `board set/show/done`
and `deal` accept an agent name and resolve it to its pane; pane ids remain
valid aliases. Board files are keyed by agent name, with `pane_id` recorded
inside the JSON. Mail front matter gains `from_agent`; `from_pane` stays because
scope derivation and migration depend on it. Existing pane-keyed board files are
migrated by a dedicated step.
