---
name: orca-flow
metadata:
  version: "1.1"
description: >-
  Plan and run Orca development workflows with persistent executor sessions,
  independent review, parallel executors, isolated worktrees and sequential
  merges. Use for Orca Flow planning, review queues, dispatch, test reuse,
  per-Task token reports, model, effort or Fast choices, remote compute and
  requested optimization reviews.
---
# Orca Flow

Coordinate here. Write feature code only when asked. Use [Run operations](references/dispatch.md) and [flow.py](scripts/flow.py) for local Orca. Keep one independent acceptance reviewer.

## Plan around continuity

1. Record the planning start. Separate architecture discussions from implementation with [phase markers](references/dispatch.md#start-a-run). Identify acceptance criteria, shared decisions, dependencies, checkpoints and integration order. Stop at previews. Obtain approval unless already authorized.
2. Keep shared writes, changing contracts and context-heavy steps with one owner through the next reviewable change. Split at a real dependency, decision, release or ownership change. Maintain a short backlog. Expand only ready deliveries.
3. Assign disjoint files and isolated worktrees. Serialize shared registries, lockfiles, devices and external side effects. For SSH compute use [remote allocation](references/remote-compute.md). Start one executor for coupled work, two for independent deliveries, at most four when review capacity and critical-path savings justify it. Explain extra concurrency briefly.
4. State scope, checks, order and both [role settings](references/dispatch.md#role-selection). [Defaults](roles.json) use Astra high Fast for executors and max Fast for review. Prefer native Chat. Preflight each [fresh worker](references/dispatch.md#fresh-worker) and keep an existing worker on its actual surface.

## Execute and reuse

1. Use one [job file per Task](references/spec-templates.md). Generate briefs and launch arguments with `prepare`. Share only relevant decisions, references and changes. Use `capture` for long commands and `check` for declared gates. Keep logs in scratch. Require `receipt` with exactly result, scope, acceptance, evidence and blockers.
2. On each wake, run [queue](references/dispatch.md#parallel-dispatch) once. Prioritize reviews and fixes that release dependencies. Start the next review as soon as possible. In the same batch return blockers to their owner and advance unrelated work. Hold expansion when reviews or repairs accumulate. Freeze each submitted candidate until its verdict. End the turn after dispatch. Never poll.
3. Reuse settled compatible workers. Keep consecutive reviews in the same module together after dependency priority. Rotate on incompatible settings, unavailable sessions, or a module change with costly unrelated history or imminent compaction. Hand off only decisions, criteria and evidence. Never let an author approve their work.

## Accept and integrate

1. Independently inspect full scope, criteria and checks on first review. Reuse only [valid prior evidence](references/spec-templates.md#checks-and-evidence) on eligible checks. Start an optimization reviewer only on request. Keep suggestions separate.
2. Return deduplicated `FAIL` or `[Must-Fix]` findings. Recheck fixes and affected criteria. Reopen full review on changed base, scope, contract, reviewer or unreliable evidence. Escalate after two unsuccessful automatic rounds, three for complex work. Resolve `BLOCKED` before any retry.
3. Merge accepted SHAs serially in dependency order with `git merge --no-ff <sha>`. Rerun main-worktree gates after each merge, including checks needing local links. Stop on conflicts or regressions and re-review fixes. Unlock dependents only after green gates. For no-commit work deliver the accepted artifact.
4. Always generate the [Run report](references/dispatch.md#delivery-and-measurement) at wrap-up. Use review wait, rework and context cost to size the next batch. Compare savings only for equivalent accepted work.
