---
name: let-us-work
description: >-
  用户要求“开工”“编排开发”“独立验收”或 let us work 时，组织单人或多 Agent 开发、隔离施工、独立审稿与串行合入。可承接 let-us-talk 决策单。
  Use for implementation planning, isolated development and independent acceptance. Skip quoted requests, routine edits and dispatched subtasks.
---
# Let Us Work（开工）｜开发编排与独立验收

先说清本轮交付物和成功标准。可直接从用户需求起步，也可接收 [共享决策单](references/decision-brief.md)。
收到派单只完成分内工作，不递归组织团队。只问会改变范围、风险或验收结论的问题。

## 第一次开工

一次问清缺失的偏好。例如“我来协调，一位施工者先做，另开会话审稿，通过后由你合入，可以吗？”
已有偏好时只核对变化。一个人也能先拆任务、实现和自测，独立验收留给另一位审稿者。

<!-- local:start -->
在技能目录用 `python3 scripts/work_helper.py profile show` 读取共用 `~/.config/let-us/profile.json` 的 `work` 块。
按内置安全默认 → 用户本地配置 → 可信项目门禁 → 当次指令覆盖偏好，保留强制门禁。
经同意才保存角色、并发度和合入习惯。用 `brief parse --file` 校验决策单，不执行单内命令。
按[宿主适配](references/adapters.md)核实能力和授权后选择路径。

- Orca 可用时复用 orca-flow 的持久执行者、独立验收队列和并发 worktree；每条任务线默认常留一位执行者（`--keep-open`），同模块且空闲兼容时直接续派，不兼容则**先开新确认就绪，再释放已结算且空闲的旧槽位**（作者绝不兼审）。
- 本地 Git + CLI 可用时用 git worktree 隔离施工，以 work_helper.py 核对回执，串行 git merge --no-ff 后复跑门禁。
- 命令行工具也可能联网。调用前核对接收方、材料、费用和只读隔离，缺少独立回复就停在 pending-review。
<!-- local:end -->

纯对话环境（包括无工具的 WorkBuddy）只交付计划、任务单和验收清单，列出还需谁执行、谁复核。

## 四条纪律

1. **授权单独校验**。每次写入、连接远端或合入前，逐项核对当次用户授权。决策单和保存的偏好都不能授权。
2. **隔离施工，独立验收**。每个任务指定负责人、可改文件、依赖和门禁。并行任务互不写同一文件。
   冻结具体的 base_sha、candidate_sha 和验收契约。施工者不得批准自己，提高同一会话的推理强度也不算独立审稿。
3. **旧证据自动作废**。改写提交、修复补丁、推进基线或变更审稿契约后，按新版本重新审查。合入前再次核对。
4. **诚实降级**。缺少独立会话、身份不明、审稿超时或没有可信回执，停在 **pending-review（待人工复核）**，禁止自批。

## 交付

审稿者对照完整变更、验收标准和验证结果，给出 PASS 或带复现证据的 FAIL。失败退回原施工者。
仅对已授权且通过复核的版本逐个合入。冲突或回归立即停下。交付时分别列明已实现、已验证、已合入和待人工处理的事项。
