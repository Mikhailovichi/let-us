<div align="center">

# Let Us（聊一下 · 开工）

**别让一个 AI 既当出题人、又当答题人、还自己给自己打满分。**  
**先聊透，再开工。**

*两套开源 Agent Skills：把你电脑里已有的不同模型组进同一个评审聊天室，再把拍板结果接进隔离施工与独立验收门禁——零外部依赖、零平台锁定。*

[English](README.md) · [简体中文](README.zh-CN.md) · [15 秒离线 Demo](#15-秒离线复跑真实案例) · [30 秒安装](#30-秒快速安装)

<br/>

<img src="assets/workflow-zh.gif" alt="Let Us 三步流程图动画：二者对齐 → 分发执行 → 合并检查（追踪一张 100 元订单从发现坑、打回重改、改一行旧通过作废到确认合并的全过程）" width="880"/>

</div>

---

## 昨天审过的代码，今天顺手多改了一行，昨天的 `PASS` 还算数吗？

现在用 AI 写方案、写代码，最常撞上两个暗坑：

1. **阿谀奉承闭环**：问单个模型“这个方案行不行”，它十有八九先夸你一顿，顺着你的前提往下写；就算开了子代理，往往还是同一个模型在左右互搏。
2. **自写自批**：同一个会话写完代码、跑完自己写的测试就宣布大功告成。合入前顺手改了一行，或者 `main` 推进了一笔提交，旧的“通过”居然还被当成算数。

**Let Us** 把这两件事拆成两套可以独立安装、也能无缝接棒的开放技能（遵循 [Agent Skills](https://agentskills.io) 规范）：

- **[`let-us-talk`（聊一下）](skills/let-us-talk/SKILL.md)** — 自动发现你电脑里已有的 Agent CLI 和模型接口，让你挑谁进聊天室、谁当**主持**（发散思路、控节奏、说人话收口）、谁当**力工/参谋**（翻代码、查证据、专挑反例）。先盲评，只针对能改判的真分歧交锋，收敛后输出一张**共享决策单**。
- **[`let-us-work`（开工）](skills/let-us-work/SKILL.md)** — 承接需求或决策单，按文件边界隔离施工，将每次独立审稿严格绑定到 `base_sha`、`candidate_sha` 与验收契约。只要代码改了一行或主线前移，旧回执立刻自动作废为 **`STALE`**，未经当次授权拒绝合入。

<div align="center">
<img src="assets/architecture-zh.svg" alt="Let Us 三步大白话流程图：二者对齐 → 分发执行 → 合并检查" width="880"/>
</div>

---

## 15 秒离线复跑真实案例

免 API Key、零第三方依赖，只要 Python 3.9+ 标准库（`sqlite3` + `git`）就能在自己电脑跑一遍。

选的是线上最经典的真实事故之一：**支付回调重试**。
- 先记“已处理”再入账 → 中途进程宕机，**用户付了钱却没到账**；
- 先入账再记“已处理” → 中途宕机后回调重放，**一笔 `$100` 到账 `$200`**。

```bash
git clone https://github.com/Mikhailovichi/let-us.git
cd let-us
python3 examples/webhook-replay/run_demo.py
```

脚本会在临时目录里真实跑完一整轮（注：讨论片段为预录样例，SQLite 崩溃注入、Git Worktree 与 SHA 验收门禁均为本机 100% 实跑）：

1. **解析共享决策单**：确认 `authorized: false`——聊完拍板绝不自动等于允许改代码或合分支。
2. **独立黑盒崩溃重放**：在先入账、后去重的两步提交之间强制中断并重放同一笔 `$100` 回调 → 余额变成 **`$200`** → 独立审验判 **`FAIL`**。
3. **单事务原子修复**：把唯一事件键插入与余额更新放进同一 SQLite 事务 → 崩溃重放余额稳稳 **`$100`** → 独立审验 **`PASS`**，回执锁定具体 `candidate_sha`。
4. **顺手改一行立刻拦住**：合入前偷偷插回一行提前提交的 `db.commit()` 生成新提交 → 测试甚至还没重跑，`work_helper.py merge-check` 当场报 **`STALE`（`candidate_sha` 已变）** 拦下合入。
5. **复审通过 + 当次显式授权**：通过后以 `git merge --no-ff` 串行合入，复跑测试全绿。

---

## 30 秒快速安装

兼容 Claude Code、OpenAI Codex、Cursor、Gemini CLI、Antigravity、Windsurf、Orca 等所有支持 `SKILL.md` 的工具。

### 用 [`npx skills`](https://github.com/vercel-labs/skills) 一行安装（推荐）

```bash
# 安装方案评审聊天室
npx skills add Mikhailovichi/let-us --skill let-us-talk -g

# 安装隔离施工与独立验收
npx skills add Mikhailovichi/let-us --skill let-us-work -g
```

> 也可以先用 `npx skills add Mikhailovichi/let-us --list` 查看仓库内的全部技能。

### 用 Magpie 安装

打开桌面版 **Magpie → Library → Skills**，导入 `skills/let-us-talk` 和/或 `skills/let-us-work`，勾选要启用的助手并同步，新开会话即可生效。

### 用 WorkBuddy 安装（纯净无脚本版）

运行下方命令一键生成符合 [WorkBuddy 开放平台](https://open.workbuddy.cn/docs/skill) 规范的 ZIP 包，在客户端导入或后台上传即可：

```bash
python3 packaging/build_dist.py --check
# 生成：
#   dist/workbuddy/let-us-talk.zip
#   dist/workbuddy/let-us-work.zip
```

---

## 装完第一句怎么用？

新开一个对话，直接说：

> “聊一下，支付回调去重该先记已处理再入账，还是先入账再记？”

第一次使用时，`let-us-talk` 会先做一次快速的本机只读探测（`scripts/discover.py`），然后用一句人话帮你建好聊天室：

> “这边找到了 Codex、Claude 和本地 Ollama。想拉哪几位？我来主持、发散思路、控节奏，Codex 核对代码，Claude 专挑反例，行吗？也可以换主持。下次还沿用这组人吗？”

同意后，你的个人习惯会保存在 **`~/.config/let-us/profile.json`**（`let-us-talk` 与 `let-us-work` 共用，按“内置默认 → 用户配置 → 可信项目门禁 → 当次指令”四层覆盖）。**以后上游随便更新技能，都不会冲掉你的个性化配置**，且绝不保存密钥、对话内容或执行授权。

---

## 我们绝不演戏的几条底线

- **只有一个模型，就老实说只有一个**：环境里没有第二个异构模型时，绝不假装“我们聊过了”，只提供明确标注的**单模型红蓝自审**，或给你一张可直接复制给 ChatGPT / Claude / Gemini 网页端的**中立第二意见转交卡**。
- **决策单不等于授权**：讨论结论和保存过的偏好只管“谁来干、怎么看”，动代码、连远端、合分支每次单独核对当次授权。
- **本地门禁不冒充 GitHub 保护**：`work_helper.py` 负责校验本地回执一致性和阻止过期/未授权的本地合入，不会替你配置 GitHub Branch Protection。
- **不搞自审自批**：同一会话里把推理强度调高，依然不算独立审稿。没有独立审稿者时，状态诚实停在 **`pending-review`（待人工复核）**。
- **前置条件与外部费用**：本地脚本需要 Python 3.9+ 和 Git；调用本地 CLI 或兼容 API 依赖你自己的登录态/密钥并可能产生费用，外发前必先 `--dry-run` 确认接收方与材料范围。WorkBuddy 无脚本版仅输出结构化计划、任务单与人工复核清单。

---

<details>
<summary><strong>Orca 生态兼容包（可选）</strong></summary>

如果你使用 [Orca](https://orca.dev) 编排多 Agent，`let-us-talk` 和 `let-us-work` 会自动适配。仓库同时保留了两套 Orca 专用兼容入口供习惯直接调用的用户选用：

| Skill | 定位 | 说明 |
| --- | --- | --- |
| [`orca-discuss`](skills/orca-discuss/SKILL.md) | Orca 专用参谋快捷入口（复用 `聊一下·` 窗口） | 与 `let-us-talk` 触发词重叠，同一助手选一个启用即可。 |
| [`orca-flow`](skills/orca-flow/SKILL.md) | 完整 Orca 多工作树编排、验收队列与用量统计 | 依赖 Orca CLI，派单前请核对 [`roles.json`](skills/orca-flow/roles.json)。 |

</details>

## 本地构建与验证

```bash
python3 packaging/build_dist.py --check
python3 -m unittest discover -s tests -v
```

[MIT License](LICENSE) · 由 **Mitchi** ([@Mikhailovichi](https://github.com/Mikhailovichi)) 构建。
