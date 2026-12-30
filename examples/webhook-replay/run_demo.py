"""Offline payment replay demo. All Git writes target a disposable repository."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / "skills/let-us-work/scripts/work_helper.py"
BRIEF = Path(__file__).with_name("decision-brief.md").resolve()
PYTHON = (sys.executable, "-B")

# The two versions differ by exactly one line. BEGIN IMMEDIATE serializes writers
# before the duplicate check. Amounts in this toy ledger are whole dollars.
ATOMIC = '''from contextlib import closing
import sqlite3
import sys


def credit(path, event_id, amount, pause=False):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS account (balance INTEGER NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS processed_events "
                   "(event_id TEXT PRIMARY KEY, amount INTEGER NOT NULL)")
        db.execute("BEGIN IMMEDIATE")
        db.execute("INSERT INTO account SELECT 0 WHERE NOT EXISTS (SELECT 1 FROM account)")
        previous = db.execute("SELECT amount FROM processed_events WHERE event_id = ?",
                              (event_id,)).fetchone()
        if previous:
            if previous[0] != amount:
                raise ValueError("amount mismatch")
            return
        db.execute("UPDATE account SET balance = balance + ?", (amount,))
        if pause:
            input("credited\\n")
        db.execute("INSERT INTO processed_events VALUES (?, ?)", (event_id, amount))


if __name__ == "__main__":
    try:
        credit(sys.argv[1], sys.argv[2], int(sys.argv[3]), "--pause" in sys.argv)
    except ValueError as error:
        sys.exit(str(error))
'''
SPLIT = ATOMIC.replace("        if pause:", "        db.commit()\n        if pause:")

UNIT_TESTS = '''from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path

from handler import credit


class Payments(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "ledger.db"
        credit(self.path, "first", 100)

    def balance(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT balance FROM account").fetchone()[0]

    def test_retry(self):
        credit(self.path, "first", 100)
        self.assertEqual(self.balance(), 100)

    def test_distinct_events(self):
        credit(self.path, "second", 50)
        self.assertEqual(self.balance(), 150)

    def test_conflict(self):
        with self.assertRaisesRegex(ValueError, "amount mismatch"):
            credit(self.path, "first", 99)
        self.assertEqual(self.balance(), 100)
'''

# Independent process, outside the candidate tree. It only sees the handler's
# CLI and durable ledger. The pipe handshake avoids timing-dependent sleeps.
REVIEWER = r'''
import json
from contextlib import closing
import sqlite3
import subprocess
import sys

path = sys.argv[2]
command = [sys.executable, "-B", sys.argv[1], path, "evt_pay_001"]
with subprocess.Popen([*command, "100", "--pause"], stdin=subprocess.PIPE,
                      stdout=subprocess.PIPE, text=True) as child:
    if child.stdout.readline() != "credited\n":
        raise RuntimeError("handler missed crash checkpoint")
    child.kill()
    child.wait(timeout=3)
    if child.returncode == 0:
        raise RuntimeError("handler exited normally")

def balance():
    with closing(sqlite3.connect(path)) as db:
        return db.execute("SELECT balance FROM account").fetchone()[0]

subprocess.run([*command, "100"], check=True, timeout=3)
after_retry = balance()
subprocess.run([*command, "100"], check=True, timeout=3)
again = balance()
conflict = subprocess.run([*command, "99"], capture_output=True, text=True, timeout=3)
rejected = (conflict.returncode == 1 and conflict.stderr.strip() == "amount mismatch"
            and balance() == after_retry)
print(json.dumps(dict(balance=after_retry, repeat_balance=again, conflict_rejected=rejected,
                      crash_exit=child.returncode)))
'''


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def demo(home, json_mode):
    main, tree = home / "main", home / "candidate"
    env = dict(PATH=os.environ["PATH"], HOME=str(home), TMPDIR=str(home),
               PYTHONUTF8="1", GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
    # Keep Git configuration, credentials, hooks and inherited GIT_DIR out.
    for key in ("SystemRoot", "WINDIR"):
        if key in os.environ:
            env[key] = os.environ[key]

    def run(cwd, *args, expected=0):
        result = subprocess.run(args, cwd=cwd, env=env, capture_output=True,
                                encoding="utf-8", timeout=10)
        require(result.returncode == expected, result.stderr or result.stdout)
        return result.stdout.strip()

    def helper(*args, expected=0):
        return json.loads(run(home, *PYTHON, HELPER, *args, expected=expected))

    def git(repo, *args):
        return run(repo, "git", *args)

    def say(line, color=0):
        if not json_mode:
            if color and sys.stdout.isatty() and "NO_COLOR" not in os.environ:
                line = f"\033[1;{color}m{line}\033[0m"
            print(line, flush=True)

    def commit(source, message):
        (tree / "handler.py").write_text(source, encoding="utf-8")
        git(tree, "add", "handler.py")
        git(tree, "commit", "-qm", message)
        return git(tree, "rev-parse", "HEAD")

    def tests(repo):
        run(repo, *PYTHON, "-m", "unittest", "-v")
        return True

    def refs(sha, receipt_sha=None):
        return ("--repo", main, "--base", "main", "--candidate", sha,
                "--contract", BRIEF, "--receipt", home / ((receipt_sha or sha) + ".json"))

    def review(sha):
        replay = json.loads(run(home, *PYTHON, "-c", REVIEWER,
                                tree / "handler.py", home / (sha + ".db")))
        passed = (replay["balance"] == replay["repeat_balance"] == 100
                  and replay["conflict_rejected"])
        receipt = helper("receipt", "create", *refs(sha), "--base-sha", base,
                         "--candidate-branch", "payment", "--author-session-id", "demo-builder",
                         "--reviewer-session-id", "replay-subprocess",
                         "--verdict", "PASS" if passed else "FAIL")
        say(f'   balance = ${replay["balance"]}  [{receipt["verdict"]} · sha {sha[:6]}]',
            32 if passed else 31)
        return replay, receipt

    report = {}
    say("\n[Sample excerpt]  Let Us Talk", 36)
    say("   Mark first? A crash loses the credit. Pay first? A retry pays twice.")
    say("   Decision: commit event_id + balance in one SQLite transaction.")
    say("\n[Live execution]  Git worktree · SQLite crash replay · SHA receipts", 36)
    brief = report["decision_brief"] = helper("brief", "parse", "--file", BRIEF)
    require(brief["authorized"] is False, "unexpected brief authorization")
    say("0  Decision Brief parsed · authorized: false")

    git(home, "init", "-q", "--template=", str(main))
    git(main, "symbolic-ref", "HEAD", "refs/heads/main")
    git(main, "config", "user.name", "Offline Demo")
    git(main, "config", "user.email", "demo-local")
    (main / "test_payments.py").write_text(UNIT_TESTS, encoding="utf-8")
    git(main, "add", "test_payments.py")
    git(main, "commit", "-qm", "Specify normal payment behavior")
    base = git(main, "rev-parse", "HEAD")
    git(main, "worktree", "add", "-qb", "payment", str(tree))
    buggy = commit(SPLIT, "Credit before recording the event")
    report["initial_tests_passed"] = tests(tree)
    say("1  Isolated worktree · split commits · unit tests green")
    say("2  Kill after credit, before recording evt_pay_001 · replay $100")
    replay, failed = review(buggy)
    report.update(initial_replay=replay, initial_receipt=failed)
    require(replay["balance"] == 200 and failed["verdict"] == "FAIL", "bug not reproduced")

    say("3  Remove the early commit · crash and replay again")
    fixed = commit(ATOMIC, "Commit the event and balance together")
    replay, passed = review(fixed)
    report.update(atomic_replay=replay, pass_receipt=passed)
    verified = report["verified"] = helper("receipt", "verify", *refs(fixed))
    require(verified["status"] == "VALID", "review invalid")
    say("   Receipt VALID · conflicting amount rejected", 32)

    say("4  Add one line: db.commit() · check before rerunning tests")
    changed = commit(SPLIT, "Reintroduce early commit")
    stale = helper("merge-check", *refs(changed, fixed), "--authorized", expected=1)
    report["after_sneaky_commit"] = stale
    require(stale == {"status": "STALE", "changed": ["candidate_sha"]}, "expected stale SHA")
    say("   merge-check → STALE (candidate_sha changed) · MERGE BLOCKED", 33)

    say("5  Revert the extra line · fresh independent review")
    git(tree, "revert", "--no-edit", changed)
    final = git(tree, "rev-parse", "HEAD")
    report["final_replay"], report["final_receipt"] = review(final)
    denied = report["unauthorized_merge"] = helper("merge-check", *refs(final), expected=1)
    require(denied.get("error") == "authorization_required", "missing authorization gate")
    say("   Without --authorized → authorization_required", 33)
    # This flag is supplied only for the disposable demo repository.
    gate = helper("merge-check", *refs(final), "--authorized")
    require(gate["status"] == "VALID", "merge denied")
    git(main, "merge", "--no-ff", "-m", "Merge reviewed payment handler", final)
    merged, *parents = git(main, "rev-list", "--parents", "-1", "HEAD").split()
    require(parents == [base, final], "unexpected merge parents")
    report["final_merge"] = dict(status="merged", sha=merged, parents=parents)
    report["final_tests_passed"] = tests(main)
    say("   VALID + AUTHORIZED → merged (--no-ff) · unit tests green\n", 32)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print only the evidence as JSON")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="let-us-") as tmp:
        result = demo(Path(tmp).resolve(), args.json)
    if args.json:
        print(json.dumps(result))
