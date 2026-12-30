# 选伙伴和转交

先划清材料边界。主持保留完整背景，参谋只拿中立卡。不能跨模型分享就做单模型自审。
无自动通道时，按 [讨论协议](protocol.md) 给出可复制的手动转交卡。用户贴回第二意见后，先核对证据再合并。
只有接入经授权、能核实回复来源的只读 MCP 服务后，才可升级为自动双模。没有回执时不宣称调用成功。

<!-- local:start -->
## 本机房间

在技能目录运行，需 Python 3.9+。先执行 `python3 scripts/discover.py --json`。
空列表表示没找到，null 表示未取得结果。CLI 可见不保证登录。API 只列供应商和是否配置。
只从可信来源选 CLI 和接口地址，确认域名、费用、可见材料。探测到的 Anthropic、Gemini 凭证可用于对应 CLI，
其他兼容端点填写实际模型 ID 与含版本路径的基础地址，如 OpenRouter 的 `https://openrouter.ai/api/v1`、
OpenAI 的 `https://api.openai.com/v1` 或 DeepSeek 的 `https://api.deepseek.com`。

以下是格式示例。按用户选择删去未选条目、替换模型名。不要直接把示例全员外发。

```json
{
  "host": {"agent":"current"},
  "orca_room": {"prefix":"聊一下·","keep_open":true,"reuse_per_work":true},
  "advisers": [
    {"id":"audit","backend":"cli","agent":"codex"},
    {"id":"local","backend":"ollama","model":"example-model"},
    {"id":"counter","backend":"openai-compat","base_url":"https://openrouter.ai/api/v1","model":"vendor/model","key_env":"OPENROUTER_API_KEY"},
    {"id":"peer","backend":"orca","agent":"claude","role":"找反例"},
    {"id":"web","backend":"manual"}
  ]
}
```

`current` 表示当前会话。主持也可填 `{"id":"audit"}` 指定伙伴，改由该伙伴主持时，当前会话独立贡献意见。
其余为参谋。使用简短英文 id，配置中只填环境变量名，绝不填密钥。保存前先征得同意。

```sh
python3 scripts/bridge.py room show
python3 scripts/bridge.py room save < "$ROOM_SPEC"
python3 scripts/bridge.py ask --brief-file "$BRIEF" --to audit --to local --dry-run
python3 scripts/bridge.py ask --brief-file "$BRIEF" --to audit --to local --timeout 45
python3 scripts/bridge.py room reset
```

`ROOM_SPEC` 和 `BRIEF` 指向项目外受控临时目录中的配置和脱敏议题卡。只在用户要清除时运行最后一行。
如只用一次，跳过保存，直接用项目外临时 JSON 加 `--config "$ROOM_SPEC"`，结束后按约定清理。
默认配置为 `~/.config/let-us/profile.json`，版本 `schema_version: 1`。保存只更新 `talk`，重置也只清它。
新文件缺失时兼读旧 `~/.config/let-us-talk/room.json`，保留旧文件。测试用独立的 `--config`。
`ask` 按内置默认、个人配置、显式指定的可信项目约定 `--project FILE`、本轮 `--overrides FILE` 依次覆盖。
后两份 JSON 可只写需要改的字段，参谋列表整体替换，均不回写。省略 `--to` 会逐一问所有非主持伙伴。
超时按每个 CLI 进程或 HTTP 阻塞操作计秒。只预览时不会调用，部分失败仍保留其他回复。不要无授权重试。

## 通道边界

- **兼容 API** 只向选定地址追加 `/chat/completions`，通过指定的 `*_API_KEY` 环境变量鉴权。
  只接受 HTTPS 或本机回环 HTTP。**Ollama** 固定走 `127.0.0.1:11434/api/chat`。两者都不跟随重定向，不执行工具请求。
- **CLI** 仅开放 `codex exec` 只读沙箱、`claude -p` 空工具集、`gemini -p` 规划模式加禁用工具策略。
  用临时工作目录和独立 HOME，通过标准输入传卡。分别使用 CODEX_API_KEY（或 OPENAI_API_KEY）、ANTHROPIC_API_KEY、GEMINI_API_KEY。
  需支持对应开关的可信版本。可能产生供应商费用和服务端记录。无凭证、版本不兼容或需要系统级隔离时退回手动，不放宽权限。
  其他探测到的程序只列候选。若需查仓库，由获授权的本地参谋在受限环境核事实后摘录。
- **Orca** 只生成参数建议，不启动。用 `orca agent installed --json` 确认 agent。
  首轮用 `--topic 短主题` 指定脱敏窗口名，默认用参谋 id。计划用 `orca orchestration worker-start` 新建子工作树以支持命名，
  把建议参数里的 `<brief-file>` 替换为协议卡路径，保留参与者标记和禁写要求。
  经授权并验证只读边界后才能派发。同一件事续聊时，在本轮参谋列表的 `dispatch` 字段填最新回执 ID 可生成
  `orca orchestration send --to dispatch:ID` 续谈建议。每轮用新回执更新 ID。换题或盲评去掉 ID 或设 `reuse_per_work` 为 false。续谈只算复核。等回执，不轮询，不再派下一级。
- **manual** 只生成可复制卡，不会发送。计划、建议、转交和错误均不算回复。
  `provider-reported` 表示服务响应中的模型名，`configured` 只代表配置值，`unverified` 表示未实证。
<!-- local:end -->
