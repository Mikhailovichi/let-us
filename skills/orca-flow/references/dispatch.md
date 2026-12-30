# Run operations

Use the sections needed for the current action. `<skill>` contains SKILL.md. `<dir>` means `<scratch>/specs/<run-id>` outside the checkout. On Windows replace `python3` with `& (uv python find --no-python-downloads) -B -X utf8` in PowerShell.

## Role selection

Preview with `python3 "<skill>/scripts/role-plan.py" <overrides>` before launch. [The resolver](../scripts/role-plan.py) checks the local Codex catalog and prints both bindings without starting workers. Leave [roles.json](../roles.json) unchanged unless the user changes future defaults.

For new Runs, the default Astra model uses `codex/gpt-6.3-astra` when listed or `gpt-6.3-astra` on hosts that list only that name. Explicit model flags and saved plans keep their exact IDs. On macOS, if SSH cannot find Codex, the resolver also checks `/opt/homebrew/bin` for this invocation.

| Scope | Flags |
| --- | --- |
| New Run, even for a familiar project | No overrides. Each executor uses `high` Fast and the reviewer uses `max` Fast |
| Both roles ordinary this Run | `--tier default` |
| Reviewer only Fast | `--tier default --reviewer-tier priority` |
| Executors only Fast | `--tier default --executor-tier priority` |
| Both in CLI, or reviewer only | `--surface terminal` or `--reviewer-surface terminal` |
| Switch future launches back to Chat | `--surface chat` |
| Specific executor | `--executor-model <catalog-id> --executor-effort <level>` |
| Explicitly selected preview | `--base <preview-file>` |
| One Task with another reviewer, retaining speed | `--base <dir>/roles.json --reviewer-model <id> --reviewer-effort <level>` |

Resolve each field from Task over Run over defaults. Role-specific choices override `--tier` and `--surface` in their scope. `max` and `high` select effort. Fast selects `priority`, ordinary selects `default`. Never infer Fast from project, effort, model or coordinator. Resolve ambiguous or unavailable choices with the user. Never substitute silently. Re-resolve older plans with `--base` for new launches. A legacy `command` alone does not request CLI.

Check Astra's `catalog_window` on fresh launches. This installation targets 512,000. `window_warning` means the catalog is smaller or unavailable. Magpie's follow-server sync can replace local overrides. Report the difference and use the actual window for planning. A live session's `model_context_window` comes from its own token events. Never change sync policy to force a window.

## Start a Run

Prefer `$ORCA_CLI_COMMAND`, then `orca`, then `/Applications/Orca.app/Contents/Resources/bin/orca`. Use one executable throughout. Load `orca skills get orchestration` once before orchestration commands in a fresh session. Use files for multiline content, never heredocs or here-strings.

Capture the UTC start of planning from the initiating turn if available, otherwise record the actual measurement start. Keep a single comparable window through the final gate. For newly registered or locally integrated repos set the approved target with `orca repo set-base-ref --environment local --repo "<selector>" --ref "<target>" --json` before branching.

```sh
orca orchestration run-create --environment local --objective "<goal>" --json
python3 "<skill>/scripts/role-plan.py" <overrides> --save "<dir>/roles.json"
python3 "<skill>/scripts/flow.py" phase "<dir>/phases.json" architecture --at "<planning-start-utc>"
python3 "<skill>/scripts/flow.py" phase "<dir>/phases.json" development
```

Record only real transitions. Use `development` from the start for a direct implementation. On a return to design record `architecture`, then `development` when resuming. Use `mixed` when the two cannot be separated within a turn. `phase` defaults to now. Use `--at` for a known earlier boundary. Example file `{"2026-12-13T01:00:00+00:00":"architecture","2026-12-13T01:08:00+00:00":"development"}`. These markers affect only coordinator usage. Concurrent worker usage stays with its Task.

Save Task overrides separately as `<dir>/<slug>-roles.json`. For an explicit change derive a new file from the active plan with `--base`. Keep the effective path for resume, rework and rotation. Never discover plans by project name.

