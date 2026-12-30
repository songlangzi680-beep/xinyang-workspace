# 光枢 Agent 架构文档

本文档说明 v0.3 的模块划分、数据流、记忆与工具设计，
以及后续接入邮箱 / 日历 / 定时任务的扩展点。

## 设计原则

1. **零第三方依赖起步**：只用 Python 标准库，先把骨架跑通，再按需引入框架。
2. **模块边界清晰**：Web、Agent、工具、记忆、LLM 互不纠缠，每层可单独测试和替换。
3. **没有密钥也能演示**：LLM 未配置时降级为本地 mock，工具意图照常工作。
4. **数据在自己手里**：记忆存本地 SQLite，密钥只存本机
   （`data/config.json` 0600 或环境变量，环境变量优先）。
6. **光枢人设一等公民**：人设/记忆/工作习惯写进系统并注入每次调用；
   模型大脑来自免费网关——Muse 本体无可嵌入 API，不做本体复制。
5. **外部动作先确认**（规划中）：发消息、删数据等不可逆操作，执行前必须经用户确认。

## 模块一览

| 模块 | 文件 | 职责 |
| --- | --- | --- |
| 配置 | `xinyang_agent/config.py` | 从环境变量读 host/port/数据库路径/网关选择 |
| Web 服务 | `xinyang_agent/server.py` | HTTP 路由、JSON 编解码、错误返回、静态聊天页 |
| 聊天页 | `xinyang_agent/web/index.html` | 聚合前台：光枢头像/状态、分组模型目录+搜索、设置面板（一键配置+人设编辑） |
| Agent 核心 | `xinyang_agent/agent.py` | 意图识别、工具分发、组装 LLM 上下文、mock 回复 |
| 工具 | `xinyang_agent/tools.py` | 工具注册表 + 内置工具（时间/笔记/待办） |
| 记忆 | `xinyang_agent/memory.py` | SQLite：对话、长期记忆、笔记、待办 |
| 免费模型网关 | `xinyang_agent/providers.py` | provider 注册表+模型目录、顺序/fallback、429 冷却熔断、状态/设置/测连通 |
| 光枢人设 | `xinyang_agent/persona.py` | 名字/主人/风格/行为准则，生成系统提示词注入每次调用 |
| 本地设置存储 | `xinyang_agent/settings.py` | 网页粘贴的 Key 与人设存 `data/config.json`（0600，不回传明文） |
| LLM 传输层 | `xinyang_agent/llm.py` | 单次 OpenAI-compatible Chat Completions 调用与错误处理（带 HTTP 状态码） |
| 入口 | `app.py` / `xinyang_agent/__main__.py` | 组装各模块并启动服务 |

## 数据流

```
用户在聊天页输入
      │
      ▼
POST /api/chat {"message": "..."}
      │
      ▼
Agent.handle_message()
      ├─ 1. 用户消息写入 messages 表
      ├─ 2. 意图识别（正则/关键词）
      │       ├─ 命中工具意图 ──▶ ToolRegistry.call() ──▶ 读写 memory
      │       └─ 未命中
      │             ├─ 已配置免费模型 ──▶ 组装 system（光枢人设）+ 长期记忆 + 最近对话
      │             │                  ──▶ ModelGateway.chat() 按顺序试各家
      │             │                  （429/402/403/5xx/超时自动切下一家；
      │             │                    全部失败则降级 mock 并说明原因）
      │             └─ 未配置 / 选择 mock ──▶ 本地 mock 回复
      ├─ 3. 助手回复写入 messages 表
      └─ 4. 返回 {"reply": ..., "tool": 工具名或 null, "mode": "tool|llm|mock",
                  "provider": 实际使用的 provider id 或 "mock"/null,
                  "provider_name": 展示名, "model": 实际模型名或 null,
                  "attempts": 自动切换时失败过的尝试, "fallback": 是否切换过}
```

## 记忆设计

SQLite 四张表（见 `memory.py`）：

- `messages(id, role, content, created_at)` —— 对话历史，
  给 LLM 提供最近上下文，也支持 `/api/history` 回看。
