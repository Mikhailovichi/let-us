#!/usr/bin/env python3
"""Resolve the two Codex roles for one Orca Run or Task without starting a worker."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path


DEFAULTS = Path(__file__).resolve().parents[1] / "roles.json"
ROLES = ("executor", "reviewer")
TIERS = ("default", "priority")
SURFACES = ("chat", "terminal")


def check_chat(worktree, role):
    if role["surface"] != "chat":
        raise ValueError("the resolved role requires a terminal")
    cwd = str(worktree.resolve(strict=True))
    with subprocess.Popen(
        [shutil.which("codex"), "app-server", "--listen", "stdio://"], cwd=cwd,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8",
    ) as server:
        def request(method, params, request_id=None):
            message = {"method": method, "params": params}
            if request_id is not None:
                message["id"] = request_id
            server.stdin.write(json.dumps(message) + "\n")
            server.stdin.flush()
            if request_id is None:
                return
            for line in server.stdout:
                reply = json.loads(line)
                if reply.get("id") == request_id:
                    if "error" in reply:
                        raise ValueError(f"{method}: {reply['error']['message']}")
                    return reply["result"]
            raise ValueError(f"no Codex response to {method}")

        timeout = threading.Timer(15, server.kill)
        timeout.start()
        try:
            request("initialize", {"clientInfo": {"name": "orca_flow", "version": "1"},
                                   "capabilities": {"experimentalApi": True}}, 1)
            request("initialized", {})
            thread = request("thread/start", {
                "cwd": cwd, "ephemeral": True, "model": role["model"],
                "config": {"model_reasoning_effort": role["effort"]},
            }, 2)
        finally:
            server.stdin.close()
            try:
                server.wait(timeout=5)
            finally:
                timeout.cancel()
                if server.poll() is None:
                    server.kill()
    if (thread.get("model"), thread.get("reasoningEffort")) != (role["model"], role["effort"]):
        raise ValueError("Codex did not accept the requested chat model and effort")
    if "serviceTier" not in thread:
        raise ValueError("Codex did not report a chat service tier")
    actual = thread["serviceTier"] or "default"
    if actual != role["service_tier"]:
        raise ValueError(f"chat inherits {actual}, role requires {role['service_tier']}. No worker started")


def resolve(base, args):
    codex = shutil.which("codex")
    launch = ["codex"]
    if not codex and sys.platform == "darwin" and Path("/opt/homebrew/bin/codex").is_file():
        os.environ["PATH"] = "/opt/homebrew/bin:" + os.environ.get("PATH", os.defpath)
        codex = shutil.which("codex")
        launch.insert(0, 'PATH="/opt/homebrew/bin:$PATH"')
    if not codex:
        raise ValueError("Codex CLI not found on the execution host")
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    catalogs = {}
    plan = {}
    for role in ROLES:
        settings = base[role]
        requested = getattr(args, role + "_model")
        model = requested or settings["model"]
        effort = getattr(args, role + "_effort") or settings["effort"]
        tier = getattr(args, role + "_tier") or args.tier or settings["service_tier"]
        surface = getattr(args, role + "_surface") or args.surface or settings.get("surface", "chat")
        profile = settings.get("profile")
        candidate = settings.get("profile_if_present")
        if candidate and (home / f"{candidate}.config.toml").is_file():
            profile = candidate
        if surface not in SURFACES or tier not in TIERS or not all(
            re.fullmatch(r"[\w./-]+", value) for value in (model, effort, profile or "none")
        ):
            raise ValueError(f"{role}: invalid launch settings")
        options = ["-p", profile] if profile else []
        if profile not in catalogs:
            raw = subprocess.check_output([codex, *options, "debug", "models"], encoding="utf-8", timeout=30)
            catalogs[profile] = {entry["slug"]: entry for entry in json.loads(raw)["models"]}
        entry = catalogs[profile].get(model)
        if entry is None and not args.base and not requested and model == "codex/gpt-6.3-astra":
            entry = catalogs[profile].get("gpt-6.3-astra")
            if entry is not None:
                model = entry["slug"]
        if entry is None:
            raise ValueError(f"{role}: model {model} is absent from the Codex catalog")
        if effort not in {level["effort"] for level in entry["supported_reasoning_levels"]}:
            raise ValueError(f"{role}: {model} does not advertise {effort} effort")
        tiers = {item["id"] for item in entry.get("service_tiers") or []}
        if tier == "priority" and tier not in tiers and "fast" not in (entry.get("additional_speed_tiers") or []):
            raise ValueError(f"{role}: {model} does not advertise Fast")
        command = [*launch, *options, "--model", model, "-c", f"model_reasoning_effort={effort}",
                   "-c", f"service_tier={tier}"]
        plan[role] = dict(agent="codex", model=model, effort=effort, service_tier=tier,
                          profile=profile, surface=surface)
        if model in ("codex/gpt-6.3-astra", "gpt-6.3-astra"):
            window = entry.get("context_window")
            plan[role]["catalog_window"] = window
            if not window or window < 512000:
                plan[role]["window_warning"] = "Astra catalog below 512k or unknown. Check Magpie sync before launch."
        if surface == "chat" and not profile:
            plan[role]["worker_args"] = ["--agent", "codex", "--model", model, "--effort", effort]
        else:
            plan[role]["surface"] = "terminal"
            plan[role]["command"] = " ".join(command)
            if surface == "chat":
                plan[role]["reason"] = f"Codex profile {profile} requires a terminal"
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, help="existing Run plan for a Task override")
    parser.add_argument("--tier", choices=TIERS, help="set both tiers before role-specific overrides")
    parser.add_argument("--surface", choices=SURFACES, help="preferred Orca interface for both roles")
    parser.add_argument("--check-chat", choices=ROLES, help="verify native chat settings without sending a prompt")
    parser.add_argument("--worktree", type=Path, help="worker directory for --check-chat (default: current)")
    for role in ROLES:
        parser.add_argument(f"--{role}-model")
        parser.add_argument(f"--{role}-effort")
        parser.add_argument(f"--{role}-tier", choices=TIERS)
        parser.add_argument(f"--{role}-surface", choices=SURFACES)
    parser.add_argument("--save", type=Path, help="save a new plan without overwriting an existing plan")
    args = parser.parse_args()
    if args.worktree and not args.check_chat:
        parser.error("--worktree requires --check-chat")
    try:
        plan = resolve(json.loads((args.base or DEFAULTS).read_text(encoding="utf-8-sig")), args)
        if args.check_chat:
            check_chat(args.worktree or Path.cwd(), plan[args.check_chat])
        output = json.dumps(plan, indent=2)
        if args.save:
            args.save.parent.mkdir(parents=True, exist_ok=True)
            with args.save.open("x", encoding="utf-8") as stream:
                stream.write(output + "\n")
        print(output)
    except (KeyError, ValueError, OSError, subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
