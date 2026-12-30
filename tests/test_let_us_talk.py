"""Offline checks for the shared profile and the development handoff."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / "skills/let-us-talk"
BRIDGE = SKILL / "scripts/bridge.py"
SECRET = "test" + "-credential-123456"
PEER = {"id": "peer", "agent": "codex", "backend": "orca", "model": "review",
        "effort": "high", "role": "找反例"}
ROOM = {"host": {"agent": "current"}, "advisers": [PEER]}


class Talk(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=SKILL)
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.profile = self.home / ".config/let-us/profile.json"
        self.legacy = self.home / ".config/let-us-talk/room.json"
        self.brief = self.home / "brief"
        self.brief.write_text("private body", encoding="utf-8")
        self.plan = ["ask", "--brief-file", self.brief, "--dry-run"]

    def invoke(self, *args, data=None, code=0):
        result = subprocess.run([sys.executable, "-B", BRIDGE, *args], input=json.dumps(data),
                                env={"HOME": str(self.home), "PATH": os.environ["PATH"],
                                     "OPENAI_API_KEY": SECRET, "TMPDIR": str(self.home)},
                                capture_output=True, text=True, timeout=5)
        self.assertNotIn(SECRET, result.stdout + result.stderr)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def write(self, path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_preserve_shared_blocks(self):
        shared = {"schema_version": 1, "work": {"workers": ["worker"]},
                  "discovery": {"cli": ["codex"]}, "future": [1, 2]}
        self.write(self.profile, shared)
        self.invoke("room", "save", data={"talk": ROOM, "work": {}})
        actual = json.loads(self.profile.read_text())
        self.assertEqual(actual.pop("talk"), self.invoke("room", "show"))
        self.assertEqual(actual, shared)
        self.assertFalse(self.profile.stat().st_mode & 0o077)
        self.invoke("room", "reset")
        self.assertEqual(json.loads(self.profile.read_text()), shared)
        self.write(self.profile, {"schema_version": 2, "work": {}})
        self.invoke("room", "save", data=ROOM, code=2)
        self.assertEqual(json.loads(self.profile.read_text())["schema_version"], 2)

    def test_legacy_read_and_reset(self):
        old = {"host": "current", "partners": [PEER]}
        self.write(self.legacy, old)
        self.assertEqual(self.invoke("room", "show")["advisers"], [PEER])
        self.assertFalse(self.profile.exists())
        isolated = self.home / "other"
        self.assertEqual(self.invoke("--config", isolated, "room", "show")["status"], "not configured")
        self.invoke("room", "save", data=old)
        self.assertEqual(json.loads(self.profile.read_text())["schema_version"], 1)
        self.invoke("room", "reset")
        self.assertEqual(self.invoke("room", "show")["status"], "not configured")
        self.assertEqual(json.loads(self.legacy.read_text()), old)

    def test_four_layers(self):
        self.invoke("room", "save", data=dict(ROOM, orca_room={"prefix": "个人·"}))
        project = self.write(self.home / "project", {"talk": {"orca_room": {"prefix": "项目·"}}})
        turn = self.write(self.home / "turn", {"orca_room": {"prefix": "当轮·"}})
        for flags, prefix in [([], "个人·"), (["--project", project], "项目·"),
                              (["--project", project, "--overrides", turn], "当轮·")]:
            plan, = self.invoke(*self.plan, *flags)
            self.assertIn(prefix + "peer", plan["argv"])
            self.assertIn("--keep-open", plan["argv"])
        self.assertEqual(self.invoke("room", "show")["orca_room"]["prefix"], "个人·")

    def test_orca_plans(self):
        self.invoke("room", "save", data=ROOM)
        plan, = self.invoke(*self.plan, "--topic", "退款")
        args = plan["argv"]
        self.assertEqual(args[:3], ["orca", "orchestration", "worker-start"])
        self.assertIn("--keep-open", args)
        self.assertEqual(args[args.index("--display-name") + 1], "聊一下·退款")
        self.assertNotIn("private body", str(plan) + self.profile.read_text())
        self.assertNotIn("退款", self.profile.read_text())
        peer = dict(PEER, dispatch="ctx_latest")
        turn = self.write(self.home / "turn", {"advisers": [peer]})
        plan, = self.invoke(*self.plan, "--overrides", turn)
        self.assertEqual(plan["argv"][:5], ["orca", "orchestration", "send", "--to", "dispatch:ctx_latest"])
        self.assertIn("最新回执", plan["receipt_note"])
        self.write(turn, {"advisers": [peer], "orca_room": {"reuse_per_work": False}})
        plan, = self.invoke(*self.plan, "--overrides", turn)
        self.assertIn("worker-start", plan["argv"])

    def test_sensitive_input(self):
        for bad in (dict(ROOM, host={"agent": SECRET}), dict(ROOM, orca_room={"prefix": SECRET}),
                    dict(ROOM, advisers=[dict(PEER, role=SECRET)]), dict(ROOM, api_key=SECRET),
                    dict(ROOM, brief="private body"), dict(ROOM, approval=True)):
            self.invoke("room", "save", data=bad, code=2)
            self.assertFalse(self.profile.exists())
        self.invoke("room", "save", data=ROOM)
        self.invoke(*self.plan, "--topic", SECRET, code=2)
        self.brief.write_text(SECRET)
        self.invoke(*self.plan, code=2)
        self.assertNotIn(SECRET, self.profile.read_text())

    def test_decision_brief(self):
        entry = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(entry.splitlines()), 70)
        for source in (entry, (SKILL / "references/protocol.md").read_text(encoding="utf-8")):
            for word in ("共享决策单", "Decision Brief", "目标", "选定方案", "放弃选项", "不做范围",
                         "验收标准", "最小验证命令", "决策单不等于改代码/连远端/合入授权", "let-us-work"):
                self.assertIn(word, source)
