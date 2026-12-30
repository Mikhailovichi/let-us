# Worker briefs and receipts

## One job per Task

Save UTF-8 `<slug>.json` under `<dir>` = `<scratch>/specs/<run-id>`. Use the actual Run ID as the directory name and a fresh ASCII slug for each Task. Keep each sent job and its brief unchanged. `roles.json` is the resolved Run plan. Example for `parse.json`, with project-specific values to replace.

```json
{
  "delivery": "parse",
  "module": "parser",
  "stage": "execute",
  "title": "解析器 · 执行 · 空输入",
  "worktree": "D:/work/parser",
  "base": "<full base SHA>",
  "goal": "明确处理空输入，保留已有合法输入行为。",
  "edit": "src/parser.py, tests/test_parser.py",
  "read": "docs/input.md",
  "exclude": "public API, lockfiles",
  "steps": "先复现，再修复和验证。",
  "criteria": "A 空输入返回空列表。B 已有用例通过。",
  "checks": {
    "unit": {
      "argv": ["python3", "-m", "pytest", "-q", "tests/test_parser.py"],
      "timeout": 120,
      "inputs": ["src", "tests", "pyproject.toml", "uv.lock"],
      "environment": "CPython 3.12, locked test environment"
    }
  }
}
```

Use the actual executable path in `argv`. Set `roles` to an override filename only when needed. Add `terminal` after terminal preflight, `placement` for [SSH compute](remote-compute.md), `gates` for manual or device checks. For a no-commit experiment or folder task set `artifact` to an absolute frozen evidence path, use a concrete baseline description and omit `edit` for read-only work. Such work always requires fresh checks and full review.

```sh
python3 "<skill>/scripts/flow.py" prepare "<dir>/parse.json"
```

This writes `parse.md` with a machine-readable first line and prints the [Orca argument array](dispatch.md#send-generated-arguments). Do not strip the header. Send only after preflight. Pass `--task <id>` only to attach the already registered Task for this brief.

## Follow-ups and review

Keep `delivery` and `module` stable through acceptance. Each subsequent stage names `source` (preceding Task ID) and `reference` (brief and amendments). `dispatch` has a different purpose. It identifies the latest settled session of the **receiving** role, e.g. the original executor for a fix. Omit it on a fresh worker. Never infer either ID from a title.

| Stage | Changes from the example |
| --- | --- |
| `execute` | New delivery. For a compatible continuation send only new scope and criteria after syncing to the verified target. |
| `review` | Link the ready candidate. Remove `edit`, pin `head` to the full candidate SHA, retain original base, supply all criteria and independent acceptance commands. For an artifact use its frozen path instead of `head`. |
| `fix` | Link the failed Task. Stay on the same branch, keep the base, give blocker IDs, reproduction, evidence and owned changes. List affected and required final checks. |
| `recheck` | Link the fix. No edits. Set `previous` to the last reviewed SHA, `head` to the new SHA. Use the same reviewer and inspect the delta for fixes and regressions. On changed scope, base, contract, reviewer or ancestry use `review` again. |

## Checks and evidence

```sh
python3 "<skill>/scripts/flow.py" capture --timeout 120 "<dir>/parse-repro.log" -- <command> <args>
python3 "<skill>/scripts/flow.py" check "<dir>/parse.json" unit
```

Use `capture` for verbose CLI commands and intermediate tests. Use a fresh path per call. Success prints exit, time and path, plus relevant Orca receipt fields. Failure preserves the exit code and prints up to 40 trailing lines and 3,200 characters per stream. Read the saved file for recovery or earlier failures. Full logs stay outside the conversation.

For final Git checks commit scoped changes first and use a clean tree. Run `check` once per declared ID. It executes `argv` in the job worktree with a timeout and records `<slug>.check-<id>.json` plus the full log. Use `inputs` relative to the worktree root covering code, tests, configuration, dependencies and build inputs. Specify a stable `environment` only for repeatable checks.

To reuse one prior result add `"reuse": "parse.check-unit.json"` inside the corresponding check. Use the same role's evidence. The helper requires a successful logged check with identical module, role, ID, command, environment and inputs. A clean SHA must match or descend from the tested SHA with no relevant changes. Otherwise it reruns. First review always runs independently. Never request reuse for changed acceptance conditions, incomplete input coverage, live services, hardware, time-dependent results or main-worktree integration gates.

## Five-field receipt

```sh
python3 "<skill>/scripts/flow.py" receipt "<dir>/parse.json" --task "<task-id>" --dispatch "<dispatch-id>" --status READY --summary "已处理空输入" --scope "src/parser.py, tests/test_parser.py" --accept "A 通过，B 通过"
```

Add `--from <handle>` if the preamble supplies it. Repeat `--evidence <path>` for manual checks and `--blocker "<ID, location, impact, reproduction>"` for failures. `receipt` creates `<slug>.receipt.json` and prints [send arguments](dispatch.md#send-generated-arguments). Send once from the assigned worker. Do not send a second prose report.

| Field | Content |
| --- | --- |
| `result` | Status, concise outcome, Task, delivery, stage, source, role, thread and candidate SHA when applicable |
| `scope` | Changed files or reviewer scope verdict |
| `acceptance` | Results by criterion, check exits, tested SHAs and reuse indicators |
| `evidence` | Full log and artifact paths |
| `blockers` | Reproducible blockers or an empty array |

Executor `READY` and reviewer `PASS` require successful current checks. A completed negative finding is `FAIL`. These three use Orca `succeeded` for completion. Use `BLOCKED` with Orca `failed` only when unable to finish. The coordinator decides acceptance from the verdict.

## Optional optimization

Only on explicit request. Start after acceptance unless parallel review was requested for a small low-risk change. Hold suggestions until acceptance passes.

```sh
orca orchestration worker-start --environment local --run "<run-id>" --spec-file "<dir>/<slug>-neon-review.md" --worktree "<executor-worktree-selector>" --keep-open --agent antigravity --model gemini-4-neon --effort medium --json
```

```text
Read-only local optimization review in Chinese. Inspect only <base>..<SHA> and touched files. No edits or remote jobs. Consider correctness, resource usage, performance and complexity. Report [Must-Fix] for concrete blockers with location, impact and minimal fix, or NO_BLOCKING_ISSUES. Separate [Suggestion] items with demonstrable benefits.
```
