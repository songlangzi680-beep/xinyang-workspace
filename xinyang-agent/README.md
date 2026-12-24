# ✨ 信仰 Agent

**lele 的个人智能体系统** —— 一个从零开始、属于自己的 Agent 骨架。

愿每一次记录，都有光；每一次出发，都有方向。

> 这是原创的个人项目：目标是逐步长成一个能聊天、能记忆、能办事的个人智能体，
> 而不是任何现有产品的复制品。

## 功能（v0.1 MVP）

- 💬 **Web 聊天界面**：中文单页界面，带快捷按钮
- 🧠 **记忆**：SQLite 持久化对话历史与长期记忆（「记住：……」）
- 🛠️ **工具**：当前时间、保存/列出笔记、添加/列出待办
- 🤖 **大模型适配层**：OpenAI-compatible API，环境变量配置
- 🎭 **本地演示模式**：不配 API key 也能跑，靠意图识别演示工具调用
- 📦 **零第三方依赖**：只用 Python 3 标准库，克隆下来就能启动

## 快速开始

需要 Python 3.10+。

```bash
cd xinyang-agent
python3 app.py
# 或
python3 -m xinyang_agent
```

然后打开浏览器访问 <http://127.0.0.1:8000>，就能和信仰 Agent 聊天了。

试试对它说：

- `记一下：明天去看日出` → 保存笔记
- `我的笔记` → 列出笔记
- `提醒我晚上给妈妈打电话` → 添加待办
- `我的待办` → 列出待办
- `记住：我喜欢喝乌龙茶` → 写入长期记忆
- `现在几点` → 查询时间

## 配置大模型（可选）

不配置也能用（本地演示模式）。想让它真正自由聊天，设置环境变量：

```bash
export XINYANG_LLM_API_KEY="你的 API key"
export XINYANG_LLM_BASE_URL="https://api.openai.com/v1"   # 任何 OpenAI-compatible 接口
export XINYANG_LLM_MODEL="gpt-4o-mini"
python3 app.py
```

也可以参考 `.env.example`。注意：

- API key 只从环境变量读取，代码里没有任何写死的密钥；
- `.env`、数据库文件都已被 `.gitignore` 忽略，不要把真实密钥提交到 Git。

其他可选配置：`XINYANG_HOST`（默认 `127.0.0.1`）、`XINYANG_PORT`（默认 `8000`）、
`XINYANG_DB_PATH`（默认 `data/xinyang.db`）。

## API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/` | 聊天页面 |
| GET | `/api/health` | 健康检查：`{"status":"ok", ...}` |
| POST | `/api/chat` | 发送消息：`{"message":"你好"}` → `{"reply":"...","tool":null,"mode":"mock"}` |
| GET | `/api/history` | 最近对话 |
| GET | `/api/notes` | 笔记列表 |
| GET | `/api/todos` | 待办列表 |
| GET | `/api/tools` | 已注册工具列表 |

```bash
curl http://127.0.0.1:8000/api/health
curl -X POST http://127.0.0.1:8000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"记一下：平安夜建了仓库"}'
```

## 架构一览

```
浏览器（web/index.html）
        │  HTTP / JSON
        ▼
┌─────────────────┐   ┌──────────────────┐
│  server.py      │──▶│  agent.py        │  意图识别 → 工具 / LLM / mock
│  Web 服务与路由  │   │  Agent 核心       │
└─────────────────┘   └───────┬──────────┘
                              │
              ┌───────────────┼────────────────┐
              ▼               ▼                ▼
       ┌────────────┐  ┌────────────┐  ┌────────────┐
       │ tools.py   │  │ llm.py     │  │ memory.py  │
       │ 工具注册表  │  │ 大模型适配  │  │ SQLite 记忆 │
       └────────────┘  └────────────┘  └────────────┘
```

更详细的设计见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

## 项目结构

```
xinyang-agent/
├── app.py                  # 启动入口
├── xinyang_agent/
│   ├── __main__.py         # python3 -m xinyang_agent
│   ├── config.py           # 环境变量配置
│   ├── agent.py            # Agent 核心：意图、工具、回复
│   ├── memory.py           # SQLite 记忆层
│   ├── tools.py            # 工具注册表与内置工具
│   ├── llm.py              # OpenAI-compatible 适配层
│   ├── server.py           # Web 服务与 API 路由
│   └── web/index.html      # 聊天页面
├── docs/ARCHITECTURE.md    # 架构文档
├── tests/                  # unittest 测试
├── .env.example            # 配置示例（只有占位符）
└── .gitignore
```

## 运行测试

```bash
python3 -m unittest discover -s tests -v
```

## 路线图

- **v0.1（当前）**：聊天界面 + 记忆 + 笔记/待办工具 + LLM 适配 + mock 演示
- **v0.2**：LLM 工具调用（function calling）、流式回复、对话搜索
- **v0.3**：定时任务与提醒（到点主动发消息）、每日简报
- **v0.4**：接入邮箱与日历（读邮件、查日程、建日程，需用户授权）
- **v0.5**：文件与知识库（把笔记/文档喂给它，带引用回答）
- **v1.0**：多端入口（手机网页/消息渠道）、权限与确认机制完善、可长期自托管

## 安全说明

- 服务默认只监听 `127.0.0.1`，不对公网开放；如需远程访问，请自行加反向代理与鉴权。
- 密钥只走环境变量；数据库只存本地。
- 涉及发消息、删数据等外部动作的工具，未来会加「先确认再执行」的机制。

---

<div align="center">

Made with ❤️ by lele & 信仰

</div>
