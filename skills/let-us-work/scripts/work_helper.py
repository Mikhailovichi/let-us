"""Local preferences and Git review checks. Never execute a brief or merge."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


SECTIONS = ("目标", "选定方案与取舍", "不做范围", "验收标准", "验证命令", "授权边界")


def brief(path):
    sections = {}
    current = None
    fence = None
    aliases = {"选定方案与放弃选项": SECTIONS[1], "选定方案/取舍": SECTIONS[1],
               "最小验证命令": "验证命令", "显式授权边界": "授权边界"}
    lines = path.read_text(encoding="utf-8").strip().splitlines()
    if len(lines) >= 2 and lines[0] in ("```text", "```") and lines[-1] == "```":
        lines = lines[1:-1]
    for line in lines:
        marker = re.match(r"^ {0,3}(\x60{3,}|~{3,})", line)
        if marker:
            if fence is None:
                fence = marker[1]
            elif line.strip().rstrip(fence[0]) == "" and len(line.strip()) >= len(fence):
                fence = None
            continue
        key, sep, value = line.partition("｜")
        if line.startswith("## "):
            key, sep, value = line[3:].strip(), "##", ""
        elif line == "决策单不等于改代码/连远端/合入授权。执行前单独核对用户授权。":
            key, sep, value = "授权边界", "｜", line
        key = aliases.get(key, key)
        if not fence and sep and (sep == "##" or key in SECTIONS):
            current = key
            if current in sections:
                raise ValueError("duplicate_section: " + current)
            sections[current] = [value]
        elif current:
            sections[current].append(line)
    missing = [k for k in SECTIONS if not "".join(sections.get(k, [])).strip()]
    if missing or fence:
        raise ValueError("missing_or_incomplete: " + ", ".join(missing))
    return {"authorized": False, "sections": {k: "\n".join(sections[k]).strip() for k in SECTIONS}}


def read(path):
    obj = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(obj, dict):
        raise ValueError("expected_json_object")
    return obj


def write(path, obj):
    if path.is_symlink():
        raise ValueError("symlink_refused")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8",
                                     delete=False) as stream:
        tmp = Path(stream.name)
        try:
            json.dump(obj, stream, indent=2, ensure_ascii=False)
            stream.close()
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def git(repo, *args):
    result = subprocess.run(["git", "--no-replace-objects", "-C", str(repo), *args],
                            shell=False, capture_output=True, text=True, timeout=10,
                            env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})
    if result.returncode:
        raise ValueError("git_ref_unavailable")
    return result.stdout.strip()


def tip(repo, branch):
    if not isinstance(branch, str) or not branch or branch.startswith("-"):
        raise ValueError("invalid_branch")
    ref = "refs/heads/" + branch
    git(repo, "check-ref-format", ref)
    return git(repo, "show-ref", "--verify", "--hash", ref)


DEFAULTS = dict(coordinator="current", executor="current", reviewer="human",
                concurrency=1, merge="manual", keep_open=True, reuse_executor=True)
AGENTS = ("orca", "codex", "claude", "cursor", "human")
CHOICES = {"coordinator": AGENTS + ("current",), "executor": AGENTS + ("current",),
           "reviewer": AGENTS, "merge": ("manual", "no-ff")}
BOOLS = ("keep_open", "reuse_executor")


def resolve_work(*layers):
    settings = DEFAULTS.copy()
    for layer in layers:
        if not isinstance(layer, dict):
            raise ValueError("invalid_work_layer")
        for key, value in layer.items():
            if key == "concurrency":
                if type(value) is not int or not 1 <= value <= 4:
                    raise ValueError("invalid_concurrency")
            elif key in BOOLS:
                if type(value) is not bool:
                    raise ValueError("invalid_boolean_preference")
            elif value not in CHOICES.get(key, ()):
                raise ValueError("unsupported_work_preference")
            settings[key] = value
    return settings


def profile(a):
    if a.config.is_symlink():
        raise ValueError("symlink_refused")
    data = read(a.config) if a.config.exists() else {}
    version = data.setdefault("schema_version", 1)
    if type(version) is not int or version != 1:
        raise ValueError("unsupported_profile_version")
    layers = [data.get("work", {})]
    if a.action == "save":
        source = read(a.file) if a.file else json.load(sys.stdin)
        if isinstance(source, dict) and set(source) == {"work"}:
            source = source["work"]
        data["work"] = resolve_work(*layers, source)
        write(a.config, data)
        return data["work"]
    for path in (a.project, a.overrides):
        if path:
            source = read(path)
            layers.append(source.get("work", source))
    return resolve_work(*layers)


def check_identity(record):
    for key in ("author_session_id", "reviewer_session_id"):
        value = record.get(key)
        if not isinstance(value, str) or not value or value != value.strip():
            raise ValueError("invalid_session_id")
    if record["author_session_id"] == record["reviewer_session_id"]:
        raise ValueError("self_review")
    if record.get("verdict") not in ("PASS", "FAIL"):
        raise ValueError("invalid_verdict")


def review(a):
    if a.command == "merge-check" and not a.authorized:
        raise ValueError("authorization_required")
    contract = hashlib.sha256(a.contract.read_bytes()).hexdigest() if a.contract else None
    base = tip(a.repo, a.base)
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", a.candidate):
        raise ValueError("full_candidate_sha_required")
    if a.command == "receipt" and a.action == "create":
        branch = a.candidate_branch
        if not branch:
            matches = git(a.repo, "for-each-ref", "--points-at", a.candidate,
                          "--format=%(refname:strip=2)", "refs/heads/").splitlines()
            if len(matches) != 1:
                raise ValueError("candidate_branch_required")
            branch = matches[0]
        record = dict(base=a.base, base_sha=a.base_sha, candidate_branch=branch,
                      candidate_sha=a.candidate, contract_sha256=contract,
                      author_session_id=a.author_session_id,
                      reviewer_session_id=a.reviewer_session_id, verdict=a.verdict)
    else:
        record = read(a.receipt)
    check_identity(record)
    if record.get("base") != a.base or record.get("candidate_branch") == a.base:
        raise ValueError("invalid_branches")
    live = tip(a.repo, record.get("candidate_branch"))
    stale = []
    if record.get("base_sha") != base:
        stale.append("base_sha")
    if record.get("candidate_sha") != a.candidate or live != a.candidate:
        stale.append("candidate_sha")
    if record.get("contract_sha256") != contract:
        stale.append("contract")
    if stale:
        return {"status": "STALE", "changed": stale}, 1
    if a.command == "receipt" and a.action == "create":
        write(a.receipt, record)
        return {"status": "created", **record}, 0
    if record["verdict"] != "PASS":
        raise ValueError("review_failed")
    return {"status": "VALID", **record}, 0


def run():
    config = argparse.ArgumentParser(add_help=False)
    config.add_argument("--config", type=Path, default=argparse.SUPPRESS)
    parser = argparse.ArgumentParser(description=__doc__, parents=[config])
    commands = parser.add_subparsers(dest="command", required=True)
    profiles = commands.add_parser("profile", parents=[config]).add_subparsers(dest="action", required=True)
    for name in ("show", "save"):
        p = profiles.add_parser(name, parents=[config])
        if name == "save":
            p.add_argument("--file", type=Path)
        else:
            p.add_argument("--project", type=Path)
            p.add_argument("--overrides", type=Path)
    parse = commands.add_parser("brief").add_subparsers(dest="action", required=True)
    parse.add_parser("parse").add_argument("--file", type=Path, required=True)
    receipts = commands.add_parser("receipt").add_subparsers(dest="action", required=True)
    create = receipts.add_parser("create")
    create.add_argument("--base-sha", required=True, help="Full SHA actually reviewed")
    create.add_argument("--candidate-branch")
    create.add_argument("--author-session-id", required=True)
    create.add_argument("--reviewer-session-id", required=True)
    create.add_argument("--verdict", choices=["PASS", "FAIL"], required=True)
    merge = commands.add_parser("merge-check", allow_abbrev=False)
    merge.add_argument("--authorized", action="store_true")
    for p in (create, receipts.add_parser("verify"), merge):
        p.add_argument("--repo", type=Path, required=True)
        p.add_argument("--base", required=True)
        p.add_argument("--candidate", required=True)
        p.add_argument("--receipt", type=Path, required=True)
        p.add_argument("--contract", type=Path, help="Frozen review brief and gates")
    a = parser.parse_args()
    if a.command == "brief":
        return brief(a.file), 0
    if a.command == "profile":
        a.config = getattr(a, "config", Path.home() / ".config" / "let-us" / "profile.json")
        return profile(a), 0
    return review(a)


if __name__ == "__main__":
    try:
        result, code = run()
    except (ValueError, OSError, subprocess.TimeoutExpired) as error:
        result, code = {"status": "INVALID", "error": str(error)}, 1
    print(json.dumps(result, ensure_ascii=False))
    raise SystemExit(code)
