# Agent Skills

**Let Us Talk（聊一下）｜方案评审与决策参谋**

**Let Us Talk — Multi-Model Decision & Review Partner**

“聊一下，新流程该直接上线，还是先选两家店试？” 主持先独立判断，参谋分头核实证据。只有分歧会改变决定时，才多问一轮。最后讲清建议、少数派的顾虑和最值得先查的一件事。

“Let's talk this through. Should we launch everywhere or try two stores first?” The host and advisers form independent views. They revisit disagreements only when the answer could change the decision. You get a recommendation, the strongest dissent and one practical check.

| Skill | 用途 | When to use it |
| --- | --- | --- |
| [let-us-talk](skills/let-us-talk/SKILL.md) | 跨平台评审。首次组建聊天室，只有一个模型时可自审或转交第二意见卡。 | Compare options across models, review solo or pass a neutral brief to a second reviewer. |
| [orca-discuss](skills/orca-discuss/SKILL.md) | Orca 专用增强版。保留参谋窗口，延续同一议题的查证。 | Keep a dedicated Orca adviser for follow-up reviews. Start a fresh session for a blind review. |
| [orca-flow](skills/orca-flow/SKILL.md) | Orca 开发编排。拆任务、隔离工作树、独立验收、串行合并并统计用量。 | Coordinate implementation, independent review, merges and usage reports in Orca. |

前两项的触发词有重叠，同一助手建议选一项。The two review skills share triggers. Pick one per agent.

## 安装 / Install

**[npx skills](https://github.com/vercel-labs/skills)** · 在本仓库根目录选择一项安装。From this checkout, choose a skill and follow the agent picker. Replace the slug to install another.

```sh
npx skills add . --list
npx skills add . --skill let-us-talk -g
```

**Magpie** · 在桌面端 Library → Skills 导入所选技能目录，选择目标助手并同步。In the desktop Library, install the folder containing the chosen SKILL.md, select agents and sync. Start a fresh chat.

**[WorkBuddy](https://open.workbuddy.cn/docs/skill)** · 运行下方构建命令，使用技能导入或开放平台的 ZIP 上传入口选择 `dist/workbuddy/let-us-talk.zip`。Build below, then import the ZIP where local import is available or upload it through the developer portal. This script-free edition supports solo review and manual handoff. 本地构建不代表已上架。

## 本地使用 / Local use

直接说“建个聊天室评审一下方案”。先确认参与者、可分享的材料和可能的费用。本地 CLI 也可能联网。
房间设置可选存到 `~/.config/let-us-talk/room.json`，不保存密钥或发言。安装了工具不代表已登录。

Ask for a second opinion. Confirm recipients, scope and cost before calling a backend. Local CLIs can contact external services. The optional room file stores roles and settings only. See [backends](skills/let-us-talk/references/backends.md) and the [neutral brief](skills/let-us-talk/references/protocol.md).

## 构建和验证 / Build and verify

Let Us Talk、构建和离线测试仅需 Python 3.9+ 标准库。The Orca skills require Orca, with available agents and model IDs set for your installation. Check [role defaults](skills/orca-flow/roles.json) before dispatch.

```sh
python3 packaging/build_dist.py --check
python3 -m unittest discover -s tests -v
```

[MIT](LICENSE)
