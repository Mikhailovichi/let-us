# let-us

## 当前目标

将开源仓库 `Mikhailovichi/let-us` 打造为聚焦两大核心体验的多 AI 协作产品：`let-us-talk`（AI 聊天室拉会讨论对齐）与 `let-us-work`（不同 AI 扬长避短分工干活），共用 `~/.config/let-us/profile.json` 个性化底座，配套暖白底双语主图与 WorkBuddy 双 ZIP 构建。

## 现状

- 仓库包含 4 项技能：`let-us-talk`、`let-us-work`，以及兼容保留的 `orca-discuss`、`orca-flow`。
- 英文 `README.md` 和中文 `README.zh-CN.md` 分别引用 `assets/hero-en.svg` 和 `assets/hero-zh.svg`。两张 SVG 各自内嵌对应的 2× PNG 原图（2240 × 1240），用局部 CSS 动效展示 Gemini 和 GPT 从讨论到分工的过程。每轮 9 秒，前 5 秒依次突出对话、共识和分工，后 4 秒静止。开启减少动态效果时只显示原图。
- `packaging/build_dist.py --check` 负责校验全部 4 项技能并构建 `dist/workbuddy/let-us-talk.zip` 与 `dist/workbuddy/let-us-work.zip`。
- `examples/webhook-replay/run_demo.py` 保留作为免密钥离线可复跑示例。
