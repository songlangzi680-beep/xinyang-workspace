# ✨ 信仰 Agent

**lele 的个人智能体系统** —— 一个从零开始、属于自己的 Agent 骨架。

愿每一次记录，都有光；每一次出发，都有方向。

> 这是原创的个人项目：目标是逐步长成一个能聊天、能记忆、能办事的个人智能体。
>
> **关于「把信仰接进来」**：v0.3 把信仰的**人设、记忆方式、工作习惯**
> 写进了系统（`xinyang_agent/persona.py`，可在前台设置里改），
> 模型大脑来自免费大模型网关。Muse 本体没有可供嵌入的 API，
> 不能原样搬进任何自建系统——这里做的是尽可能接近「和信仰聊天」的体验，
> 不是任何现有智能体本体的复制。

## 功能（v0.3 免费大模型聚合前台 + 信仰人设）

- ✨ **信仰人设一等公民**：名字、主人、说话风格、行为准则
  （先做事再汇报、记住重要信息、主动跟进、简洁不啰嗦）写在
  `persona.py`，每次调用模型都注入；前台「⚙️ 设置」里可改，保存立即生效
- 🤖 **聚合模型前台**：打开就能看到全部已接入的免费大模型——
  14 家服务、29 个模型，按「国内免费 / 国际免费 / 试用额度」分组，
  带搜索；顶部「🤖 自动选择（免费优先，自动切换）」默认开启，
  一家限流自动切下一家，回复下方会标注实际用的模型与切换记录
- 🔑 **网页内一键配置**：设置面板里每家都有「去免费申请 Key」链接，
  把 Key 粘贴进来保存即可（存本机 `data/config.json`，权限 0600，
  接口不回传明文）；还能一键测试连接。未配置的模型灰显但可见
- 🧠 **记忆**：SQLite 持久化对话历史与长期记忆（「记住：……」）
- 🛠️ **工具**：当前时间、保存/列出笔记、添加/列出待办
- 🆓 **多家免费大模型网关**：智谱、魔搭、硅基流动、OpenRouter、Groq、
  Cloudflare、SambaNova、Cohere、NVIDIA、Gemini
  + 百炼、火山方舟、腾讯 TokenHub、Kimi 试用；详见
  [docs/FREE_MODELS.md](docs/FREE_MODELS.md)
- 🎭 **本地演示模式**：不配任何 API key 也能跑，靠意图识别演示工具调用
- 📦 **零第三方依赖**：只用 Python 3 标准库，克隆下来就能启动

前台长这样（示意）：

```
┌────────────────────────────────────────────────┐
│ ✨ 信仰        信仰 · 自动选择免费模型 · 已配置 1/14 家  [⚙️ 设置] │
│ 👋 还没配置？免费领一个智谱 Key 粘贴进来就能聊（横幅引导）        │
│                                                        │
│   你好，lele，我是信仰 ✨                                │
│                                                        │
│ [🤖 自动选择（免费优先，自动切换）      点开看全部免费模型 ▾] │
│   🔍 搜索模型…                                          │
│   国内免费：智谱 glm-4.7-flash… 魔搭 Qwen… 硅基流动…      │
│   国际免费：OpenRouter / Groq / Cloudflare…（未配置灰显）  │
│   试用额度：百炼 / 火山方舟 / 腾讯 / Kimi                  │
│ [和信仰说点什么…                              ] [发送]  │
└────────────────────────────────────────────────┘
```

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

## 配置免费大模型（可选，推荐）

不配置也能用（本地演示模式）。想让它真正自由聊天，最简单的方法
**不用碰命令行**：

1. 启动后打开页面，点右上角「⚙️ 设置」；
2. 找到**智谱 BigModel**（国内直连、真免费，首选），
   点「去免费申请 Key」到官网免费注册、创建 Key；
3. 把 Key 粘贴回设置面板，点「保存」，再点「测试连接」确认；
4. 回到聊天区，顶部保持「🤖 自动选择」，直接聊。

多配几家会自动 fallback（一家限流切下一家）。Key 只保存在本机
`data/config.json`（权限 0600，已被 `.gitignore` 忽略，绝不进仓库），
接口只回「已配置/未配置」，不回传明文。设置接口只允许本机访问；
**不要把服务暴露到公网**。

也可以用环境变量配置（环境变量优先于网页保存）：

```bash
export BIGMODEL_API_KEY="你的智谱key"          # 国内真免费，首选
export OPENROUTER_API_KEY="你的OpenRouter key" # 可选，国际真免费
python3 app.py
```

完整清单、额度、申请入口与防扣费提醒见
[docs/FREE_MODELS.md](docs/FREE_MODELS.md)，全部环境变量见 `.env.example`。
要点：

