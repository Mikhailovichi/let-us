"""Exercise the offline checkout, including Git and SQLite process boundaries."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/webhook-replay"
ASSETS = ROOT / "assets"
DIAGRAMS = (ASSETS / "architecture.svg", ASSETS / "architecture-zh.svg")
ANIMATIONS = (ASSETS / "workflow-en.gif", ASSETS / "workflow-zh.gif")


class OfflineDemo(unittest.TestCase):
    def test_crash_replay_and_merge(self):
        proc = subprocess.run(
            [sys.executable, "-B", "examples/webhook-replay/run_demo.py", "--json"],
            cwd=ROOT, capture_output=True, encoding="utf-8", timeout=20,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertIs(result["decision_brief"]["authorized"], False)
        self.assertEqual(len(result["decision_brief"]["sections"]), 6)
        self.assertIs(result["initial_tests_passed"], True)
        self.assertEqual(result["initial_replay"]["balance"], 200)
        self.assertEqual(result["initial_receipt"]["verdict"], "FAIL")
        for key in ("initial_replay", "atomic_replay", "final_replay"):
            self.assertNotEqual(result[key]["crash_exit"], 0)
        for key in ("atomic_replay", "final_replay"):
            self.assertEqual(result[key]["balance"], 100)
            self.assertEqual(result[key]["repeat_balance"], 100)
            self.assertIs(result[key]["conflict_rejected"], True)

        passed = result["pass_receipt"]
        self.assertEqual(passed["verdict"], "PASS")
        self.assertNotEqual(passed["author_session_id"], passed["reviewer_session_id"])
        self.assertNotEqual(passed["candidate_sha"], result["initial_receipt"]["candidate_sha"])
        self.assertEqual(result["verified"]["status"], "VALID")
        self.assertEqual(result["verified"]["candidate_sha"], passed["candidate_sha"])
        self.assertEqual(result["after_sneaky_commit"]["status"], "STALE")
        self.assertIn("candidate_sha", result["after_sneaky_commit"]["changed"])
        self.assertEqual(result["unauthorized_merge"]["error"], "authorization_required")

        fresh = result["final_receipt"]
        self.assertEqual(fresh["verdict"], "PASS")
        self.assertNotEqual(fresh["candidate_sha"], passed["candidate_sha"])
        self.assertEqual(fresh["contract_sha256"], passed["contract_sha256"])
        self.assertEqual(result["final_merge"]["status"], "merged")
        self.assertEqual(result["final_merge"]["parents"],
                         [passed["base_sha"], fresh["candidate_sha"]])
        self.assertIs(result["final_tests_passed"], True)

    def test_workflow_diagrams(self):
        for path, language in zip(DIAGRAMS, ("en", "zh-CN")):
            with self.subTest(file=path.name):
                svg = ET.parse(path).getroot()
                self.assertEqual(svg.tag, "{http://www.w3.org/2000/svg}svg")
                self.assertEqual(svg.get("viewBox"), "0 0 960 360")
                self.assertEqual(svg.get("{http://www.w3.org/XML/1998/namespace}lang"), language)
                self.assertNotRegex(" ".join(svg.itertext()), r"(?i)\b(sha|worktree|stale|sqlite)\b")

    def test_workflow_animations(self):
        for path in ANIMATIONS:
            with self.subTest(file=path.name):
                gif = path.read_bytes()
                self.assertTrue(gif.startswith(b"GIF89a"))
                self.assertTrue(gif.endswith(b";"))
                self.assertEqual(int.from_bytes(gif[6:8], "little"), 920)
                self.assertEqual(int.from_bytes(gif[8:10], "little"), 520)
                self.assertIn(b"NETSCAPE2.0\x03\x01\x00\x00\x00", gif)
                self.assertGreaterEqual(gif.count(b"\x21\xf9\x04"), 2)
                self.assertGreaterEqual(len(gif), 150_000)
                self.assertLessEqual(len(gif), 450_000)

    def test_no_private_paths(self):
        for path in (*DIAGRAMS, *ANIMATIONS,
                     EXAMPLE / "decision-brief.md", EXAMPLE / "run_demo.py", Path(__file__)):
            with self.subTest(file=path.name):
                data = path.read_bytes()
                for folder in (b"Users", b"home", b"private/var", b"Volumes"):
                    self.assertNotIn(b"/" + folder + b"/", data)
                self.assertNotIn(b"C:" + b"\\Users" + b"\\", data)
