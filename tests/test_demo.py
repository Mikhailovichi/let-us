"""Exercise the offline checkout, including Git and SQLite process boundaries."""
import base64
import json
from pathlib import Path
import struct
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/webhook-replay"
ASSETS = ROOT / "assets"
HERO_IMAGES = (ASSETS / "hero-en.png", ASSETS / "hero-zh.png")
HERO_SVGS = tuple(path.with_suffix(".svg") for path in HERO_IMAGES)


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

    def test_hero_visuals(self):
        for path in HERO_IMAGES:
            with self.subTest(file=path.name):
                png = path.read_bytes()
                self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"))
                self.assertEqual(struct.unpack_from(">II", png, 16), (2240, 1280))
                self.assertTrue(png.endswith(b"IEND\xaeB`\x82"))
                self.assertGreaterEqual(len(png), 80_000)
                self.assertLessEqual(len(png), 320_000)

    def test_self_contained_motion(self):
        ns = "{http://www.w3.org/2000/svg}"
        for path in HERO_SVGS:
            with self.subTest(file=path.name):
                root = ET.parse(path).getroot()
                self.assertEqual(root.tag, ns + "svg")
                self.assertEqual(root.get("viewBox"), "0 0 1120 640")
                images = root.findall(".//" + ns + "image")
                self.assertEqual(len(images), 1)
                image = images[0]
                self.assertEqual((image.get("width"), image.get("height")), ("1120", "640"))
                prefix, payload = image.get("href", "").split(",", 1)
                self.assertEqual(prefix, "data:image/png;base64")
                self.assertEqual(base64.b64decode(payload, validate=True),
                                 path.with_suffix(".png").read_bytes())

                css = root.findtext(ns + "style", "")
                self.assertIn("@media (prefers-reduced-motion: no-preference)", css)
                self.assertIn("10.5s linear infinite", css)
                self.assertNotRegex(css, r"(?i)@import|https?:|url\(\s*[^#]")
                stage = root.find(f"{ns}g[@class='stage']")
                self.assertIsNotNone(stage)
                self.assertEqual(stage.get("display"), "none")
                ids = {node.get("id") for node in root.iter() if node.get("id")}
                for node in root.iter():
                    self.assertNotIn(node.tag.split("}")[-1].lower(), ("script", "foreignobject"))
                    for key, value in node.attrib.items():
                        attr = key.split("}")[-1].lower()
                        self.assertFalse(attr.startswith("on"))
                        if attr == "href" and node is not image:
                            self.assertTrue(value.startswith("#"))
                            self.assertIn(value[1:], ids)
                        elif attr != "href":
                            self.assertNotRegex(value, r"(?i)https?:|url\(\s*[^#]")

    def test_no_private_paths(self):
        for path in (*HERO_IMAGES, *HERO_SVGS,
                     EXAMPLE / "decision-brief.md", EXAMPLE / "run_demo.py", Path(__file__)):
            with self.subTest(file=path.name):
                data = path.read_bytes()
                for folder in (b"Users", b"home", b"private/var", b"Volumes"):
                    self.assertNotIn(b"/" + folder + b"/", data)
                self.assertNotIn(b"C:" + b"\\Users" + b"\\", data)