- `memories(id, kind, content, created_at)` —— 长期记忆条目。
  用户说「记住：……」时写入；调用 LLM 时注入 system prompt，
  让它「记得」用户的事。`kind` 预留分类（fact / preference / …）。
- `notes(id, content, created_at)` —— 笔记。
- `todos(id, content, done, created_at)` —— 待办，含完成状态。

后续演进方向：

- 记忆检索从「全量注入」升级为关键词/向量检索，按相关性取 Top-K；
- 给记忆加来源与置信度，支持用户查看、修改、删除（「忘掉……」）；
- 对话摘要压缩，避免上下文无限增长。

## 工具设计

`tools.py` 提供 `ToolRegistry`：每个工具 = 名字 + 说明 + 处理函数。

```python
registry.register(Tool("save_note", "保存一条笔记", save_note))
registry.call("save_note", content="……")
```

v0.1 内置工具：`current_time`、`save_note`、`list_notes`、`add_todo`、`list_todos`。
Agent 目前用规则意图匹配工具；后续计划改为 LLM function calling：
把注册表转成工具 schema 交给模型，由模型决定调哪个工具，
规则意图保留为离线兜底。

新增工具的约定：

- 处理函数只做一件事，参数与返回值用普通 dict/list，方便序列化；
- 读操作可直接执行；写操作、外部动作要标注风险等级，
  未来统一走「确认卡」流程；
- 每个新工具都要补测试。

## 免费大模型网关与聚合前台（v0.3）

`providers.py` 是核心：一个只收**免费/试用**服务的注册表（每家带
全类别模型目录，31 类共 328 个模型）+ 自动 fallback 网关。完整清单、额度与申请入口见
[FREE_MODELS.md](FREE_MODELS.md)（核查于 2026-12-24，以官网为准）。

### 注册表

每个 `Provider` 记录：id、名称、地区（CN/INTL）、类型
（`free` 真免费 / `trial` 试用额度）、前台分组（国内免费/国际免费/
试用额度）、免费模型目录 `models`、OpenAI-compatible `base_url`、
key 的环境变量名、默认模型与模型覆盖变量、免费额度说明、申请链接、备注
（如 Gemini 的地区限制、百炼的防扣费提醒）。模型名单核查于
2026-12-24、经常轮换，以官网为准。没有免费 API 的厂商
（DeepSeek、OpenAI、Anthropic 等）明确不进注册表，名单记在
`EXCLUDED_PROVIDERS` 与 FREE_MODELS.md。

默认顺序：**国内真免费**（智谱 → 魔搭 → 硅基流动）→
**国际真免费**（OpenRouter → Groq → Cloudflare → SambaNova →
Cohere → NVIDIA → Gemini）→ **试用额度**（百炼 → 火山方舟 →
腾讯 TokenHub → Kimi）。`XINYANG_PROVIDER_ORDER` 可自定义顺序，
`XINYANG_PROVIDER` 可指定默认一家或 `mock`。

### 网关逻辑（ModelGateway）

- 只尝试**已配置 key** 的 provider（Cloudflare 还需账号 ID；
  无默认模型的几家还需填 `*_MODEL`）；
- 传输层是 `llm.py` 的单次 OpenAI-compatible 调用，错误带 HTTP 状态码；
- 一家失败（429 限流、402/403 额度/权限、5xx、超时/网络错误等）
  自动切下一家；**429 后该家进入 60 秒内存冷却**（熔断），
  auto 模式期间跳过它，用户点名指定时仍可试；
- 全部失败或一家未配置时抛 `GatewayError`（带每次尝试明细），
  Agent 降级本地 mock 并向用户说明，不假装回复成功；
- `/api/providers` 返回每家状态、分组模型目录与人设，**绝不返回 key**；
  `/api/chat` 可带 `provider`+`model` 点选具体模型，响应带实际
  `provider` / `model` 与 `attempts` / `fallback`，前台据此显示
  「已自动切换到 X」；
