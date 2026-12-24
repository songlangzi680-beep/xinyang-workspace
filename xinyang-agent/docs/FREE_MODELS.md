# 免费大模型清单（国内 + 国际）

信仰 Agent v0.2 内置多家**免费**大模型网关：只要配上任意一家的 API key
就能自由聊天；配多家时，一家限流/额度用完会自动切下一家（fallback）。

> ⚠️ 免费额度、模型名单、地区政策变化很快。本文信息核查于 **2026-12-24**，
> 一切以各官网最新页面为准。申请 key 前请先看官网的额度与计费说明。

分类说明：

- **真免费（free）**：长期免费层/免费模型，有速率或每日上限，但不用付费。
- **试用额度（trial）**：免费但会过期/用完，默认排在真免费之后；
  有些用完会自动转付费，务必看每家的防扣费提醒。

默认 fallback 顺序：**国内真免费 → 国际真免费 → 试用额度**。
可用 `XINYANG_PROVIDER_ORDER=bigmodel,openrouter,groq` 自定义顺序，
用 `XINYANG_PROVIDER=auto`（默认）或指定某一家（如 `XINYANG_PROVIDER=groq`）。

---

## 国内 · 真免费

| 服务 | 免费额度（2026-12-24） | 默认模型 | 环境变量 | 申请入口 |
| --- | --- | --- | --- | --- |
| 智谱 BigModel | `glm-4.7-flash` ¥0 | `glm-4.7-flash` | `BIGMODEL_API_KEY` | <https://open.bigmodel.cn> |
| ModelScope 魔搭 | 每日 Magicubes，约 125–500 次/天，非商用 | `Qwen/Qwen3.8-27B` | `MODELSCOPE_API_KEY` | <https://modelscope.cn> |
| SiliconFlow 硅基流动 | 部分小模型 ¥0 | `Qwen/Qwen3-8B` | `SILICONFLOW_API_KEY` | <https://cloud.siliconflow.cn> |

注意事项：

- **智谱**是国内首选：注册后在控制台创建 key，填 `BIGMODEL_API_KEY` 即可。
- **魔搭**可用模型名单会轮换，默认模型失效时用 `MODELSCOPE_MODEL` 换一个
  当前名单里的模型；免费额度限非商用。
- **硅基流动**只有标价 ¥0 的小模型免费，大模型收费。改 `SILICONFLOW_MODEL`
  前先确认该模型价格为 ¥0。

接口地址（OpenAI-compatible，一般不用改）：

- 智谱：`https://open.bigmodel.cn/api/paas/v4`
- 魔搭：`https://api-inference.modelscope.cn/v1`
- 硅基流动：`https://api.siliconflow.cn/v1`

## 国际 · 真免费

| 服务 | 免费额度（2026-12-24） | 默认模型 | 环境变量 | 申请入口 |
| --- | --- | --- | --- | --- |
| OpenRouter | `:free` 模型 20 RPM、50 次/天 | `openrouter/free` | `OPENROUTER_API_KEY` | <https://openrouter.ai/keys> |
| Groq | 约 100 次/天/模型 | `openai/gpt-oss-120b` | `GROQ_API_KEY` | <https://console.groq.com/keys> |
| Cloudflare Workers AI | 10,000 Neurons/天 | `@cf/openai/gpt-oss-120b` | `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID` | <https://dash.cloudflare.com> |
| SambaNova | 约 20 次/天/模型 | `gpt-oss-120b` | `SAMBANOVA_API_KEY` | <https://cloud.sambanova.ai> |
| Cohere | trial key 约 1,000 次/月，非生产 | `command-a-03-2025`（以官网为准） | `COHERE_API_KEY` | <https://dashboard.cohere.com/api-keys> |
| NVIDIA NIM | 免费 prototyping 额度 | 需自填 `NVIDIA_MODEL` | `NVIDIA_API_KEY` + `NVIDIA_MODEL` | <https://build.nvidia.com> |
| Google Gemini | 免费层（Flash 类） | `gemini-3.8-flash` | `GEMINI_API_KEY` | <https://aistudio.google.com/apikey> |

注意事项：

- **Gemini：中国大陆不在免费层支持地区内**，国内直连通常不可用；
  网关把它排在国际组最后，失败会自动跳过。
- **Cloudflare** 要同时填 API Token 和账号 ID，缺一不可。
- **NVIDIA** 没有内置默认模型：在 build.nvidia.com 选好模型后，
  把模型 ID 填到 `NVIDIA_MODEL`。
