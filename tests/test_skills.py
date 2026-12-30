"""Offline tests. All files, including simulated homes, stay in the checkout."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/let-us-talk/scripts"
sys.path[:0] = [str(SCRIPTS), str(ROOT / "packaging")]
import bridge
import discover
import build_dist as dist

SECRET = "sk" + "-" + "test" * 10
API = dict(id="api", backend="openai-compat", model="review", key_env="CUSTOM_API_KEY",
           base_url="https://example.org/v1")
LOCAL = dict(id="local", backend="ollama", model="local-model")
CLI = dict(id="audit", backend="cli", agent="codex")
ORCA = dict(id="peer", backend="orca", agent="claude")
MANUAL = dict(id="web", backend="manual")
ROOM = {"host": "current", "partners": [API, LOCAL, CLI, ORCA, MANUAL]}


class Isolated(unittest.TestCase):
    def setUp(self):
        scratch = ROOT / "_scratch"
        scratch.mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.path = self.home / "isolated/room.json"
        self.brief = self.home / "brief.md"
        self.brief.write_text("neutral question", encoding="utf-8")
        self.env = {"PATH": os.environ["PATH"], "HOME": tmp.name, "TMPDIR": tmp.name,
                    "OPENAI_API_KEY": SECRET, "CUSTOM_API_KEY": SECRET}
        for ctx in (patch.dict(os.environ, self.env, clear=True), patch.object(tempfile, "tempdir", tmp.name)):
            ctx.start()
            self.addCleanup(ctx.stop)

    def invoke(self, *args, data=None, code=0):
        p = subprocess.run([sys.executable, "-B", str(SCRIPTS / "bridge.py"), *args],
                           input=json.dumps(data), text=True, capture_output=True, timeout=5, shell=False)
        self.assertNotIn(SECRET, p.stdout + p.stderr)
        self.assertEqual(p.returncode, code, p.stdout + p.stderr)
        return json.loads(p.stdout)


class Discovery(Isolated):
    def test_inventory_only(self):
        data = {"result": {"agents": [{"id": "codex", "name": SECRET}, {"id": SECRET}]}}
        proc = subprocess.CompletedProcess([], 0, json.dumps(data))
        with patch("shutil.which", return_value="/bin/tool"), patch("subprocess.run", return_value=proc) as run, \
                patch("discover.direct", return_value={"models": [{"name": "m:7b"}, {"name": SECRET}]}) as get:
            result = discover.discover()
        self.assertNotIn(SECRET[:10], json.dumps(result))
        self.assertEqual(result["providers"]["openai"], {"configured": True})
        self.assertEqual(result["providers"]["deepseek"], {"configured": False})
        self.assertEqual(result["orca"]["agents"], ["codex"])
        self.assertEqual(result["ollama"]["models"], ["m:7b"])
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0], ["orca", "agent", "installed", "--json"])
        self.assertFalse(run.call_args.kwargs["shell"])
        self.assertNotIn("OPENAI_API_KEY", run.call_args.kwargs["env"])
        self.assertLessEqual(get.call_args.args[1], 0.8)

    def test_no_installs_or_service(self):
        with patch("shutil.which", return_value=None), patch("subprocess.run") as run, \
                patch("discover.direct", side_effect=TimeoutError(SECRET)):
            result = discover.discover()
        run.assert_not_called()
        self.assertIsNone(result["ollama"]["models"])
        self.assertEqual(result["cli"], [])
        self.assertFalse(result["orca"]["installed"])

    def test_bad_orca_output(self):
        for err in (ValueError(SECRET), subprocess.TimeoutExpired(SECRET, 1)):
            with patch("subprocess.run", side_effect=err):
                self.assertIsNone(discover.installed())


class Room(Isolated):
    def test_round_trip_reset(self):
        self.invoke("room", "save", "--config", self.path, data=ROOM)
        self.assertEqual(self.invoke("--config", self.path, "room", "show"), bridge.resolve_talk(ROOM))
        self.assertEqual(self.path.stat().st_mode & 0o077, 0)
        self.invoke("room", "--config", self.path, "reset")
        self.assertFalse(self.path.exists())
        self.assertFalse((self.home / ".config").exists())

    def test_default_location_in_fake_home(self):
        self.invoke("room", "save", data=ROOM)
        self.assertTrue((self.home / ".config/let-us/profile.json").is_file())
        self.invoke("room", "reset")

    def test_unsafe_config(self):
        for p in [dict(API, api_key=SECRET), dict(API, model=SECRET), dict(API, base_url="http://example.org"),
                  dict(API, base_url="https://example.org/?key=x"), dict(API, key_env="PATH"),
                  dict(CLI, agent="sh"), dict(CLI, model="--unsafe"), dict(CLI, args=["whoami"]),
                  dict(ORCA, dispatch="abc;id")]:
            with self.assertRaises(ValueError):
                bridge.validate(dict(ROOM, partners=[p]))
        self.invoke("room", "save", "--config", self.path, data=dict(ROOM, partners=[API, API]), code=2)
        self.assertFalse(self.path.exists())

    def test_dry_run_all_and_selection(self):
        bridge.save(self.path, ROOM)
        args = ["ask", "--config", self.path, "--brief-file", self.brief, "--dry-run"]
        output = self.invoke(*args)
        self.assertEqual(len(output), 5)
        self.assertNotIn("neutral question", json.dumps(output))
        self.assertEqual(output[0]["url"], API["base_url"] + "/chat/completions")
        self.assertTrue(output[1]["url"].endswith("/api/chat"))
        self.assertIn("read-only", output[2]["argv"])
        self.assertIn("worker-start", output[3]["argv"])
        self.assertEqual(output[4]["status"], "plan")
        self.assertEqual(len(self.invoke(*args, "--to", "local", "--to", "api")), 2)
        self.invoke(*args, "--to", "unknown", code=2)
        self.invoke(*args, "--timeout", "nan", code=2)
        self.invoke(*args, "--bad-option", SECRET, code=2)

    def test_single_model_and_host_exclusion(self):
        bridge.save(self.path, dict(ROOM, host="audit", partners=[CLI, MANUAL]))
        args = ["ask", "--config", self.path, "--brief-file", self.brief]
        result, = self.invoke(*args)
        self.assertEqual(result["status"], "handoff")
        self.assertIn("neutral question", result["card"])
        self.assertNotIn("answer", result)
        self.invoke(*args, "--to", "audit", code=2)
        self.brief.write_text(SECRET)
        self.invoke(*args, code=2)

    def test_partial_failure_preserves_handoff(self):
        bridge.save(self.path, dict(ROOM, partners=[dict(API, key_env="ABSENT_API_KEY"), MANUAL]))
        out = self.invoke("ask", "--config", self.path, "--brief-file", self.brief, code=1)
        self.assertEqual([r["status"] for r in out], ["error", "handoff"])

    def test_no_unrelated_reset(self):
        self.invoke("room", "reset", "--config", self.brief, code=2)
        self.assertTrue(self.brief.exists())


class Adapters(Isolated):
    def test_http(self):
        for p in (API, LOCAL):
            msg = {"content": "evidence " + SECRET}
            data = {"choices": [{"message": msg}], "model": "actual"} if p is API else {"message": msg}
            with patch("bridge.direct", return_value=data) as request:
                out = bridge.ask(p, "topic", 3, False)
            req, timeout = request.call_args.args
            self.assertEqual(timeout, 3)
            self.assertEqual(req.get_method(), "POST")
            self.assertEqual(bool(req.get_header("Authorization")), p is API)
            body = json.loads(req.data)
            self.assertFalse(body["stream"])
            self.assertNotIn("tools", body)
            self.assertIn("topic", body["messages"][0]["content"])
            self.assertNotIn(SECRET, json.dumps(out))
            self.assertEqual(out["identity"], "provider-reported" if p is API else "configured")
            if p is API:
                self.assertEqual(out["model"], "actual")

    def test_block_redirects_and_proxy(self):
        handler = discover.NoRedirect()
        self.assertIsNone(handler.redirect_request(None, None, 302, "", {}, "https://example.org"))
        with patch("urllib.request.build_opener") as opener:
            opener.return_value.open.return_value.__enter__.return_value.read.return_value = b'{}'
            discover.direct("http://127.0.0.1", 0.2)
            self.assertEqual(opener.call_args.args[0].proxies, {})
            self.assertIsInstance(opener.call_args.args[1], discover.NoRedirect)

    def test_failures_never_echo(self):
        for err in [TimeoutError(SECRET), urllib.error.HTTPError(SECRET, 401, SECRET, {}, None),
                    urllib.error.URLError(SECRET), ValueError(SECRET)]:
            with patch("bridge.direct", side_effect=err):
                out = bridge.ask(API, "topic", 1, False)
            self.assertNotIn(SECRET, str(out))
            self.assertIn("fallback", out)
            self.assertEqual(out["status"], "error")
        for reply in [{}, {"message": {"content": ""}}, {"message": {"content": "ok", "tool_calls": [1]}}]:
            with patch("bridge.direct", return_value=reply):
                self.assertEqual(bridge.ask(LOCAL, "topic", 1, False)["status"], "error")

    def test_cli_whitelist_and_stdin(self):
        for name, flag in [("claude", "--tools"), ("gemini", "--policy"), ("codex", "read-only")]:
            proc = subprocess.CompletedProcess([], 0, "review " + SECRET, SECRET)
            with patch("subprocess.run", return_value=proc) as run:
                out = bridge.ask(dict(CLI, agent=name), "$(ignored)", 2, False)
            cmd, = run.call_args.args
            opts = run.call_args.kwargs
            self.assertIn(flag, cmd)
            self.assertNotIn("$(ignored)", cmd)
            self.assertIn("$(ignored)", opts["input"])
            self.assertNotIn("CUSTOM_API_KEY", opts["env"])
            self.assertEqual(opts["timeout"], 2)
            self.assertFalse(opts["shell"])
            self.assertNotIn(SECRET, str(out))
            self.assertEqual(out["identity"], "unverified")
            self.assertFalse(Path(opts["cwd"]).exists())

    def test_cli_timeout_and_errors(self):
        for exc in (FileNotFoundError(SECRET), subprocess.TimeoutExpired(SECRET, 1)):
            with patch("subprocess.run", side_effect=exc):
                out = bridge.ask(CLI, "a", 1, False)
            self.assertEqual(out["status"], "error")
            self.assertNotIn(SECRET, str(out))
        with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 1, SECRET, SECRET)):
            self.assertNotIn(SECRET, str(bridge.ask(CLI, "a", 1, False)))

    def test_no_dispatch(self):
        with patch("subprocess.run") as run, patch("bridge.direct") as http:
            out = bridge.ask(dict(ORCA, dispatch="latest"), "question", 1, False)
            self.assertIn("dispatch:latest", out["argv"])
            self.assertIn("send", out["argv"])
            self.assertEqual(out["status"], "suggestion")
            for partner in ROOM["partners"]:
                bridge.ask(partner, "topic", 3, True)
            run.assert_not_called()
            http.assert_not_called()


class Packaging(Isolated):
    def test_build_and_repeat(self):
        path = self.home / "workbuddy.zip"
        dist.build(ROOT, path)
        first = path.read_bytes()
        dist.build(ROOT, path)
        self.assertEqual(first, path.read_bytes())
        with zipfile.ZipFile(path) as archive:
            self.assertEqual(len(archive.namelist()), 3)
            entry = archive.read("let-us-talk/SKILL.md").decode()
            fields, body = dist.parse(entry, "let-us-talk", True)
            self.assertEqual(len(fields["examples_zh"]), 3)
            self.assertIn("MCP", body)
            self.assertIn("单模型", body)
            for name in archive.namelist():
                self.assertNotIn("scripts/", archive.read(name).decode())
        with zipfile.ZipFile(path, "a") as archive:
            archive.writestr("unexpected.py", "pass")
        with self.assertRaises(ValueError):
            dist.verify(path, dist.files(ROOT))

    def test_validation_rejects_bad_yaml_and_slugs(self):
        for slug in ["X", "a--b", "a-", "-a", "x" * 65]:
            with self.assertRaises(ValueError):
                dist.parse('---\nname: ' + slug + '\ndescription: "ok"\n---\nbody', slug)
        for bad in ['name: a\nname: b', 'bad: [', 'bad: "unterminated', 'name: a\n  title: b',
                    'description: >-', 'examples_zh:\n  - ']:
            with self.assertRaises(ValueError):
                dist.yaml_fields(bad)

    def test_all_sources_and_privacy(self):
        self.assertEqual(len(dist.validate_sources(ROOT)), 4)
        work_zip = self.home / "let-us-work.zip"
        dist.build(ROOT, work_zip, "let-us-work")
        with zipfile.ZipFile(work_zip) as archive:
            self.assertEqual(len(archive.namelist()), 3)
            fields, _ = dist.parse(archive.read("let-us-work/SKILL.md").decode(), "let-us-work", True)
            self.assertEqual(len(fields["examples_zh"]), 3)
        for sample in [SECRET, "/" + "Users/" + "example", "192." + "168.1.2",
                       "db." + "internal", "--host " + "sample-v2", "api_key" + "=abcdefghijklmnop"]:
            with self.assertRaises(ValueError):
                dist.public(sample, "test")


if __name__ == "__main__":
    unittest.main()