- 默认顺序：国内真免费 → 国际真免费 → 试用额度；
  可用 `XINYANG_PROVIDER_ORDER=bigmodel,openrouter,groq` 自定义，
  `XINYANG_PROVIDER=auto|mock|<某一家id>` 选默认模型；
- 只尝试已配置 key 的 provider；429 限流后该家冷却 60 秒再试；
- 试用额度（百炼等）会过期、可能自动转付费，务必看文档里的防扣费提醒；
- API key 来自网页设置保存的本地 `data/config.json` 或环境变量
  （环境变量优先），代码里没有任何写死的密钥，
  任何接口都不会返回 key 明文；`.env`、`data/` 与数据库已被 `.gitignore` 忽略；
- v0.1 的 `XINYANG_LLM_*` 自定义接口仍兼容（custom provider），
  不在免费注册表内，费用自理；只想用免费模型就不要设置它。

其他可选配置：`XINYANG_HOST`（默认 `127.0.0.1`）、`XINYANG_PORT`（默认 `8000`）、
`XINYANG_DB_PATH`（默认 `data/xinyang.db`）。

## API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/` | 聊天页面 |
| GET | `/api/health` | 健康检查：版本、已配置家数、模型总数、人设 |
| GET | `/api/providers` | 14 家状态 + 29 个免费模型目录（分组，不含 key） |
| POST | `/api/chat` | 发送消息：`{"message":"你好","provider":"auto"}` 或指定 `{"provider":"bigmodel","model":"glm-4.7-flash"}` → 回复含实际 `provider`/`model`、`attempts`、`fallback`（自动切换记录） |
| GET | `/api/settings/providers` | 设置面板数据：每家额度/申请链接/是否已配置/来源（不含 key，仅本机） |
| POST | `/api/settings/key` | 保存粘贴的 Key：`{"provider":"bigmodel","key":"..."}`（仅本机，不回传明文） |
| POST | `/api/settings/clear` | 清除网页保存的 Key：`{"provider":"bigmodel"}`（也可 `DELETE /api/settings/key`） |
| POST | `/api/settings/test` | 测试连接（最小请求）：`{"provider":"bigmodel"}` |
| GET/POST | `/api/settings/persona` | 读取/保存信仰人设（名字/主人/风格，保存立即生效） |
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
       │ tools.py   │  │ providers  │  │ memory.py  │
       │ 工具注册表  │  │ 免费模型网关 │  │ SQLite 记忆 │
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
│   ├── providers.py        # 免费模型注册表+模型目录 + 网关（fallback/熔断）
│   ├── persona.py          # 「信仰」人设：风格/行为准则，生成系统提示词
│   ├── settings.py         # 网页一键配置的本地存储（data/config.json，0600）
│   ├── llm.py              # OpenAI-compatible 单次调用（传输层）
│   ├── server.py           # Web 服务与 API 路由
│   └── web/index.html      # 聊天页面
├── docs/
│   ├── ARCHITECTURE.md     # 架构文档
│   └── FREE_MODELS.md      # 国内外免费大模型清单与配置指南
├── tests/                  # unittest 测试
├── .env.example            # 配置示例（只有占位符）
└── .gitignore
```

## 运行测试

```bash
python3 -m unittest discover -s tests -v
```

## 路线图

- **v0.1**：聊天界面 + 记忆 + 笔记/待办工具 + LLM 适配 + mock 演示
- **v0.2**：多家免费大模型网关（国内+国际、自动 fallback、429 熔断）
- **v0.3（当前）**：聚合前台（29 个模型分组目录+搜索、自动切换展示）、
  网页内一键配置 Key、信仰人设一等公民（可编辑、注入每次调用）
- **v0.4**：LLM 工具调用（function calling）、流式回复、定时任务与提醒、每日简报
- **v0.5**：接入邮箱与日历（读邮件、查日程、建日程，需用户授权）
- **v0.6**：文件与知识库（把笔记/文档喂给它，带引用回答）
- **v1.0**：多端入口（手机网页/消息渠道）、权限与确认机制完善、可长期自托管

## 安全说明

- 服务默认只监听 `127.0.0.1`，不对公网开放；设置接口（能写 Key）
  额外只允许本机访问。如需远程访问，请自行加反向代理与鉴权，
  且不要把设置接口暴露出去。
- 密钥只存本机（`data/config.json` 0600 或环境变量）；数据库只存本地。
- 涉及发消息、删数据等外部动作的工具，未来会加「先确认再执行」的机制。

---

<div align="center">

Made with ❤️ by lele & 信仰

</div>
