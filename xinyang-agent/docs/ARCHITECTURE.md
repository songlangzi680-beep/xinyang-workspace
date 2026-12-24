# 信仰 Agent 架构文档

本文档说明 v0.1 MVP 的模块划分、数据流、记忆与工具设计，
以及后续接入邮箱 / 日历 / 定时任务的扩展点。

## 设计原则

1. **零第三方依赖起步**：只用 Python 标准库，先把骨架跑通，再按需引入框架。
2. **模块边界清晰**：Web、Agent、工具、记忆、LLM 互不纠缠，每层可单独测试和替换。
3. **没有密钥也能演示**：LLM 未配置时降级为本地 mock，工具意图照常工作。
4. **数据在自己手里**：记忆存本地 SQLite，密钥只走环境变量。
5. **外部动作先确认**（规划中）：发消息、删数据等不可逆操作，执行前必须经用户确认。

## 模块一览

| 模块 | 文件 | 职责 |
| --- | --- | --- |
| 配置 | `xinyang_agent/config.py` | 从环境变量读 host/port/数据库路径/LLM 配置 |
| Web 服务 | `xinyang_agent/server.py` | HTTP 路由、JSON 编解码、错误返回、静态聊天页 |
| 聊天页 | `xinyang_agent/web/index.html` | 单页中文聊天界面（原生 HTML/CSS/JS） |
| Agent 核心 | `xinyang_agent/agent.py` | 意图识别、工具分发、组装 LLM 上下文、mock 回复 |
| 工具 | `xinyang_agent/tools.py` | 工具注册表 + 内置工具（时间/笔记/待办） |
| 记忆 | `xinyang_agent/memory.py` | SQLite：对话、长期记忆、笔记、待办 |
| LLM 适配 | `xinyang_agent/llm.py` | OpenAI-compatible Chat Completions 调用与错误处理 |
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
      │             ├─ 已配置 LLM ──▶ 组装 system + 长期记忆 + 最近对话
      │             │                  ──▶ llm.chat() ──▶ 回复
      │             │                  （失败则降级 mock 并说明原因）
      │             └─ 未配置 LLM ──▶ 本地 mock 回复
      ├─ 3. 助手回复写入 messages 表
      └─ 4. 返回 {"reply": ..., "tool": 工具名或 null, "mode": "tool|llm|mock"}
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
Agent 目前用规则意图匹配工具；v0.2 计划改为 LLM function calling：
把注册表转成工具 schema 交给模型，由模型决定调哪个工具，
规则意图保留为离线兜底。

新增工具的约定：

- 处理函数只做一件事，参数与返回值用普通 dict/list，方便序列化；
- 读操作可直接执行；写操作、外部动作要标注风险等级，
  未来统一走「确认卡」流程；
- 每个新工具都要补测试。

## LLM 适配层

`llm.py` 只依赖标准库 `urllib`，调用 OpenAI-compatible
`POST {base_url}/chat/completions`。配置项：

- `XINYANG_LLM_API_KEY`：密钥（只从环境变量读）
- `XINYANG_LLM_BASE_URL`：接口地址，可换任何兼容服务
- `XINYANG_LLM_MODEL`：模型名

错误统一抛 `LLMError`，Agent 捕获后降级 mock 并向用户说明，
不假装回复成功。后续可扩展：流式输出（SSE）、多模型路由、用量统计。

## Web 服务与 API

标准库 `ThreadingHTTPServer`，路由见 README 的 API 表。约定：

- 所有 JSON 响应 `application/json; charset=utf-8`，中文不转义；
- 错误统一返回 `{"error": "说明"}` 并带正确状态码（400/404/405/500）；
- 请求体大小上限 64KB；默认只监听 `127.0.0.1`。

## 扩展点：邮箱 / 日历 / 定时任务

这些能力都以「新工具 + 授权配置」的方式接入，不改 Agent 核心：

### 邮箱（v0.4 规划）

- 新增 `tools_email.py`：`search_emails`、`read_email`、`draft_email`、`send_email`；
- 授权走 OAuth 或应用专用密码，凭据只存环境变量/本地安全存储；
- `send_email` 属外部动作，必须先把草稿给用户确认再发送；
- 可做「重要邮件提醒」：定时任务轮询新邮件，命中规则才通知。

### 日历（v0.4 规划）

- 新增 `tools_calendar.py`：`list_events`、`create_event`、`find_free_time`；
- 与待办打通：带时间的待办可一键转日程；
- 每日简报里汇总今日日程。

### 定时任务（v0.3 规划）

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
- `test_api.py`：payload 逻辑 + 真实 HTTP 服务的 health/chat/错误码。

运行：`python3 -m unittest discover -s tests -v`
