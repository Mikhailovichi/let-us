<div align="center">

# Let Us（聊一下 · 开工）

**别让一个 AI 单打独斗。把 Gemini、GPT、Claude 组进一个团队：先拉会对齐，再扬长避短分工干活。**

*两套开源 Agent Skills：把你电脑里已有的不同 AI 拧成一支真正的梦之队——零外部依赖、零平台锁定，装一份通用框架，长出你自己的专属配置。*

[English](README.md) · [简体中文](README.zh-CN.md) · [30 秒安装](#30-秒快速安装) · [60 秒上手](#装完第一句怎么用)

<br/>

<img src="assets/hero-zh.png" alt="Gemini 提议在首页加搜索框，GPT 提醒用户可能记不住名字。双方决定既能按名称搜索，也能按分类浏览。Gemini 画分类导航，GPT 写搜索接口。" width="1120"/>

</div>

---

## 手里明明有好几个顶级 AI，为什么还要让一个模型硬扛所有活？

每个模型都有自己最锋利的长板，也有天然盲区：
- **Gemini** 擅长全局构想、产品直觉、发散创意、控节奏和用自然人话收口；
- **GPT / Codex** 擅长啃硬核代码、扛高耗能重活、深挖实现细节和跑透测试；
- **Claude 和本地模型** 随时可以拉进群里，补上第三个独立视角。

**Let Us** 把你手里的模型串联成两套可以独立安装、又能无缝接棒的开源技能（遵循 [Agent Skills](https://agentskills.io) 规范）：

### 1. AI 聊天室 — [`let-us-talk`（聊一下）](skills/let-us-talk/SKILL.md)
把不同 AI 拉到一张桌上开会讨论、互相补盲区，快速把方案想透。
- **自动发现你电脑里的伙伴**：首次使用自动扫出本机已装的 Agent 和模型入口（`codex`、`claude`、`gemini`、`orca`、`ollama` 或兼容 API），让你自己点将组群。
- **多脑碰撞、人话收口**：各模型先独立思考再碰核心分歧，最后消化成同事碰头复盘一样的自然人话，不再给你堆满屏机械公文腔。

### 2. AI 分工协作 — [`let-us-work`（开工）](skills/let-us-work/SKILL.md)
让不同的 AI 干不同的活，各自扬长避短，把脑力和 Token 都花在刀刃上。
- **明确角色分工**：轻装灵活的模型当**主控/大脑**（定方向、拆任务、控节奏、汇结果），执行力强的模型当**力工/专家**（写代码、查全仓、并行推进、跑验证）。
- **热会话复用 + 无缝接棒**：同一项目常驻执行会话复用缓存、更省 Token；`let-us-talk` 聊完的方案直接交接给 `let-us-work` 开干，不用重讲一遍背景。
- **你的专属梦之队，升级不丢**：角色分工保存在你本地的 `~/.config/let-us/profile.json`，两套技能共用；上游随便更新，你的个性化配置纹丝不动。

---

## 30 秒快速安装

兼容 Claude Code、OpenAI Codex、Cursor、Gemini CLI、Antigravity、Windsurf、Orca 等所有支持 `SKILL.md` 的工具。

### 用 [`npx skills`](https://github.com/vercel-labs/skills) 一行安装（推荐）

```bash
# 安装 AI 聊天室
npx skills add Mikhailovichi/let-us --skill let-us-talk -g

# 安装多 AI 分工协作
npx skills add Mikhailovichi/let-us --skill let-us-work -g
```

> 也可以先用 `npx skills add Mikhailovichi/let-us --list` 查看仓库内的全部技能。

### 用 Magpie 安装

打开桌面版 **Magpie → Library → Skills**，导入 `skills/let-us-talk` 和/或 `skills/let-us-work`，勾选要启用的助手并同步，新开会话即可生效。

### 用 WorkBuddy 安装（纯净无脚本版）

一键生成符合 [WorkBuddy 开放平台](https://open.workbuddy.cn/docs/skill) 规范的 ZIP 包，在客户端导入或后台上传即可：

```bash
python3 packaging/build_dist.py --check
# 生成：
#   dist/workbuddy/let-us-talk.zip
#   dist/workbuddy/let-us-work.zip
```

---

## 装完第一句怎么用？

新开一个对话，直接说：

> “聊一下，这个新功能咱们怎么设计最顺手？”

第一次使用时，`let-us-talk` 会先扫一眼你电脑里已有的工具，然后用一句大白话帮你建群分工：

> “这边找到了 Codex、Claude 和本地 Ollama。想拉哪几位进聊天室？我来主持、发散思路、控节奏，Codex 核对代码和扛重活，Claude 补第三个视角，行吗？也可以换主持。下次还沿用这套分工吗？”

聊透对齐后，直接说一句 **“开工”**，就按你定好的分工直接接棒干活。

---

## 本地离线示例与测试

想不花 API 费直接体验仓库自带的离线示例与单测（仅需 Python 3.9+ 标准库）：

```bash
git clone https://github.com/Mikhailovichi/let-us.git
cd let-us
python3 examples/webhook-replay/run_demo.py
python3 packaging/build_dist.py --check
python3 -m unittest discover -s tests -v
```

---

<details>
<summary><strong>Orca 生态兼容包（可选）</strong></summary>

如果你使用 [Orca](https://orca.dev)，`let-us-talk` 和 `let-us-work` 会自动识别并支持常驻会话复用。仓库同时保留了两套 Orca 专用快捷入口：

| Skill | 定位 | 说明 |
| --- | --- | --- |
| [`orca-discuss`](skills/orca-discuss/SKILL.md) | Orca 专用参谋快捷入口（复用 `聊一下·` 窗口） | 与 `let-us-talk` 触发词重叠，同一助手选一个启用即可。 |
| [`orca-flow`](skills/orca-flow/SKILL.md) | 完整 Orca 多工作树编排与用量统计 | 依赖 Orca CLI，派单前请核对 [`roles.json`](skills/orca-flow/roles.json)。 |

</details>

[MIT License](LICENSE) · 由 **Mitchi** ([@Mikhailovichi](https://github.com/Mikhailovichi)) 构建。
