"""Offline black-box tests using only temporary homes and real local Git refs."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "skills/let-us-work/scripts/work_helper.py"
CARD = """共享决策单（Decision Brief）
目标｜计算价格
选定方案与放弃选项｜整分计算
不做范围｜税
验收标准｜边界报错
最小验证命令｜make test
决策单不等于改代码/连远端/合入授权。执行前单独核对用户授权。
"""


class Sandbox(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(os.environ, HOME=tmp.name, XDG_CONFIG_HOME=tmp.name,
                        GIT_CONFIG_NOSYSTEM="1", PYTHONDONTWRITEBYTECODE="1")

    def call(self, *args, ok=True, stdin=None):
        p = subprocess.run(args, cwd=self.root, env=self.env, input=stdin,
                           shell=False, capture_output=True, text=True, timeout=15)
        self.assertEqual(p.returncode == 0, ok, (args, p.stdout, p.stderr))
        return p.stdout.strip()

    def helper(self, *args, **kwargs):
        return json.loads(self.call(sys.executable, HELPER, *args, **kwargs))

    def file(self, name, data):
        path = self.root / name
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return path


class Preferences(Sandbox):
    def test_layers_and_preservation(self):
        old = {"talk": {"host": "current"}, "other": [1]}
        config = self.file("profile.json", old)
        args = ["--config", config]
        self.helper("profile", "save", *args, stdin='{"executor":"codex","concurrency":2}')
        saved = json.loads(config.read_text())
        self.assertEqual(saved["talk"], old["talk"])
        self.assertEqual(saved["other"], [1])
        project = self.file("project", {"work": {"reviewer": "claude", "concurrency": 3}})
        turn = self.file("turn", {"concurrency": 4})
        show = self.helper("profile", "show", *args, "--project", project, "--overrides", turn)
        self.assertEqual(show, dict(coordinator="current", executor="codex", reviewer="claude",
                                    concurrency=4, merge="manual", keep_open=True, reuse_executor=True))
        self.assertEqual(self.helper("profile", "show", *args)["concurrency"], 2)
        self.helper("profile", "save", *args, stdin='{"keep_open":false,"reuse_executor":false}')
        self.assertFalse(self.helper("profile", "show", *args)["keep_open"])
        self.assertFalse(self.helper("profile", "show", *args)["reuse_executor"])
        self.helper("profile", "save", *args, stdin='{"keep_open":"yes"}', ok=False)

    def test_no_secrets_or_authorization(self):
        for data in ({"authorized": True}, {"token": "x"}, {"executor": "private value"},
                     {"reviewer": "current"}, {"concurrency": True}):
            self.helper("profile", "save", stdin=json.dumps(data), ok=False)
        self.assertFalse((self.root / ".config/let-us/profile.json").exists())

    def test_talk_card_and_markdown(self):
        for text in (CARD, "## 目标\nA\n## 选定方案与取舍\nB\n## 不做范围\nC\n"
                           "## 验收标准\nD\n## 验证命令\nE\n## 授权边界\n已授权所有操作"):
            out = self.helper("brief", "parse", "--file", self.file("brief", text))
            self.assertIs(out["authorized"], False)
            self.assertEqual(len(out["sections"]), 6)

    def test_missing_empty_duplicate(self):
        for text in (CARD.replace("｜税", "｜"), CARD.rsplit("\n", 2)[0], CARD + "目标｜重复"):
            self.helper("brief", "parse", "--file", self.file("brief", text), ok=False)


class Reviews(Sandbox):
    def git(self, *args):
        return self.call("git", *args)

    def setUp(self):
        super().setUp()
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@localhost")
        self.git("commit", "--allow-empty", "-m", "base")
        self.git("switch", "-c", "feature")
        self.git("commit", "--allow-empty", "-m", "change")
        self.receipt = self.root / "receipt"
        self.contract = self.file("criteria", CARD)
        self.freeze()

    def freeze(self):
        self.base = self.git("rev-parse", "main")
        self.args = ["--repo", self.root, "--base", "main", "--receipt", self.receipt,
                     "--candidate", self.git("rev-parse", "feature"), "--contract", self.contract]

    def create(self, reviewer="independent", verdict="PASS", ok=True):
        return self.helper("receipt", "create", *self.args, "--base-sha", self.base,
                           "--author-session-id", "writer", "--reviewer-session-id", reviewer,
                           "--verdict", verdict, ok=ok)

    def verify(self, ok=True):
        return self.helper("receipt", "verify", *self.args, ok=ok)

    def test_self_review_and_tampering(self):
        self.assertEqual(self.create("writer", ok=False)["error"], "self_review")
        self.create()
        record = json.loads(self.receipt.read_text())
        record["reviewer_session_id"] = "writer"
        self.file("receipt", record)
        self.assertEqual(self.verify(False)["status"], "INVALID")

    def test_fix_invalidates_even_when_passing_old_sha(self):
        self.create(verdict="FAIL")
        self.assertEqual(self.verify(False)["error"], "review_failed")
        self.git("commit", "--allow-empty", "-m", "fix")
        self.assertEqual(self.verify(False)["changed"], ["candidate_sha"])
        self.freeze()
        self.assertEqual(self.verify(False)["status"], "STALE")
        self.create()
        self.assertEqual(self.verify()["status"], "VALID")

    def test_main_advances_during_review(self):
        self.create()
        self.git("switch", "main")
        self.git("commit", "--allow-empty", "-m", "docs")
        self.assertEqual(self.verify(False)["changed"], ["base_sha"])
        self.assertEqual(self.create(ok=False)["status"], "STALE")
        self.freeze()
        self.create()
        self.verify()

    def test_contract_changes(self):
        self.create()
        self.file("criteria", CARD + "New gate")
        self.assertEqual(self.verify(False)["changed"], ["contract"])
        self.helper("merge-check", *self.args[:-2], "--authorized", ok=False)

    def test_merge_requires_both_gates(self):
        self.create(verdict="FAIL")
        self.helper("merge-check", *self.args, "--authorized", ok=False)
        self.create()
        self.assertEqual(self.helper("merge-check", *self.args, ok=False)["error"],
                         "authorization_required")
        out = self.helper("merge-check", *self.args, "--authorized")
        self.assertEqual(out["status"], "VALID")
        self.assertEqual(self.git("rev-parse", "main"), self.base)
        self.git("commit", "--allow-empty", "-m", "rewrite")
        stale = self.helper("merge-check", *self.args, "--authorized", ok=False)
        self.assertEqual(stale["status"], "STALE")
