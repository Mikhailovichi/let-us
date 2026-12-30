#!/usr/bin/env python3
"""Prepare Orca work, bound console output and collect reproducible check results."""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from task_usage import as_time, load_tasks


ROLES = {"execute": "executor", "fix": "executor", "review": "reviewer", "recheck": "reviewer"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_once(path, text):
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return
    with path.open("x", encoding="utf-8") as stream:
        stream.write(text)


def emit(arguments):
    print(json.dumps(["orchestration", arguments[0], "--environment", "local", *arguments[1:], "--json"]))


def phase(args):
    path = args.path
    markers = read(path) if path.exists() else {}
    stamp = as_time(args.at) if args.at else datetime.now(timezone.utc)
    key = stamp.isoformat()
    if key in markers and markers[key] != args.label:
        raise ValueError("phase already recorded at this time")
    markers[key] = args.label
    path.write_text(json.dumps(markers, indent=2) + "\n", encoding="utf-8")
    print(key, args.label)


def load_job(path):
    job = read(path)
    stage = job.get("stage", "execute")
    meta = {"delivery": job["delivery"], "module": job["module"], "stage": stage, "role": ROLES[stage]}
    if stage != "execute":
        meta["source"] = job["source"]
        if not meta["source"] or not job.get("reference"):
            raise ValueError("link the preceding Task ID and its brief")
    if job.get("artifact") and stage == "recheck":
        raise ValueError("uncommitted artifacts require a full review")
    return job, meta


def prepare(args):
    path = args.job.resolve()
    job, meta = load_job(path)
    role = meta["role"]
    plan = read(path.parent / job.get("roles", "roles.json"))[role]
    tree = Path(job["worktree"]).resolve(strict=True)
    brief = path.with_suffix(".md")
    run = path.parent.name
    follow = job.get("dispatch")
    reviewer = role == "reviewer"
    artifact = job.get("artifact")
    if not job["criteria"] or (not job.get("edit") and not reviewer and not artifact):
        raise ValueError("provide acceptance criteria and an executor write scope")
    if reviewer and (not (job.get("head") or artifact) or job.get("edit")):
        raise ValueError("review requires a pinned head or artifact and no edits")
    if follow and job.get("terminal"):
        raise ValueError("a follow-up uses its existing worker")
    lines = ["Orca Flow " + json.dumps(meta, ensure_ascii=False)]
    if not follow:
        lines.append(f"{role} · {plan['model']} · {plan['effort']} · {plan['service_tier']}. "
                     "Reply in Chinese. No polling or delegation. Keep logs in scratch. "
                     "After three failed fixes for one error use orca orchestration ask.")
    lines.extend([job["goal"], f"Work in {tree}", f"Base {job['base']}"])
    for field in ("head", "reference", "edit", "read", "exclude", "steps", "criteria", "gates"):
        if job.get(field):
            lines.append(f"{field.title()} {job[field]}")
    if artifact:
        lines.append(f"No commit. Freeze evidence at {artifact}.")
        if reviewer:
            lines.append("Read only. Independently verify the entire artifact and criteria. Report reproducible blockers.")
        elif not job.get("edit"):
            lines.append("Read only outside the assigned evidence path.")
    elif reviewer:
        comparison = job["base"]
        if meta["stage"] == "recheck":
            comparison = job["previous"]
            lines.append("Require previous SHA ancestor. Verify fixes and affected criteria. Escalate changed scope.")
        lines.append(f"Read only. Require clean HEAD {job['head']}. Inspect git diff {comparison}..{job['head']} "
                     "for scope, requirements and regressions. Verify independently. Report blockers with reproduction.")
    else:
        lines.append("Stay within scope. Commit scoped changes. Verify clean HEAD before final checks.")
    helper = f'python3 -B "{Path(__file__).resolve()}"'
    if os.name == "nt":
        helper = f'& "{sys.executable}" -B -X utf8 "{Path(__file__).resolve()}"'
    lines.append(f"Use FLOW = {helper}. Keep full logs in scratch via FLOW capture <log> -- <argv>.")
    for check_id, check in job.get("checks", {}).items():
        lines.append(f'{check_id} {check["argv"]} via FLOW check "{path}" {check_id}')
    status = "PASS|FAIL" if reviewer else "READY|FAIL"
    lines.append(f'Generate worker_done arguments with FLOW receipt "{path}" --task <task_id> '
                 f'--dispatch <dispatch_id> --status <{status}|BLOCKED> --summary "<outcome>" '
                 '--scope "<changed paths or scope verdict>" --accept "<criteria IDs and results>" '
                 '[--evidence "<path>"] [--blocker "<ID, impact and reproduction>"]. '
                 'Use BLOCKED only if unable to finish. Pass --from <handle> if given by the preamble. '
                 'Send the JSON argument array once via the same Orca CLI (PowerShell: ConvertFrom-Json then splat).')
    if job.get("placement"):
        lines.append(job["placement"])
    if args.task:
        if follow:
            raise ValueError("a follow-up creates its own Task")
        launch = ["worker-start", "--run", run, "--keep-open", "--task", args.task]
    elif follow:
        launch = ["send", "--to", f"dispatch:{follow}", "--type", "dispatch",
                  "--subject", job["title"], "--body-file", str(brief)]
    else:
        launch = ["worker-start", "--run", run, "--keep-open", "--task-title", job["title"],
                  "--spec-file", str(brief)]
    if not follow:
        if plan["surface"] == "terminal":
            launch.extend(["--terminal", job["terminal"]])
        else:
            launch.extend(["--worktree", f"path:{tree}", *plan["worker_args"]])
    write_once(brief, "\n".join(lines) + "\n")
    emit(launch)


def queue(args):
    tasks = load_tasks(args.run, args.tasks, {})
    active = [task for task in tasks.values() if task.state == "dispatched"]
    executing = sum(task.meta.get("role") == "executor" for task in active)
    reviewing = any(task.meta.get("role") == "reviewer" for task in active)
    registered = {task.meta["source"]: task.task_id for task in tasks.values()
                  if task.state == "ready" and task.meta.get("source")}
    linked = {task.meta.get("source") for task in tasks.values() if task.state != "ready"}
    candidates = [task for task in tasks.values() if task.state == "completed" and task.task_id not in linked]
    reviews = [task for task in candidates if task.meta.get("status") == "READY"]
    repairs = [task for task in candidates if task.meta.get("status") == "FAIL"]
    blocked = [task.task_id for task in tasks.values() if task.state == "failed" and task.task_id not in linked]
    unknown = sum(not task.meta.get("role") for task in active)
    unknown += sum(not task.meta.get("status") for task in candidates)
    dependencies = [{name.strip() for name in group.split(",")} for group in args.needs]
    for task in tasks.values():
        if task.state in ("ready", "pending", "blocked") and task.deps and not task.meta.get("source"):
            dependencies.append({tasks[dep].meta.get("delivery", dep) if dep in tasks else dep
                                 for dep in task.deps} - set(args.merged))

    def rank(task):
        delivery = task.meta["delivery"]
        unlocks = sum(group == {delivery} for group in dependencies)
        return (-unlocks, task.meta.get("module") != args.module, task.completed or task.created)

    waiting = max(0, len(reviews) - int(not reviewing))
    hold = waiting or repairs or blocked or unknown
    ceiling = 0 if hold else max(0, 4 - executing)
    ready = args.ready if args.ready is not None else sum(
        task.state == "ready" and task.meta.get("stage") == "execute" for task in tasks.values())
    if ready < 0:
        raise ValueError("ready must be nonnegative")
    target = 2
    if executing >= target and not reviewing and not reviews and any(
            task.meta.get("status") == "PASS" for task in candidates):
        target = executing + 1
    print(json.dumps(dict(executing=executing, reviewer_busy=reviewing,
                          review_order=[task.task_id for task in sorted(reviews, key=rank)],
                          fixes=[task.task_id for task in sorted(repairs, key=rank)],
                          registered=registered, blocked=blocked, unclassified=unknown,
                          extra_executor_ceiling=ceiling,
                          suggested_starts=min(ready, ceiling, max(0, target - executing)))))


def capture(log, argv, timeout, cwd=None):
    if not argv:
        raise ValueError("command required")
    started = time.monotonic()
    orchestration = "--json" in argv and "orchestration" in argv
    errors = log.with_name(log.name + ".err")
    with log.open("xb") as stream:
        stderr = errors.open("xb") if orchestration else subprocess.STDOUT
        try:
            completed = subprocess.run(argv, cwd=cwd, stdin=subprocess.DEVNULL, stdout=stream,
                                       stderr=stderr, timeout=timeout)
            code = completed.returncode
        except subprocess.TimeoutExpired:
            (stderr if orchestration else stream).write(b"\nTimed out\n")
            code = 124
        except OSError as error:
            (stderr if orchestration else stream).write(str(error).encode("utf-8"))
            code = 127
        finally:
            if orchestration:
                stderr.close()
    print(f"exit {code} · {time.monotonic() - started:.1f}s · {log}")
    if orchestration and errors.stat().st_size:
        print(f"stderr · {errors}")
        print_tail(errors)
    if orchestration:
        try:
            reply = read(log)
            result = reply.get("result") or {}
            keys = ("dispatchId", "taskId", "runId", "state", "delivery", "messageId", "agent", "model",
                    "effort", "mode", "modeDetail", "sessionId", "terminal", "workspace", "count",
                    "warnings", "stage", "failedStage", "requestId", "recovery", "next")
            summary = {key: result[key] for key in keys if key in result}
            for key in ("id", "warnings", "next", "error", "recovery", "requestId"):
                if key in reply:
                    summary[key] = reply[key]
            preview = json.dumps(summary, ensure_ascii=False)
            print(preview[:3200])
            if code or not reply.get("ok") or result.get("failedStage"):
                print("Read the saved receipt for full instructions before proceeding. Never retry blindly.")
                return code or 1
            if len(preview) > 3200:
                print("Preview shortened. Read the saved receipt for full instructions before proceeding.")
        except (ValueError, TypeError, AttributeError):
            print_tail(log)
            print("Inspect the saved receipt and delivery state before proceeding. Never retry blindly.")
            return code or 1
    elif code:
        print_tail(log)
    return code


def print_tail(log):
    with log.open("rb") as stream:
        stream.seek(max(0, log.stat().st_size - 16384))
        print("\n".join(stream.read().decode("utf-8", "replace").splitlines()[-40:])[-3200:])


def git(tree, *args):
    return subprocess.run(["git", "-C", str(tree), *args], capture_output=True, encoding="utf-8",
                          errors="replace", timeout=30)


def clean_head(tree):
    head = git(tree, "rev-parse", "--verify", "HEAD")
    status = git(tree, "status", "--porcelain")
    if head.returncode or status.returncode or status.stdout:
        return None
    return head.stdout.strip()


def check_path(path, check_id):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", check_id):
        raise ValueError("use a simple ASCII check ID")
    return path.with_name(f"{path.stem}.check-{check_id}.json")


def check_identity(meta, check_id, check):
    return dict(role=meta["role"], module=meta["module"], check=check_id, argv=check["argv"],
                inputs=check.get("inputs", []), environment=check.get("environment"))


def candidate(job, meta):
    if job.get("artifact"):
        return None
    head = clean_head(job["worktree"])
    if meta["role"] == "reviewer" and (not head or head != job["head"]):
        raise ValueError("review worktree is dirty or on the wrong commit")
    if (meta["stage"] == "recheck"
            and git(job["worktree"], "merge-base", "--is-ancestor", job["previous"], head).returncode):
        raise ValueError("previous review is not an ancestor, run a full review")
    return head


def reusable(tree, record, identity, head):
    if not head or not record.get("sha") or record.get("exit") != 0 or not Path(record["log"]).is_file():
        return False
    if any(record.get(key) != value for key, value in identity.items()):
        return False
    if not identity["inputs"] or not identity["environment"]:
        return False
    if head == record["sha"]:
        return True
    return (git(tree, "merge-base", "--is-ancestor", record["sha"], head).returncode == 0
            and git(tree, "diff", "--quiet", record["sha"], head, "--", *identity["inputs"]).returncode == 0)


def run_check(args):
    path = args.job.resolve()
    job, meta = load_job(path)
    check = job["checks"][args.check_id]
    tree = Path(job["worktree"]).resolve(strict=True)
    head = candidate(job, meta)
    identity = check_identity(meta, args.check_id, check)
    target = check_path(path, args.check_id)
    previous = path.parent / check["reuse"] if head and check.get("reuse") and meta["stage"] != "review" else None
    saved = read(previous) if previous and previous.is_file() else None
    if saved and reusable(tree, saved, identity, head):
        record = dict(saved, verified_at=head, reused=True)
        print(f"reused {record['sha']} · {record['log']}")
    else:
        log = target.with_name(f"{target.stem}-{time.time_ns()}.log")
        code = capture(log, check["argv"], check.get("timeout", 300), tree)
        after = clean_head(tree) if head else None
        verified = head if head and head == after else None
        record = dict(identity, exit=code, log=str(log), sha=verified, verified_at=verified,
                      artifact=job.get("artifact"), reused=False)
    target.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
    return record["exit"]


def receipt(args):
    path = args.job.resolve()
    job, meta = load_job(path)
    success = args.status in ("READY", "PASS")
    artifact = job.get("artifact")
    head = candidate(job, meta) if success else None
    if args.status == "FAIL" and not artifact:
        head = clean_head(job["worktree"])
    if success and args.status != ("PASS" if meta["role"] == "reviewer" else "READY"):
        raise ValueError("executors deliver READY and reviewers deliver PASS")
    if success and (args.blocker or not (head or artifact and Path(artifact).exists())):
        raise ValueError("resolve blockers and verify a clean commit or the named artifact")
    if not success and not args.blocker:
        raise ValueError("give the blocker and evidence")
    checks = {}
    evidence = list(args.evidence)
    if artifact and Path(artifact).exists() and artifact not in evidence:
        evidence.append(artifact)
    for check_id, definition in job.get("checks", {}).items():
        target = check_path(path, check_id)
        record = read(target) if target.exists() else {}
        identity = check_identity(meta, check_id, definition)
        if success and (record.get("exit") != 0 or record.get("verified_at") != head
                        or record.get("artifact") != artifact or not Path(record["log"]).is_file()
                        or any(record.get(key) != value for key, value in identity.items())):
            raise ValueError(f"missing, failed or outdated check {check_id}")
        checks[check_id] = {key: record.get(key) for key in ("exit", "sha", "reused")}
        if record:
            evidence.append(record["log"])
    result = dict(meta, task=args.task, status=args.status, summary=args.summary, sha=head,
                  thread=os.environ.get("CODEX_THREAD_ID"))
    report = dict(result=result, scope=args.scope, acceptance=dict(criteria=args.accept, checks=checks),
                  evidence=evidence, blockers=args.blocker)
    target = path.with_suffix(".receipt.json")
    write_once(target, json.dumps(report, ensure_ascii=False) + "\n")
    emit(["send", "--type", "worker_done", "--task-id", args.task, "--dispatch-id", args.dispatch,
          "--outcome", "failed" if args.status == "BLOCKED" else "succeeded", "--subject",
          f"{meta['delivery']} {args.status}", "--body-file", str(target),
          *(["--from", args.sender] if args.sender else [])])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, handler in (("prepare", prepare), ("check", run_check), ("receipt", receipt)):
        command = commands.add_parser(name)
        command.add_argument("job", type=Path)
        command.set_defaults(handler=handler)
        if name == "prepare":
            command.add_argument("--task", help="existing Task registered from this exact brief")
        if name == "check":
            command.add_argument("check_id")
        if name == "receipt":
            for field in ("task", "dispatch", "summary", "scope", "accept"):
                command.add_argument("--" + field, required=True)
            command.add_argument("--status", choices=("READY", "PASS", "FAIL", "BLOCKED"), required=True)
            command.add_argument("--evidence", action="append", default=[])
            command.add_argument("--blocker", action="append", default=[])
            command.add_argument("--from", dest="sender", help="exact caller handle provided by Orca")
    markers = commands.add_parser("phase")
    markers.add_argument("path", type=Path)
    markers.add_argument("label", choices=("architecture", "development", "mixed"))
    markers.add_argument("--at", help="ISO-8601 phase start, default now")
    markers.set_defaults(handler=phase)
    backlog = commands.add_parser("queue")
    backlog.add_argument("--run", required=True)
    backlog.add_argument("--tasks", type=Path)
    backlog.add_argument("--module", help="current reviewer module")
    backlog.add_argument("--ready", type=int, help="independent new deliveries ready after integration gates")
    backlog.add_argument("--merged", action="append", default=[], help="integrated delivery ID with green gates")
    backlog.add_argument("--needs", action="append", default=[], help="remaining delivery dependencies of one planned Task")
    backlog.set_defaults(handler=queue)
    log = commands.add_parser("capture")
    log.add_argument("--timeout", type=int, default=300)
    log.add_argument("log", type=Path)
    log.add_argument("argv", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    try:
        if args.command == "capture":
            return capture(args.log.resolve(), args.argv, args.timeout)
        return args.handler(args)
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
