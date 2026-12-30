<div align="center">

# Let Us

**Put your AIs in one room. Align first, then split the work by what each model does best.**  
**Let us talk, then let us work.**

*Two open Agent Skills that turn Gemini, GPT, Claude, and local models already on your machine into a real collaborative team — zero lock-in, zero external dependencies.*

[English](README.md) · [简体中文](README.zh-CN.md) · [Install in 30 Seconds](#install-in-30-seconds) · [How It Works](#your-first-60-seconds)

<br/>

<img src="assets/hero-en.png" alt="Gemini suggests a search box. GPT asks what happens if users forget the name. They agree on search and browsing by category. Gemini designs category navigation and GPT builds the search API." width="1120"/>

</div>

---

## Why Use One Model for Everything When You Already Have a Team?

Every frontier model has a distinct superpower — and its own blind spots.
- **Gemini** shines at big-picture product intuition, creative exploration, pacing, and crisp human communication.
- **GPT / Codex** excels at deep code inspection, heavy implementation, edge-case hunting, and grinding through tests.
- **Claude & local models** bring another independent lens whenever you want a third voice in the room.

**Let Us** connects the models you already pay for into two composable [Agent Skills](https://agentskills.io):

### 1. AI Chatroom — [`let-us-talk`](skills/let-us-talk/SKILL.md)
Pull multiple models into one table to brainstorm, challenge each other, and align before writing a single line of code.
- **Auto-discovers your local setup**: scans which agent CLIs and providers exist on your machine (`codex`, `claude`, `gemini`, `orca`, `ollama`, or API endpoints) and lets you pick who joins the room.
- **Real cross-model synthesis**: models form independent views first, debate only the disagreements that matter, and report back in plain human language — no robotic wall of text.

### 2. Divide & Conquer — [`let-us-work`](skills/let-us-work/SKILL.md)
Split real engineering work so each AI focuses on what it does best.
- **Play to each model's strengths**: keep one lightweight model as your **Lead / Coordinator** (direction, task splitting, synthesis) while assigning **Builder / Specialist** models to heavy coding, parallel tasks, and deep verification.
- **Persistent reuse, lower token waste**: seamlessly continue work in warm sessions when staying on the same module, and hand off a clean **Decision Brief** straight from `let-us-talk` to `let-us-work` without repeating context.
- **Your own dream team, never overwritten**: your roles live in `~/.config/let-us/profile.json`, shared across both skills. Upgrade the skills anytime without losing your personal setup.

---

## Install in 30 Seconds

Works with Claude Code, OpenAI Codex, Cursor, Gemini CLI, Antigravity, Windsurf, Orca, and any agent supporting `SKILL.md`.

### Via [`npx skills`](https://github.com/vercel-labs/skills) (Recommended)

```bash
# Install the AI chatroom skill
npx skills add Mikhailovichi/let-us --skill let-us-talk -g

# Install the multi-AI division-of-labor skill
npx skills add Mikhailovichi/let-us --skill let-us-work -g
```

> List everything in the repo first with `npx skills add Mikhailovichi/let-us --list`.

### Via Magpie

In desktop **Magpie → Library → Skills**, import `skills/let-us-talk` and/or `skills/let-us-work`, select your target agents, sync, and start a fresh chat.

### Via WorkBuddy (Script-Free Edition)

Build the portable ZIP bundles locally and import or upload them on [WorkBuddy Open Platform](https://open.workbuddy.cn/docs/skill):

```bash
python3 packaging/build_dist.py --check
# Produces:
#   dist/workbuddy/let-us-talk.zip
#   dist/workbuddy/let-us-work.zip
```

---

## Your First 60 Seconds

Open a fresh chat and say:

> *"Let's talk this through: how should we design this new feature?"*

On first use, `let-us-talk` discovers what is already installed on your machine and helps you assemble your room in one natural turn:

> *"I found Codex, Claude, and local Ollama here. Who should join the room? I can host, explore options, and keep the big picture; Codex can dig into the codebase and handle heavy execution; Claude can bring a third angle — sound good, or want to swap roles? Save this team for next time?"*

Once you align, just say **"Let us work"** to hand the plan straight into execution with your chosen team.

---

## Offline Example & Tests

Want to try the workflow mechanics locally with zero API keys (Python 3.9+ stdlib only)?

```bash
git clone https://github.com/Mikhailovichi/let-us.git
cd let-us
python3 examples/webhook-replay/run_demo.py
python3 packaging/build_dist.py --check
python3 -m unittest discover -s tests -v
```

---

<details>
<summary><strong>Orca Ecosystem Compatibility Skills (Optional)</strong></summary>

If you use [Orca](https://orca.dev), `let-us-talk` and `let-us-work` detect it automatically and support persistent sessions. This repository also preserves two Orca-native shortcuts:

| Skill | Role | Note |
| --- | --- | --- |
| [`orca-discuss`](skills/orca-discuss/SKILL.md) | Persistent Orca adviser shortcut (`聊一下·`) | Shares triggers with `let-us-talk` — enable one per agent. |
| [`orca-flow`](skills/orca-flow/SKILL.md) | Full Orca multi-worktree execution & usage reports | Requires Orca CLI; check [`roles.json`](skills/orca-flow/roles.json) before dispatching. |

</details>

Licensed under [MIT](LICENSE) · Crafted by **Mitchi** ([@Mikhailovichi](https://github.com/Mikhailovichi)).