- **Cohere** trial key 限非生产用途；默认模型名以官网当前文档为准，
  不对就用 `COHERE_MODEL` 覆盖。
- 国际服务在国内的连通性因网络而异；多配几家，网关会自动绕开连不上的。

接口地址：

- OpenRouter：`https://openrouter.ai/api/v1`
- Groq：`https://api.groq.com/openai/v1`
- Cloudflare：`https://api.cloudflare.com/client/v4/accounts/{账号ID}/ai/v1`
- SambaNova：`https://api.sambanova.ai/v1`
- Cohere：`https://api.cohere.ai/compatibility/v1`
- NVIDIA：`https://integrate.api.nvidia.com/v1`
- Gemini：`https://generativelanguage.googleapis.com/v1beta/openai`

## 试用额度（免费但会过期，默认排最后）

| 服务 | 试用额度（2026-12-24） | 默认模型 | 环境变量 | 申请入口 |
| --- | --- | --- | --- | --- |
| 阿里云百炼 | 约 1M tokens/模型，90 天 | `qwen3.8-max` | `DASHSCOPE_API_KEY` | <https://bailian.console.aliyun.com> |
| 火山方舟 | 约 500k tokens/模型 | 需自填 `ARK_MODEL` | `ARK_API_KEY` + `ARK_MODEL` | <https://console.volcengine.com/ark> |
| 腾讯 TokenHub | 约 1M tokens/模型，2026-12-31 前领取 | 需自填 `TOKENHUB_MODEL` | `TOKENHUB_API_KEY` + `TOKENHUB_MODEL` | <https://cloud.tencent.com> |
| Moonshot Kimi | 新用户约 ¥15 体验券 | `kimi-k3.1-pro` | `MOONSHOT_API_KEY` | <https://platform.moonshot.cn> |

⚠️ **防自动扣费（很重要）**：

- **阿里百炼**：请在控制台开启 **Free Quota Only（仅使用免费额度）**，
  否则试用额度用完后可能自动按量扣费。
- **火山方舟 / 腾讯 TokenHub**：模型 ID 需在控制台开通后填入对应
  `*_MODEL` 环境变量；额度用完前留意控制台的计费设置，能关自动付费就关。
- **Kimi**：体验券用完即收费；不想付费就不要充值，余额耗尽后
  网关会自动切到下一家。

## 明确不接入（没有免费 API）

以下厂商目前**没有**可长期免费使用的 API，因此不进网关注册表：

DeepSeek、MiniMax、阶跃星辰 StepFun、Mistral、Together AI、
Hugging Face、GitHub Models（已退役）、OpenAI、Anthropic。

> 🚫 不要用网上所谓「免费 API key」分享站、泄露的 key 或来路不明的
> 反代服务：轻则随时失效、泄露你的对话，重则违反厂商条款导致封号。
> 只用各官网自己申请的 key。

## 怎么配置

最少配一家就能用。推荐申请顺序（国内用户）：

1. **智谱 BigModel** —— 国内直连、真免费，先拿它跑通；
2. **ModelScope 魔搭 / SiliconFlow** —— 再补一家国内真免费做 fallback；
3. **OpenRouter / Groq** —— 国际真免费，模型选择多；
4. 有余力再补 Cloudflare、SambaNova、Cohere、NVIDIA；
5. 试用额度（百炼等）最后考虑，并先做好防扣费设置。

```bash
export BIGMODEL_API_KEY="你的智谱key"
export OPENROUTER_API_KEY="你的OpenRouter key"   # 可选，多配多 fallback
python3 app.py
```

或参考 `.env.example` 把变量写进自己的环境。key 只从环境变量读取，
不会出现在 `/api/providers` 等任何接口返回里，也不要把真实 key 提交到 Git。

查看当前配置状态：

```bash
curl http://127.0.0.1:8000/api/health     # 已配置家数
curl http://127.0.0.1:8000/api/providers  # 每家是否已配置、额度说明（不含 key）
```

聊天时指定模型（不指定则自动 fallback）：

```bash
curl -X POST http://127.0.0.1:8000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"你好","provider":"bigmodel"}'
# provider 可选：auto（默认）/ mock（本地演示）/ 上表任意一家 id
```

## v0.1 兼容：自定义接口

v0.1 的 `XINYANG_LLM_API_KEY` / `XINYANG_LLM_BASE_URL` /
`XINYANG_LLM_MODEL` 仍然可用，作为 `custom` provider 接入网关，
未显式排序时排在最前。它不在免费注册表内：接什么服务、是否收费
由你自己负责。想**只用免费模型**，就不要设置 `XINYANG_LLM_API_KEY`。