## Fresh worker

Write the [job](spec-templates.md) for the actual worker directory. A single writer can work in the current checkout. For authorized isolated lanes follow Orca's placement guide. Reviewers inspect the submitted tree read-only. Prepare launch arguments once placement and the effective plan are settled.

### Native Chat

Use the resolved `worker_args`. The local `worker-start` follows Orca's Chat setting. It has no `--surface` or tier flag. `--terminal` pins a terminal. A standalone `agent launch` does not supervise the task.

Before a fresh Chat, check the selected tier in the actual worker directory. The ephemeral Codex probe sends no turn. It tests inherited settings, not the final Orca receipt.

```sh
python3 "<skill>/scripts/role-plan.py" --base "<effective-plan>" --check-chat <role> --worktree "<absolute-path>"
```

On a tier mismatch, only in an exclusive disposable child created for this Run with no existing `.codex/config.toml`, put just `service_tier = "<requested tier>"` in that file and recheck. Never change trust, global settings, existing files, the main checkout or a shared workspace to force a match. Remove only the unchanged temporary file after startup or preflight failure. Recheck on fresh launch. If the check still fails or a required profile needs CLI, explain why and use the pinned terminal path. If the user requires Chat exclusively, surface the conflict before starting.

After a passing check use `prepare` with a short localized title such as `示例 · 审阅 · 连续对话`. It includes the exact `worker_args`, worktree selector and `--keep-open`.

Confirm `mode: structured` for Chat. If Orca selected a terminal, disclose `modeDetail` and keep the dispatch. Never relaunch a delivered task for appearance. If the receipt exposes a chat session ID, use `orca chat rename --environment local --session "<session-id>" --name "<title>" --json` when the tab lacks the role. Use `worker-read` for transcripts and the dispatch ID for follow-ups.

### Pinned terminal

For explicit CLI or required fallback resolve `--base <effective-plan> --<role>-surface terminal` and use that role's `command` verbatim. Verify model, effort and tier before attachment. Never mix `--terminal` with `--model` or `--effort`.

```sh
orca terminal create --environment local --worktree "<selector>" --title "<slug>-<role>" --command "<role.command>" --json
orca terminal wait --environment local --terminal "<handle>" --for tui-idle --timeout-ms 60000 --json
```

Put the returned `terminal` handle and terminal plan path in the job. For either surface, if the DAG requires registration, generate the brief without sending. Register with `orca orchestration task-create --environment local --run "<run-id>" --task-title "<title>" --spec-file "<brief>" --deps '["<dep_id>"]' --json`. After upstream merges and gates, use `prepare <job> --task <task-id>` instead of the original launch array.

## Send generated arguments

`prepare` and `receipt` print a JSON array without sending. Decode it once. Keep argument boundaries, including spaces in paths and subjects. In PowerShell set `$dir`, `$slug` and `$orca` (the resolved executable) first.

```powershell
$python = uv python find --no-python-downloads
$flow = "$HOME\.codex\skills\orca-flow\scripts\flow.py"
$argv = & $python -B -X utf8 $flow prepare "$dir\$slug.json" | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw "Brief generation failed" }
& $python -B -X utf8 $flow capture "$dir\$slug.start.log" -- $orca @argv
```

For worker completion substitute the `receipt` invocation in the brief, preserving the preamble's exact `--from` if supplied, and use `<slug>.done.log`. Use a distinct log for each command. For parallel starts use the batch guidance below. Read every exit code and `next`. Keep the original JSON and `.err` even after a failure. An unclear outcome requires inspecting delivery before any recovery. Follow the CLI's exact recovery instruction with the original request and unchanged file.

## Parallel dispatch

At planning and on relevant wakes take one queue snapshot. Example with two independent new deliveries and two planned successors still waiting on A and on A+B respectively.

```sh
python3 "<skill>/scripts/flow.py" queue --run "<run-id>" --module "<reviewer's module>" --ready 2 --needs A --needs A,B
```

