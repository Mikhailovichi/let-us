# Agent Skills

**Let Us Talk（聊一下）｜方案评审与决策参谋**

**Let Us Talk — Multi-Model Decision & Review Partner**

“聊一下，新流程该直接上线，还是先选两家店试？” 主持先独立判断，参谋分头核实证据。只有分歧会改变决定时，才多问一轮。最后讲清建议、少数派的顾虑和最值得先查的一件事。

“Let's talk this through. Should we launch everywhere or try two stores first?” The host and advisers form independent views. They revisit disagreements only when the answer could change the decision. You get a recommendation, the strongest dissent and one practical check.

| Skill | 用途 | When to use it |
| --- | --- | --- |
| [let-us-talk](skills/let-us-talk/SKILL.md) | 跨平台方案评审。首次组建聊天室，只有一个模型时可自审或转交第二意见卡，收敛后可输出共享决策单。 | Compare options across models, review solo or pass a neutral brief, and hand off a decision brief. |
| [let-us-work](skills/let-us-work/SKILL.md) | 跨平台开发编排与独立验收。可承接决策单，按提交 SHA 绑定审稿回执、基线变动自动作废，支持 Orca 与本地 Git/CLI 分层适配。 | Coordinate implementation, isolated worktrees and commit-bound independent review across Orca or generic Git/CLI hosts. |
| [orca-discuss](skills/orca-discuss/SKILL.md) | Orca 专用讨论入口（兼容保留）。日常可直接用 `let-us-talk` 搭配本地个性配置替代。 | Dedicated Orca adviser shortcut kept for compatibility. |
| [orca-flow](skills/orca-flow/SKILL.md) | Orca 开发编排（兼容保留）。拆任务、隔离工作树、独立验收、串行合并并统计用量。 | Full Orca workflow kept for compatibility and invoked by `let-us-work` when Orca is present. |

`let-us-talk` 与 `orca-discuss` 触发词重叠，同一助手选一项启用即可。两套通用技能共用 `~/.config/let-us/profile.json` 保存个性化角色，升级技能正文不会覆盖你的个人配置。

## 安装 / Install

**[npx skills](https://github.com/vercel-labs/skills)** · 在本仓库根目录选择一项安装。From this checkout, choose a skill and follow the agent picker. Replace the slug to install another.

```sh
npx skills add . --list
npx skills add . --skill let-us-talk -g
```

**Magpie** · 在桌面端 Library → Skills 导入所选技能目录，选择目标助手并同步。In the desktop Library, install the folder containing the chosen SKILL.md, select agents and sync. Start a fresh chat.

**[WorkBuddy](https://open.workbuddy.cn/docs/skill)** · 运行下方构建命令，上传 `dist/workbuddy/let-us-talk.zip` 或 `dist/workbuddy/let-us-work.zip`。Build below, then upload either script-free ZIP through local import or the developer portal. 本地构建不代表已上架。

## 本地使用与个性化 / Local use & personalization

两套通用技能共用 `~/.config/let-us/profile.json`（按“内置默认 → 用户配置 → 可信项目门禁 → 当次指令”四层覆盖），不保存密钥、发言正文或执行授权。写代码、连远端、合入分支每次都单独校验当次授权。

Both `let-us-talk` and `let-us-work` share `~/.config/let-us/profile.json` for your personal roles (host, advisers, executor, reviewer) without touching skill files or storing secrets/authorizations. See [protocol](skills/let-us-talk/references/protocol.md), [decision brief](skills/let-us-work/references/decision-brief.md) and [adapters](skills/let-us-work/references/adapters.md).

## 构建和验证 / Build and verify

Let Us Talk、构建和离线测试仅需 Python 3.9+ 标准库。The Orca skills require Orca, with available agents and model IDs set for your installation. Check [role defaults](skills/orca-flow/roles.json) before dispatch.

```sh
python3 packaging/build_dist.py --check
python3 -m unittest discover -s tests -v
```

[MIT](LICENSE)
