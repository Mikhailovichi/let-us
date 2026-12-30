"""Join Orca Tasks to Codex turns and aggregate a Run without splitting shared costs."""

import json
import os
import re
import subprocess
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone


def as_time(value):
    if not value:
        return None
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return stamp.astimezone(timezone.utc) if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)


def unpack(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return {}
    return value if isinstance(value, dict) else {}


def load_tasks(run, snapshot, roles):
    if snapshot:
        response = json.loads(snapshot.read_text(encoding="utf-8-sig"))
    else:
        cli = os.environ.get("ORCA_CLI_COMMAND") or "orca"
        response = json.loads(subprocess.check_output(
            [cli, "orchestration", "task-list", "--environment", "local", "--run", run, "--json", "--full"],
            timeout=45, encoding="utf-8"))
    rows = response["result"]
    if rows["runId"] != run or rows.get("count", len(rows["tasks"])) != len(rows["tasks"]):
        raise ValueError("wrong or incomplete Orca task list")
    tasks = {}
    for row in rows["tasks"]:
        report = unpack(unpack(row.get("result")).get("body"))
        result = unpack(report.get("result"))
        task_id = row["id"]
        if result.get("task") and result["task"] != task_id:
            raise ValueError(f"{task_id} receipt belongs to another Task")
        header = (row.get("spec") or "").partition("\n")[0]
        spec = unpack(header[len("Orca Flow "):]) if header.startswith("Orca Flow ") else {}
        meta = {**spec, **result}
        thread = meta.get("thread")
        if thread and meta.get("role") in ("executor", "reviewer"):
            role = meta["role"].title()
            if roles.setdefault(thread, role) != role:
                raise ValueError(f"conflicting roles for {thread}")
        deps = row.get("deps") or []
        tasks[task_id] = Task(task_id, row.get("task_title") or task_id, meta,
                              as_time(row.get("created_at")), as_time(row.get("completed_at")),
                              unpack(report.get("acceptance")).get("checks", {}),
                              row.get("status"), json.loads(deps) if isinstance(deps, str) else deps)
    return tasks


@dataclass
class Turn:
    start: datetime
    tasks: set = field(default_factory=set)


class Meter:
    def __init__(self):
        self.active = None
        self.steps = []

    def observe(self, kind, payload, stamp):
        event = payload.get("type")
        if kind == "event_msg" and event == "task_started":
            self.active = Turn(stamp)
        elif kind == "event_msg" and event in ("task_complete", "turn_aborted") and self.active:
            self.active = None
        elif kind == "response_item" and self.active:
            if event == "message" and payload.get("role") == "user":
                text = "\n".join(part.get("text", "") for part in payload.get("content", []))
            elif event == "function_call_output" and not self.active.tasks:
                text = payload.get("output", "")
            else:
                return
            if isinstance(text, str):
                self.active.tasks.update(re.findall(r"Your task ID is:\s*(task_[\w-]+)", text))


@dataclass
class Task:
    task_id: str
    title: str
    meta: dict
    created: datetime
    completed: datetime
    checks: dict
    state: str
    deps: list
    start: datetime = None
    tokens: int = 0
    uncached: int = 0
    wait: float = None

    def duration(self):
        if self.created and self.completed:
            return (self.completed - self.created).total_seconds()


def seconds(value):
    return f"{value:.1f}" if value is not None else "—"


def summarize(tasks, sessions, phases_path, escape):
    markers = []
    if phases_path:
        markers = sorted((as_time(key), value) for key, value in
                         json.loads(phases_path.read_text(encoding="utf-8-sig")).items())
        if any(label not in ("architecture", "development", "mixed") for _, label in markers):
            raise ValueError("phases must be architecture, development or mixed")
    usage = defaultdict(int)
    for session in sessions:
        accounted = 0
        for stamp, turn, total, uncached in session.meter.steps:
            accounted += total
            if session.role == "Coordinator":
                label = next((value for when, value in reversed(markers) if stamp and when <= stamp), "unknown")
                usage[label] += total
                continue
            task = tasks.get(next(iter(turn.tasks))) if turn and len(turn.tasks) == 1 else None
            if (not task or task.meta.get("thread") and task.meta["thread"] != session.thread_id
                    or task.meta.get("role") and task.meta["role"].title() != session.role):
                usage["unassigned"] += total
                continue
            task.tokens += total
            task.uncached += uncached
            if turn.start:
                task.start = min(task.start, turn.start) if task.start else turn.start
            usage["workers"] += total
        if accounted != session.usage.total:
            raise ValueError(f"token counter discontinuity in {session.thread_id}")

    groups = defaultdict(list)
    waits = []
    first_reviews = {}
    missing_waits = fixes = reused = checked = 0
    ordered = sorted(tasks.values(), key=lambda task: task.created or datetime.max.replace(tzinfo=timezone.utc))
    for task in ordered:
        stage = task.meta.get("stage")
        if stage not in ("execute", "review", "fix", "recheck") or not task.meta.get("delivery"):
            continue
        groups[task.meta["delivery"]].append(task)
        fixes += int(stage == "fix" and task.start is not None)
        if stage in ("review", "recheck"):
            prior = tasks.get(task.meta.get("source"))
            if (prior and prior.completed and task.start and task.start >= prior.completed
                    and prior.meta.get("delivery") == task.meta["delivery"]
                    and prior.meta.get("stage") in ("execute", "fix")):
                task.wait = (task.start - prior.completed).total_seconds()
                waits.append(task.wait)
            else:
                missing_waits += 1
            if stage == "review" and task.meta.get("status") in ("PASS", "FAIL"):
                first_reviews.setdefault(task.meta["delivery"], task.meta["status"])
        for check in task.checks.values():
            if check.get("exit") is not None:
                checked += 1
                reused += int(check.get("reused") is True)

    missing = sum(task.tokens == 0 for task in ordered)
    known = sum(len(group) for group in groups.values())
    work = usage["workers"] + usage["development"]
    passed = sum(status == "PASS" for status in first_reviews.values())
    reviews = len(first_reviews)
    summary = (f"Task 用量覆盖 {len(tasks) - missing}/{len(tasks)}，开发 {work:,}，架构讨论 "
               f"{usage['architecture']:,}，混合 {usage['mixed']:,}，未分类协调 {usage['unknown']:,}，"
               f"未归属工作线程 {usage['unassigned']:,} tokens。")
    efficiency = (f"有阶段记录 {known}/{len(tasks)}，其中返工 {fixes} 次，初审通过 {passed}/{reviews}，"
                  f"复用检查 {reused}/{checked}，审核等待合计 {seconds(sum(waits) if waits else None)} 秒"
                  f"（{len(waits)} 次已知，{missing_waits} 次缺记录）。" if known else
                  "历史任务缺少阶段关联，返工、初审和等待统计不可用。")
    lines = ["", "## Run 效率", "", summary, "", efficiency, "",
             f"开发用量包含执行和审核 {usage['workers']:,} 及开发协调 {usage['development']:,}。"
             "协调开销单列。Task 耗时从创建到完成，含排队。等待从候选提交回执到审核首回合，按次累计。"
             "并行时长不可相加。— 表示不适用或无记录。"]
    if groups:
        lines.extend(["", "| 交付 | 工作线程 Token | 耗时秒 | 返工 | 审核等待秒 |",
                      "| --- | ---: | ---: | ---: | ---: |"])
        for delivery, group in groups.items():
            duration = None
            if all(task.created and task.completed for task in group):
                duration = (max(task.completed for task in group) - min(task.created for task in group)).total_seconds()
            delays = [task.wait for task in group if task.meta["stage"] in ("review", "recheck")]
            delay = sum(delays) if delays and None not in delays else None
            rounds = sum(task.meta["stage"] == "fix" and task.start is not None for task in group)
            total = f"{sum(task.tokens for task in group):,}" if all(task.tokens for task in group) else "—"
            lines.append(f"| {escape(delivery)} | {total} | "
                         f"{seconds(duration)} | {rounds} | {seconds(delay)} |")
    lines.extend(["", "| Task | 交付 / 阶段 | 结果 | Token | 未缓存输入 | 耗时秒 | 返工 | 审核等待秒 |",
                  "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |"])
    for task in ordered:
        stage = task.meta.get("stage")
        label = f"{task.meta['delivery']} / {stage}" if stage and task.meta.get("delivery") else task.title
        repair = str(int(stage == "fix")) if stage and task.start else "—"
        counts = f"{task.tokens:,} | {task.uncached:,}" if task.tokens else "— | —"
        lines.append(f"| `{task.task_id}` | {escape(label)} | {task.meta.get('status', '—')} | "
                     f"{counts} | {seconds(task.duration())} | {repair} | {seconds(task.wait)} |")
    partial = (not tasks or missing or usage["unassigned"] or usage["unknown"] or usage["mixed"]
               or any(not task.completed for task in ordered))
    return "\n".join(lines) + "\n", summary + "\n" + efficiency, bool(partial)
