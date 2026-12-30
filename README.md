<div align="center">

# Let Us

**Stop letting one AI grade its own homework.**  
**Let us talk, then let us work.**

*Two open Agent Skills that turn the models already on your machine into a blind-review room and an independent code-review gate — zero lock-in, zero external dependencies.*

[English](README.md) · [简体中文](README.zh-CN.md) · [Try the Offline Demo](#try-the-15-second-offline-demo) · [Install](#install-in-30-seconds)

<br/>

<img src="assets/workflow-en.gif" alt="Let Us 3-step flowchart walkthrough: 1. Align (two AIs catch payment traps) -> 2. Execute (approved isolated worker + separate reviewer) -> 3. Verify & Merge (reject double credit, expire pass on 1-line edit, approve merge)" width="880"/>

</div>

---

## You reviewed the code yesterday. Someone changed one line today. Does yesterday's `PASS` still count?

Most AI coding setups share the same two blind spots:

1. **The Yes-Man Loop.** Ask one model whether your architecture makes sense and it usually agrees before probing the edge cases. Even spawning a subagent often runs the exact same model talking to itself.
2. **Self-Graded Homework.** The same session writes the patch, runs a happy-path test, and declares victory. When someone slips in one more line — or `main` moves ahead — nobody invalidates the old review.

**Let Us** splits that loop into two standalone, composable [Agent Skills](https://agentskills.io):

- **[`let-us-talk`](skills/let-us-talk/SKILL.md)** — Discovers the agent CLIs and model providers already on your machine, lets you pick a **Host** and **Advisers** for a review room, runs blind first-pass critiques, challenges only decision-changing disagreements, and hands off a clean **Decision Brief**.
- **[`let-us-work`](skills/let-us-work/SKILL.md)** — Turns a request or Decision Brief into isolated worktree tasks, binds every independent review to exact `base_sha` + `candidate_sha` + contract hashes, automatically marks receipts **`STALE`** the moment a commit or base branch changes, and blocks merges without explicit authorization.

<div align="center">
<img src="assets/architecture.svg" alt="Let Us 3-step plain-language flowchart: 1. Align -> 2. Execute -> 3. Verify & Merge" width="880"/>
</div>

---

## Try the 15-Second Offline Demo

No API keys. No external packages. Pure Python 3.9+ standard library (`sqlite3` + `git`).

A classic production failure: **payment webhook retries**.
- Record the event *before* crediting the account → crash mid-flight and the customer loses money.
- Credit the account *before* recording the event → crash mid-flight and a retry **credits `$100` twice (`$200`)**.

Run the real black-box crash-replay + SHA-receipt demo locally:

```bash
git clone https://github.com/Mikhailovichi/let-us.git
cd let-us
python3 examples/webhook-replay/run_demo.py
```

What happens live on your machine (discussion excerpt is a sample; SQLite crash injection, Git worktrees, and SHA verification run live):

1. **Decision Brief parsed** (`authorized: false` — a decision is never permission to write or merge).
2. **Buggy two-step commit tested** by an independent subprocess that kills the handler mid-flight and replays `evt_pay_001` (`$100`) → balance becomes **`$200`** → **`FAIL`**.
3. **Atomic SQLite transaction fix** (unique `event_id` + balance update in one transaction) → replay balance stays **`$100`** → **`PASS`**, bound to the exact `candidate_sha`.
4. **One sneaky line (`db.commit()` moved early)** creates a new commit → before tests even re-run, `work_helper.py merge-check` flags **`STALE (candidate_sha changed)`** and blocks the merge.
5. **Fresh independent `PASS` + explicit `--authorized`** → clean serial `git merge --no-ff` and green post-merge tests.

---

## Install in 30 Seconds

Works with Claude Code, OpenAI Codex, Cursor, Gemini CLI, Antigravity, Windsurf, Orca, and any agent supporting `SKILL.md`.

### Via [`npx skills`](https://github.com/vercel-labs/skills) (Recommended)

```bash
# Install the review room skill
npx skills add Mikhailovichi/let-us --skill let-us-talk -g

# Install the isolated dev & independent review skill
npx skills add Mikhailovichi/let-us --skill let-us-work -g
```

> Verify available skills first with `npx skills add Mikhailovichi/let-us --list`.

### Via Magpie

In desktop **Magpie → Library → Skills**, import `skills/let-us-talk` and/or `skills/let-us-work`, tick the agents you want, sync, and start a fresh chat.

### Via WorkBuddy (Script-Free Edition)

Build the script-free ZIP bundles locally and import or upload them on [WorkBuddy Open Platform](https://open.workbuddy.cn/docs/skill):

```bash
python3 packaging/build_dist.py --check
# Produces:
#   dist/workbuddy/let-us-talk.zip
#   dist/workbuddy/let-us-work.zip
```

---

## Your First 60 Seconds

Once installed, open a fresh chat and say:

> *"Let's talk this through: should we deduplicate payment webhooks before or after crediting the balance?"*

On first use, `let-us-talk` runs a fast, read-only local check (`scripts/discover.py`) and asks one plain question to set up your room:

> *"I found Codex, Claude, and local Ollama here. Who should join the room? I can host, keep the big picture, and synthesize; Codex can audit code and edge cases; Claude can red-team assumptions — sound good, or want to swap the host? Save this setup for next time?"*

Your preferences live locally in **`~/.config/let-us/profile.json`** (shared by `let-us-talk` and `let-us-work`, layered as `built-in defaults → user profile → trusted project gates → per-turn instructions`). Updating the skills never overwrites your personal setup, and **secrets, prompts, and authorizations are never written to disk**.

---

## What This Won't Fake

Developer tools lose trust when they exaggerate. Here are the hard lines baked into both skills:

- **One model is never sold as two.** If your host only has one model or no verifiable second response, `let-us-talk` says so plainly and offers either a clearly labeled **solo red/blue self-review** or a ready-to-paste **neutral second-opinion card** for another model.
- **A Decision Brief is not authorization.** Talking through an architecture or saving role preferences never authorizes writing files, contacting remote hosts, or merging branches. Each side-effecting step requires explicit per-run confirmation.
- **Local receipts are local merge gates.** `work_helper.py` checks commit/base/contract consistency and blocks local merges when receipts are `STALE`, `FAIL`, or unauthorized — it does not configure GitHub Branch Protection for you.
- **No self-approval.** Raising reasoning effort inside the author's own session does not count as independent review. Without an independent reviewer, `let-us-work` stops honestly at `pending-review`.
- **Prerequisites & external calls.** Local scripts require Python 3.9+ and Git. External CLIs or APIs require your own logins/keys and may incur provider costs; `let-us-talk` always shows `--dry-run` targets and asks for scope/cost confirmation before sending anything out. WorkBuddy script-free editions deliver structured plans, task cards, and manual handoff checklists only.

---

<details>
<summary><strong>Orca Ecosystem Extras (Optional Compatibility Skills)</strong></summary>

If you use [Orca](https://orca.dev) as your multi-agent workspace, `let-us-talk` and `let-us-work` detect it automatically. This repository also keeps two Orca-native compatibility skills for users who prefer dedicated Orca shortcuts:

| Skill | Role | Note |
| --- | --- | --- |
| [`orca-discuss`](skills/orca-discuss/SKILL.md) | Persistent Orca adviser shortcut (`聊一下·` window reuse) | Shares triggers with `let-us-talk` — enable only one per agent. |
| [`orca-flow`](skills/orca-flow/SKILL.md) | Full Orca multi-worktree execution, review queue & token reports | Requires Orca CLI; review [`roles.json`](skills/orca-flow/roles.json) before dispatching. |

</details>

## Development & Verification

```bash
python3 packaging/build_dist.py --check
python3 -m unittest discover -s tests -v
```

Licensed under [MIT](LICENSE) · Crafted by **Mitchi** ([@Mikhailovichi](https://github.com/Mikhailovichi)).
