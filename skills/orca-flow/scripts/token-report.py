#!/usr/bin/env python3
"""Report cumulative token usage from Codex session logs."""

import argparse
import json
import os
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from task_usage import Meter, as_time, load_tasks, summarize


TOKEN_FIELDS = (
    "input_tokens",
    "cached_input_tokens",
    "output_tokens",
    "reasoning_output_tokens",
    "total_tokens",
)


def cli_timestamp(value):
    try:
        return as_time(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"invalid ISO-8601 timestamp: {value}") from error


@dataclass
class Usage:
    input: int = 0
    cached: int = 0
    output: int = 0
    reasoning: int = 0
    total: int = 0
    uncached: int = 0
    input_steps: int = 0
    compactions: int = 0

    def __add__(self, other):
        return Usage(
            self.input + other.input,
            self.cached + other.cached,
            self.output + other.output,
            self.reasoning + other.reasoning,
            self.total + other.total,
            self.uncached + other.uncached,
            self.input_steps + other.input_steps,
            self.compactions + other.compactions,
        )

    def cells(self):
        hit = self.cached / self.input * 100 if self.input else 0.0
        return [
            f"{self.uncached:,}", f"{self.cached:,}", f"{hit:.1f}%",
            f"{self.output:,}", f"{self.reasoning:,}", f"{self.total:,}",
        ]


@dataclass
class Session:
    start: datetime
    thread_id: str
    stage: str
    model: str
    role: str
    usage: Usage
    meter: Meter = None


def read_session(path, since, until, project, roles, detailed=False):
    modified = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
    start = usage = None
    cwd = model = thread_id = ""
    baseline = [0] * len(TOKEN_FIELDS)
    prior_total = prior_uncached = 0
    meter = Meter() if detailed else None
    previous_input = input_steps = compactions = 0
    with path.open(encoding="utf-8", errors="replace") as log:
        for line in log:
            try:
                event = json.loads(line)
            except ValueError:
                continue  # A live log may end with an incomplete line.
            if not isinstance(event, dict):
                continue
            timestamp = event.get("timestamp")
            if isinstance(timestamp, str):
                try:
                    timestamp = as_time(timestamp)
                except ValueError:
                    timestamp = None
            if isinstance(timestamp, datetime):
                start = min(start, timestamp) if start else timestamp
                if timestamp > until:
                    continue

            kind, payload = event.get("type"), event.get("payload")
            if kind == "compacted" and isinstance(timestamp, datetime) and timestamp >= since:
                compactions += 1
            if not isinstance(payload, dict):
                continue
            if meter:
                meter.observe(kind, payload, timestamp)
            if kind == "session_meta":
                thread_id = payload.get("id", "")
                cwd = payload.get("cwd", "")
                if roles and thread_id not in roles:
                    return None
                if not roles and project and project not in cwd:
                    return None
            elif kind == "turn_context" and isinstance(payload.get("model"), str):
                model = payload["model"]
            elif kind == "event_msg" and payload.get("type") == "token_count":
                info = payload.get("info")
                totals = info.get("total_token_usage") if isinstance(info, dict) else None
                if isinstance(totals, dict):
                    values = [totals.get(field) for field in TOKEN_FIELDS]
                    if all(type(value) is int and value >= 0 for value in values):
                        if timestamp and timestamp < since:
                            baseline = values
                            previous_input = values[0]
                            continue
                        if values[0] > previous_input:
                            input_steps += 1
                        previous_input = values[0]
                        values = [max(0, value - prior) for value, prior in zip(values, baseline)]
                        usage = Usage(*values, uncached=max(0, values[0] - values[1]))
                        if meter and usage.total != prior_total:
                            if usage.total < prior_total:
                                raise ValueError(f"token counter reset in {thread_id}")
                            meter.steps.append((timestamp, meter.active, usage.total - prior_total,
                                                usage.uncached - prior_uncached))
                            prior_total, prior_uncached = usage.total, usage.uncached

    if usage is None or not usage.total or (roles and thread_id not in roles):
        return None
    if not roles and project and project not in cwd:
        return None
    usage.input_steps = input_steps
    usage.compactions = compactions
    return Session(start or modified, thread_id, Path(cwd).name or "Unknown",
                   model or "Unknown", roles.get(thread_id, "Unassigned"), usage, meter)


def markdown_cell(value):
    return re.sub(r"([\\|`*_<>\[\]])", r"\\\1", " ".join(value.splitlines()))


