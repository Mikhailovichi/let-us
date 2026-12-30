# let-us

## 当前目标

将自建开源技能仓库 `Mikhailovichi/let-us` 打造为面向开发者的双子星产品：`let-us-talk`（方案评审聊天室）与 `let-us-work`（隔离施工与独立验收），附带共享 `~/.config/let-us/profile.json` 个性化底座、免密钥离线支付回调重放 Demo，以及 WorkBuddy 双 ZIP 纯净构建。

## 现状

- 仓库内包含 4 项技能：`let-us-talk`、`let-us-work`，以及兼容保留的 `orca-discuss`、`orca-flow`。
- 英文 `README.md` 为主入口，配套独立 `README.zh-CN.md`，首屏聚焦双主角与离线可复跑案例。
- `packaging/build_dist.py --check` 负责校验全部 4 项技能并构建 `dist/workbuddy/let-us-talk.zip` 与 `dist/workbuddy/let-us-work.zip`。
- `examples/webhook-replay/run_demo.py` 提供免密钥离线黑盒演示（SQLite 崩溃重放 + Commit SHA 过期拦截）。

## 下一步

完成全量测试、视觉资产复核与独立审阅后，由维护者确认创建并推送公开仓库 `github.com/Mikhailovichi/let-us`。