- `--ready` counts only new work with green prerequisites, disjoint writes, free devices and available worktrees. Omit it to count registered ready execution Tasks. Pass one `--needs` group per unregistered successor, listing only its remaining delivery IDs. Registered DAG edges come from Orca. Repeat `--merged <delivery>` to remove verified integrations from those edges. Recheck main gates before launch.
- Take `review_order[0]` if the reviewer is free. The order favors deliveries that can release more successors immediately, then the same module, then the oldest handoff. Route `fixes` to their owners in parallel with other reviews. Both lists identify the source Task. If `registered` maps it to an existing ready Task, attach that Task once. Resolve `blocked` and manually reconcile `unclassified` legacy work.
- `suggested_starts` fills up to two active executors. Once a review has passed and the reviewer is idle with no queue, it can suggest one more per wake. `extra_executor_ceiling` caps additional executors at four total. Expand only if the work still shortens completion after startup, review and merge. Waiting reviews beyond the available slot, fixes or unclear state pause expansion. Keep existing lanes productive and allow the minimum owner needed to clear a blocker. Never wait for a whole batch to finish.
- Preflight each fresh worker in its own directory. Start the independent set in one shell batch per `orca skills get orchestration --reference references/parallel-start.md`, retaining each lane's generated arguments, exit code, receipt and errors separately. On an unknown result check `worker-list` before any retry. End the turn after handling ready work. Never poll.

## Follow-up

Keep the latest Run, lane, worktree, plan, role, actual surface, session or terminal handle, Task, dispatch and Codex thread ID. Reuse requires the same Run, role, agent, model, effort, tier, profile and compatible workspace. Set `dispatch` to the latest settled handle of that worker. `prepare` generates a delta send on either surface. Orca creates the follow-up Task. Attach an already registered Task once via `worker-start --task` as above.

For a new delivery after merge require a clean worktree and fast-forward it to the verified target SHA before editing. For fixes stay on the reviewed branch and preserve the original comparison base. A new session gets a compact fresh brief with current scope, base, evidence and outstanding work. Record changed handles and thread IDs even when the worktree persists.

Keep the same reviewer for a module and its rechecks. On a module switch compare repeated input or recent compaction with the cost of the few facts needed for a handoff. Rotate only when history is burdensome or the binding is incompatible. A fresh reviewer gets the full acceptance job with current evidence. No fixed turn limit.

## Delivery and measurement

Report outcomes, branches/worktrees, accepted SHAs, checks, blockers, requested optimization findings and remote cleanup. Keep `--keep-open` workers and worktrees through wrap-up. Ask before deleting merged local worktrees unless automatic cleanup was authorized.

```sh
python3 "<skill>/scripts/token-report.py" --run "<run-id>" --since "<start-utc>" --until "<end-utc>" --coordinator "<id>" --phases "<dir>/phases.json" --out "<dir>/token-usage.md"
```

Run once after final gates. Share the short summary and report path. `--run` reads the full local Task list and discovers workers from receipts. Repeat `--coordinator`, `--executor` or `--reviewer` with actual `CODEX_THREAD_ID` values for rotations or missing IDs. For replay use `--tasks <full-task-list.json>` on `queue` or the report. Omit `--phases` if unavailable. Never guess roles, stages or costs from titles or model names.

The report joins turn usage to exact Task IDs. A `fix` is one rework attempt. The delivery row sums attempts and waits across Tasks. Duration includes queuing. Wait runs from the preceding candidate receipt to the first review turn. Concurrent durations overlap. Flag missing logs, unassigned tokens, excluded agents or planning time. Treat legacy and mixed results as partial.

Use `--baseline-total <integer>` only with complete, like-for-like measurements covering the same work, checks, roles, model settings and time boundaries. Compare total tokens and uncached input separately. Without matched data report absolute counts only. Rising waits favor fewer simultaneous submissions. Repeated fixes favor clarifying acceptance before dispatch. High average input or compactions favor a shorter brief or a module handoff. Add a lane only when review keeps up and independent work remains.
