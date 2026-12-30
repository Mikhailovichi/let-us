# 宿主适配

先确认能否隔离施工和取得真实独立审稿。审稿材料仅包含获准分享的契约、变更和必要证据。

<!-- local:start -->
## Orca

可复用 orca-flow 的 prepare、check 和 queue。按文件归属给持久执行者分配工作树，串行处理共享文件。
每条并行任务线默认以 `--keep-open` 常留一位执行者（配置项 `keep_open` 与 `reuse_executor`）：

1. **复用判定（四条全满足才沿最新 `dispatchId` 续派）**：最新派单已结束且会话空闲；同 Run / 同模块且角色、模型与档位一致；工作树与分支基线匹配（修复留原分支，新活要求干净且已同步）；作者绝不兼任独立审稿。
2. **不兼容时先开新、后关旧**：先启动新执行者并确认就绪接棒，再仅对自己已结算、空闲、无排队任务且未被用户手动接管的旧槽位调用 `worker-release`，并核对释放结果（忙碌、归属不明或 `retained` / `release_pending` 时绝不强杀也不谎称已关闭）。

将冻结的变更送入独立验收队列，记录派单、作者和审稿会话 ID。修复交还原作者，先复审再解锁依赖。
无法使用 Orca 时，向用户说明实际可用的本地路径；无持久续派能力的宿主改传精简交接摘要。

## Git 与 CLI

以下命令以 Bash 为例。H 指向技能目录下的 scripts/work_helper.py，回执和冻结的契约放在施工者不可写的目录。
`profile show --project gates.json --overrides turn.json` 仅读明确指定的可信文件，两层都可传 work 块。
`profile save --file preferences.json` 仅保存本地偏好，可用 `--config` 指定隔离文件。按顺序保存共享配置。
例如 `{"coordinator":"current","executor":"codex","reviewer":"claude","concurrency":2,"merge":"no-ff"}`。
角色可选 orca、codex、claude、cursor、human，协调和施工也可选 current。并发 1 至 4，合入习惯 manual 或 no-ff。

1. 检查当次权限和主工作树状态，运行 `git worktree add -b feature ../feature main`。作者仅在该工作树提交。
2. 冻结 `base=$(git rev-parse main)`、`sha=$(git rev-parse feature)` 和契约文件。送审完整差异、基线变化、测试证据和两条 SHA。
   使用全新会话，例如 `codex exec --sandbox read-only --ephemeral --json - < review.txt` 或
   `claude -p --tools "" --permission-mode dontAsk --no-session-persistence --output-format json < review.txt`。
   设定超时。核对退出状态、会话标识、原文返回的两条 SHA、结论及依据。只读审查无法覆盖的测试须另行安排。
3. 协调者保管原始回复，按回复原样设置 author、reviewer 和 verdict 变量。ID 必须来自实际会话。
   回执只检查一致性，不能证明身份或防止伪造。契约应包含验收标准、门禁和审稿要求，变更后用当前文件复核。

```bash
args=(--repo . --base main --candidate "$sha" --receipt "$receipt" --contract "$contract")
python3 "$H" receipt create "${args[@]}" --base-sha "$base" --candidate-branch feature \
  --author-session-id "$author" --reviewer-session-id "$reviewer" --verdict "$verdict"
python3 "$H" receipt verify "${args[@]}"
```

4. FAIL、INVALID 或 STALE 都禁止合入。修复或基线变化后重新冻结、独立审稿并另存回执。
   仅在用户已授权合入时传入 --authorized。独占合入队列，确保当前分支是干净的 main，在同一锁内依次执行检查、合入和项目门禁。

```bash
python3 "$H" merge-check "${args[@]}" --authorized &&
  git merge --no-ff "$sha" && make test
```

将 make test 换成已核准的项目门禁。检查本身不会合入。主线推进后重审其余候选。
<!-- local:end -->

## 纯对话

只提供计划、含文件边界的任务单和验收清单。由用户转交独立审稿，缺少可核对的结果时标记 pending-review（待人工复核）。
