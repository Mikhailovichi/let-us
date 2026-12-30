# Orca Discuss 协议与操作参考

本文件补充 `SKILL.md` 的具体模板、Orca 命令写法、异常处置与上线验证清单。按需查阅，不要求每次对话全文复述。

## 1. 议题卡模板（Round 1 发给参谋方）

写成临时 Markdown 文件后通过 `--spec-file` 或 `--body-file` 传入，禁止用 `<<` heredoc：

```markdown
[ORCA_DISCUSS_PARTICIPANT]
这是一次严格只读的双模型讨论，请遵守：
1. 严禁修改任何文件、配置或 git 状态，严禁记 Worklog，严禁再派发任何 subagent 或 worker。
2. 查证请克制 token：尽量把只读检查合并为 1–3 条精准命令，直奔相关路径，不要漫无目的地全仓通读。
3. 独立判断，不要迎合前提；若前提本身有硬伤请直接推翻。

## 用户原话与背景
<忠实转述用户当前问题与已知约束；严禁夹带主持方结论或倾向>

## 需要你核查的重活 / 关键路径（可选）
- <具体文件、日志、CLI 或数据路径>

## 请输出浓缩干货（控制在 400–600 字内）
- 核心判断与理由
- 查证到的可定位事实/证据（带路径或命令结论）
- 最致命的 2–4 个反例、漏洞或替代思路
- 什么条件下你会改判

Placement: this machine (local), current local Orca environment.
```

> 若是**同工作续聊**（复用已有的 `聊一下·` 会话），不必重复全套项目背景，只需写清“本轮新问题 + 新增事实/变化 + 本轮要查证的点”，并在最后去掉 `Placement:` 行（`send` 不需要）。

## 2. 交锋卡模板（Round 2，仅在有实质分歧时发送）

最多打包 **3 个足以改判的独立争点**，一次 `send` 发完：

```markdown
[ORCA_DISCUSS_PARTICIPANT]
Round 2 精准交锋（继续严格只读，总回复控制在 300–450 字内，禁止客套妥协）。
双方在核心大方向外，以下 <1–3> 处存在足以改变落地的实质分歧，请逐条标注
[赞同并修正] / [反驳并举证] / [折中方案]，每条只给证据、改判条件和结论：

1. <分歧点 1：你的观点 vs 我的反驳/疑问>
2. <分歧点 2：...>

完成后发一次 worker_done 收口。
```

## 3. Orca CLI 常用写法与状态跟踪

- **首次为当前工作开参谋会话**（固定 `聊一下·` 前缀 + `--keep-open`）：
  ```bash
  orca orchestration worker-start --environment local \
    --worktree current \
    --agent codex \
    --model gpt-6.3-astra \
    --effort max \
    --keep-open \
    --display-name "聊一下·<短工作名>" \
    --task-title "聊一下: <短主题>" \
    --spec-file "<brief.md>" \
    --json
  ```
- **同工作续聊或发起 Round 2**（不传 `--on`，按上一次最新回执的 `dispatchId` 发送）：
  ```bash
  orca orchestration send --environment local \
    --to dispatch:<最新dispatchId> \
    --subject "聊一下: <短主题或Round2>" \
    --body-file "<prompt.md>" \
    --json
  ```
- **回执更新铁律**：
  - 记录并持续刷新 `(topic, runId, taskId, dispatchId, round)`。
  - `send --to dispatch:<old>` 成功后，Orca 通常会在同一窗口创建新的 `taskId` 与 `dispatchId`（且 `ownerDispatchId` 转移），**必须立刻用回执里的新 `dispatchId` 覆盖旧值**。
  - 若回执显示原会话已失效或被拒，再按“首次启动”新开一个 `聊一下·` 会话，并在议题卡里补 3–5 句精简前情。
  - 绝不执行 `run-use` 去覆盖当前主会话已有的其他工程 Run。
  - 仅在用户明确要求清理某个讨论窗口时才调用 `worker-release`，且 `retained` / `release_pending` 时不向用户谎称“已关闭”。

## 4. 省 Token 与查证守则

- **主会话绝不重复干重活**：除非 `worker_done` 正文截断或明显矛盾，否则**不要调用 `worker-read` 把几十 KB 完整转录拉进主会话上下文**。
- **单轮能结绝不双轮**：如果 Round 1 双方大方向一致、仅互有补充细节，直接消化合并讲给用户，省掉整整一轮往返时间和 token。
- **同会话热复用**：坚持同工作复用同一个 `聊一下·` 会话，充分利用 Prompt Cache，避免每次重扫仓库和 `STATE.md` / `MEMORY.md`。

## 5. 只读分级与降级规则

| 场景 | 做法 |
|---|---|
| 普通已授权工作区讨论 | 软只读（Prompt 禁写禁外发 + 指定路径 + 结束后核查 `filesModified` 与 `git status`）；发现意外改动立即如实告知用户 |
| 高敏、严禁任何写入风险 | 若需硬只读，须先独立验证 `codex -s read-only -a never` + `worker-start --terminal`（验通拒写、禁可写 MCP 与回邮可达）；未验证通过前不假装硬只读 |
| 资料不准跨模型 / 对端不可用或超时 | 直接在当前会话单模型作答，并顺口告诉用户“本次未拉对端”及原因；超时不盲目重复派单 |

## 6. Magpie 纳管与上线验证清单

### Magpie 纳管注意
- 本机若同时存在旧版 CLI（如 PATH 里的 `0.1.1318`）与新版桌面端（如 `0.1.7000`），**以新版桌面端纳管为准**。
- Magpie 中 `agy` 与 `antigravity` 是两个独立分发目标；首版建议先同步到 `agy,antigravity`，在新会话里实测中文触发无误后，再决定是否做反向试跑（Codex → `antigravity --model gemini-4-neon --effort high`）并开放给 `codex`。

### 上线前最小验收
1. **防误触**：简单提问、改一行代码、提到“对齐表格”均不触发。
2. **防递归**：对端收到 `[ORCA_DISCUSS_PARTICIPANT]` 后不触发本技能、不拉子 worker。
3. **只读干净**：`worker_done` 中无 `filesModified`，`git status` 无新增改动。
4. **同会话续聊**：同一工作连聊两次，确认复用同一个 `聊一下·` 窗口且回执 ID 正确更新。
5. **人话交付**：最终输出读起来像自然同事复盘，无机械公文腔，且确实比单模型直答多挖出有效信息。