- 网页一键配置：设置面板粘贴 Key → `POST /api/settings/key` →
  `settings.py` 存本机 `data/config.json`（0600、原子写、`.gitignore`
  忽略）；网关有效配置 = 文件打底 + 环境变量优先覆盖，现读现生效；
  `POST /api/settings/test` 发最小请求测连通性并回报原因（抹掉 key）；
  设置接口只允许 loopback 本机访问；
- v0.1 的 `XINYANG_LLM_*` 作为 `custom` provider 兼容保留
  （不在免费注册表内，费用自理），未显式排序时排最前。

人设在 `persona.py`：名字光枢、主人 lele、温暖直接的中文风格与
行为准则（先做事再汇报、记住重要信息、主动跟进、简洁不啰嗦），
`build_system_prompt()` 结合长期记忆生成系统提示词、注入每次调用；
前台设置可改名字/主人/风格，存本地配置、保存立即生效，前台头部
显示「光枢 · 自动选择免费模型」状态。这是把光枢的人设、记忆方式、
工作习惯写进原创系统、模型大脑来自免费网关的近似体验；
Muse 本体没有可供嵌入的 API，不能原样搬进来，不做本体复制。

后续可扩展：流式输出（SSE）、LLM function calling、用量/额度统计、
按任务类型路由不同模型、冷却状态持久化。

## Web 服务与 API

标准库 `ThreadingHTTPServer`，路由见 README 的 API 表。约定：

- 所有 JSON 响应 `application/json; charset=utf-8`，中文不转义；
- 错误统一返回 `{"error": "说明"}` 并带正确状态码（400/404/405/500）；
- 请求体大小上限 64KB；默认只监听 `127.0.0.1`。

## 扩展点：邮箱 / 日历 / 定时任务

这些能力都以「新工具 + 授权配置」的方式接入，不改 Agent 核心：

### 邮箱（后续规划）

- 新增 `tools_email.py`：`search_emails`、`read_email`、`draft_email`、`send_email`；
- 授权走 OAuth 或应用专用密码，凭据只存环境变量/本地安全存储；
- `send_email` 属外部动作，必须先把草稿给用户确认再发送；
- 可做「重要邮件提醒」：定时任务轮询新邮件，命中规则才通知。

### 日历（后续规划）

- 新增 `tools_calendar.py`：`list_events`、`create_event`、`find_free_time`；
- 与待办打通：带时间的待办可一键转日程；
- 每日简报里汇总今日日程。

### 定时任务（后续规划）

- 新增 `scheduler.py`：基于 `threading.Timer` / cron 表达式的轻量调度，
  任务存 SQLite（`jobs` 表：表达式、动作、启用状态、上次运行）；
- 典型任务：到点提醒、每日简报（天气+日程+待办）、定期整理笔记；
- 主动消息先落到 Web 界面/本地通知，多端渠道（v1.0）再扩展。

### 其他规划

- **知识库**：把 `notes/` 与用户文档建索引，回答时带引用来源；
- **权限层**：工具按风险分级（只读 / 本地写 / 外部动作），分级确认；
- **多端入口**：同一 Agent 核心，Web 之外再接消息渠道与移动端网页。

## 测试策略

`tests/` 使用标准库 `unittest`，零依赖运行：

- `test_memory.py`：四张表的存取、持久化重开、空内容校验；
- `test_tools.py`：注册表与内置工具；
- `test_agent.py`：mock 意图处理、假 LLM 分支、LLM 故障降级；
- `test_providers.py`：注册表分类与顺序、假传输层 fallback/熔断、
  无 key 降级、指定 provider、状态不泄露 key、人设与记忆注入；
- `test_v03.py`：模型目录分组/总数、设置保存/清除/0600/不泄露 key、
  env 优先、指定模型聊天、fallback 信息、测连通假传输、
  persona 注入与人设保存/读取/立即生效；
- `test_api.py`：payload 逻辑 + 真实 HTTP 服务的 health/providers/chat/错误码。

运行：`python3 -m unittest discover -s tests -v`