def render_report(sessions, since, until, project, roles, baseline_total=None):
    headers = "Uncached In | Cached In | Cache Hit% | Output | Reasoning | Total"
    numeric_columns = " ---: |" * 6
    lines = [
        "# Codex Token Usage",
        "",
        f"Window (UTC): {since.isoformat()} to {until.isoformat()}",
        f"Elapsed: {(until - since).total_seconds():.1f}s",
    ]
    missing = set(roles) - {session.thread_id for session in sessions}
    if missing:
        lines.extend(["", "**Partial report.** Missing token counts for " +
                      ", ".join(f"{roles[key]} `{key}`" for key in sorted(missing)) + "."])
    elif project:
        lines.extend(["", f"Project filter: {markdown_cell(project)}"])
    lines.extend([
        "",
        "Totals include cached input. Reasoning is part of output. These are token counts, not charges.",
        "",
        f"| Role | Worktree | Model | {headers} |",
        f"| --- | --- | --- |{numeric_columns}",
    ])
    by_role = {role: Usage() for role in dict.fromkeys(roles.values())} if roles else {"Unassigned": Usage()}
    total = Usage()
    for session in sessions:
        cells = [session.role, markdown_cell(session.stage), markdown_cell(session.model), *session.usage.cells()]
        lines.append("| " + " | ".join(cells) + " |")
        by_role[session.role] += session.usage
        total += session.usage
    if not sessions:
        lines.extend(["", "No matching sessions with token counts."])

    by_role["Total"] = total
    lines.extend(["", "| Role | Input steps | Avg In | Compactions | " + headers + " | Share |",
                  "| --- | ---: | ---: | ---: |" + numeric_columns + " ---: |"])
    for role, usage in by_role.items():
        share = usage.total / total.total * 100 if total.total else 0.0
        average = usage.input / usage.input_steps if usage.input_steps else 0
        activity = [f"{usage.input_steps:,}", f"{average:,.0f}", f"{usage.compactions:,}"]
        lines.append("| " + " | ".join([role, *activity, *usage.cells(), f"{share:.1f}%"]) + " |")
    lines.extend(["", "An input step is a positive increase in the cumulative input counter. "
                  "Avg In includes cache hits. Compactions count logged context summaries."])
    if baseline_total is not None:
        if missing or not total.total:
            lines.extend(["", "Comparison unavailable because usage is incomplete."])
        else:
            reduction = 1 - total.total / baseline_total
            lines.extend(["", f"Total token reduction vs. supplied baseline of {baseline_total:,} "
                          f"tokens is **{reduction:.1%}**. A negative value means usage grew."])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--since", type=cli_timestamp, help="ISO-8601 start (default: 24 hours ago)")
    parser.add_argument("--until", type=cli_timestamp, help="ISO-8601 end (default: now)")
    parser.add_argument("--project", help="cwd substring for an unassigned report without explicit thread IDs")
    parser.add_argument("--run", help="join a local Orca Run with Codex turns")
    parser.add_argument("--tasks", type=Path, help="saved full Orca task-list JSON instead of a live read")
    parser.add_argument("--phases", type=Path, help="coordinator phase changes keyed by UTC timestamp")
    parser.add_argument("--coordinator", action="append", default=[], help="coordinator CODEX_THREAD_ID (repeatable)")
    parser.add_argument("--executor", action="append", default=[], help="executor CODEX_THREAD_ID (repeatable)")
    parser.add_argument("--reviewer", action="append", default=[], help="reviewer CODEX_THREAD_ID (repeatable)")
    parser.add_argument("--baseline-total", type=int, help="prior same-scope total for all three roles")
    parser.add_argument("--sessions-dir", type=Path, default=Path(os.environ.get("CODEX_HOME") or "~/.codex") / "sessions")
    parser.add_argument("--out", type=Path, help="also write the Markdown report to this path")
    parser.add_argument("--append", action="store_true", help="append to --out instead of replacing it")
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    since = args.since or now - timedelta(days=1)
    until = args.until or now
    if since > until:
        parser.error("--since must be at or before --until")
    if args.append and args.out is None:
        parser.error("--append requires --out")
    if (args.tasks or args.phases) and not args.run:
        parser.error("--tasks and --phases require --run")
    if args.run and not (args.coordinator and args.since and args.until):
        parser.error("--run requires --coordinator, --since and --until")
    roles = {}
    for role in ("Coordinator", "Executor", "Reviewer"):
        for thread_id in getattr(args, role.lower()):
            if roles.setdefault(thread_id, role) != role:
                parser.error("coordinator, executor and reviewer must have separate Codex threads")
    if args.run:
        try:
            tasks = load_tasks(args.run, args.tasks, roles)
        except (KeyError, ValueError, OSError, subprocess.SubprocessError) as error:
            parser.error(str(error))
    if args.baseline_total is not None:
        if args.baseline_total <= 0 or len(set(roles.values())) != 3:
            parser.error("--baseline-total requires a positive total and all three roles")
    if roles and args.project:
        parser.error("use explicit thread IDs for a Run or --project for unattributed usage")
    root = args.sessions_dir.expanduser()
    if not root.is_dir():
        parser.error(f"sessions directory does not exist: {root}")

    sessions = {}
    for path in sorted(root.rglob("rollout-*.jsonl")):
        if roles and not any(thread_id in path.stem for thread_id in roles):
            continue
        session = read_session(path, since, until, args.project, roles, bool(args.run))
        if session:
            key = session.thread_id or path
            if key not in sessions or session.usage.total > sessions[key].usage.total:
                sessions[key] = session
    ordered = sorted(sessions.values(), key=lambda session: session.start)
    details = ""
    partial = False
    if args.run:
        try:
            details, summary, partial = summarize(tasks, ordered, args.phases, markdown_cell)
        except (ValueError, OSError) as error:
            parser.error(str(error))
    baseline = None if partial else args.baseline_total
    report = render_report(ordered, since, until, args.project, roles, baseline) + details
    if partial and args.baseline_total:
        report += "\nComparison unavailable because attribution is incomplete.\n"
    if args.out:
        output = args.out.expanduser()
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("a" if args.append else "w", encoding="utf-8") as stream:
            if args.append and stream.tell():
                stream.write("\n\n")
            stream.write(report)
    if args.out and args.run:
        print(f"{args.run} · {(until - since).total_seconds():.1f}s · "
              f"{sum(session.usage.total for session in ordered):,} tokens · "
              f"{sum(session.usage.uncached for session in ordered):,} uncached · {output}")
        print(summary)
        for line in report.splitlines():
            if line.startswith(("**Partial report", "Comparison unavailable", "Total token reduction")):
                print(line)
    else:
        print(report, end="")


if __name__ == "__main__":
    main()
