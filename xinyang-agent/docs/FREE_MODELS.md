# 免费大模型清单（国内 + 国际）

光枢 Agent 内置多家**免费**大模型网关与聚合前台：打开页面就能看到
全部已接入模型（210 家服务、331 个模型、31 个类别：聊天类 62 家 158 个，其中免费/试用 48 家 135 个、顶级自备 Key 14 家 23 个；其余 30 类 146 家 170 个，见文末全类别清单），只要配上任意一家的
API key 就能自由聊天；配多家时，一家限流/额度用完会自动切下一家
（fallback），回复下方会标注实际用的模型与切换记录。OVH 匿名免费
无需 key，在设置里填 `anonymous` 即可启用。

> ⚠️ 免费额度、模型名单、地区政策变化很快，模型名单经常轮换。
> 本文信息核查于 **2026-12-31**（联网核查各官网/官方文档与当日
> 免费层追踪记录交叉验证），一切以各官网最新页面为准。
> 申请 key 前请先看官网的额度与计费说明。

分类说明：

- **真免费（free）**：长期免费层/免费模型，有速率或每日上限，但不用付费。
- **试用额度（trial）**：免费但会过期/用完，默认排在真免费之后；
  有些用完会自动转付费，务必看每家的防扣费提醒。

默认 fallback 顺序：**国内真免费 → 国际真免费 → 试用额度**。
可用 `XINYANG_PROVIDER_ORDER=bigmodel,openrouter,groq` 自定义顺序，
用 `XINYANG_PROVIDER=auto`（默认）或指定某一家（如 `XINYANG_PROVIDER=groq`）。

## 聊天类模型目录（共 158 个，前台按类别→组展示）

### 国内免费

| 服务 | 模型目录（前台可选） | 免费额度 |
| --- | --- | --- |
| 智谱 BigModel | `glm-4.7-flash`、`glm-4-flash-250414`、`glm-4.6v-flash` | glm-4.7-flash 免费（¥0） |
| 美团 LongCat | `LongCat-Flash-Thinking-2601`、`LongCat-Flash-Chat`、`LongCat-Flash-Lite`、`LongCat-Flash-Omni-2603` | 每日免费额度：Chat/Thinking 约 500 万 tokens/天（申请提升后），Lite 约 5000 万/天 |
| ModelScope 魔搭 | `Qwen/Qwen3.8-27B`、`ZhipuAI/GLM-5.2`、`deepseek-ai/DeepSeek-V4.1-Flash`、`MiniMax/MiniMax-M3`、`nex-agi/Nex-N2.5-Pro`、`PaddlePaddle/ERNIE-4.5-300B-A47B-PT`、`meituan-longcat/LongCat-Flash-Lite` | 每日 Magicubes 额度，约 125–500 次/天 |
| SiliconFlow 硅基流动 | `Qwen/Qwen3-8B`、`Qwen/Qwen2.5-7B-Instruct`、`Qwen/Qwen3.5-4B`、`deepseek-ai/DeepSeek-R1-0528-Qwen3-8B`、`THUDM/GLM-4-9B-0414` | 部分小模型 ¥0 免费 |
| 科大讯飞星火 | `lite` | Spark Lite 永久免费（QPS 约 2，8K 上下文） |
| AMD Radeon Token Factory（中国） | `DeepSeek-V4-Flash`、`GLM-5.3-Flash`、`Qwen3.8-Flash-Next` | 免费共享 API：每日积分上限（北京时间 0 点重置），约 20 RPM；官方未公布具体 token 数 |
| 小红书 dots3-note | `dots3-note-preview` | Preview 免费体验：约 60 次/分钟、150 万 tokens/分钟；收费前会提前公告 |
| 商汤 SenseNova | `sensenova-6.8-flash-lite`、`deepseek-v4-flash` | 公测免费：通用+Flash-Lite 双积分池（5 小时/每周刷新；具体数值各来源冲突，以控制台为准） |
| 蚂蚁百灵 Ant Ling | `Ling-3.3-flash` | 每日免费 50 万 tokens/账号（输入+输出，凌晨发放、不结转；个别来源称 100 万，以控制台为准） |
| 云知声 Unisound U Plan | `u2-flash`、`u2-med` | U Plan Free ¥0/月：2,500 积分/周 + 500 积分/5 小时窗（官方估算高缓存命中约 6,000 万 tokens/周） |
| Gitee AI 模力方舟 MoArk | （控制台选模型 ID 填入设置） | 免费体验 token：100 次/天/账号（模型广场精选模型共享），无需绑卡 |
| 快手万擎 StreamLake | `kat-coder-air-v1`、`kat-coder-pro-v2.5` | KAT-Coder-Air 长期免费；新用户另有 KAT-Coder-Pro 约 2,000 万 tokens 体验额度 |

### 国际免费

| 服务 | 模型目录（前台可选） | 免费额度 |
| --- | --- | --- |
| OpenRouter | `openrouter/free`、`baidu/ernie-5.5-flash-preview:free`、`nvidia/nemotron-3-ultra-550b-a55b:free` | :free 模型 20 RPM、50 次/天 |
| Groq | `openai/gpt-oss-120b`、`openai/gpt-oss-20b`、`qwen/qwen3.8-27b` | 免费层约 100 次/天/模型 |
| Cloudflare Workers AI | `@cf/openai/gpt-oss-120b`、`@cf/openai/gpt-oss-20b`、`@cf/zai-org/glm-4.7-flash`、`@cf/google/gemma-4-26b-a4b-it` | 10,000 Neurons/天 |
| SambaNova | `gpt-oss-120b`、`gemma-4-31B-it` | 免费层约 20 次/天/模型 |
| Cohere | `command-a-03-2025` | trial key 约 1,000 次/月 |
| NVIDIA NIM | `moonshotai/kimi-k3.1-pro`、`z-ai/glm-5.3-flash`、`minimaxai/minimax-m3.1-flash`、`stepfun-ai/step-5-preview`、`nvidia/nemotron-3-ultra-550b-a55b`、`poolside/laguna-xs-2.1` | 免费 prototyping 端点，约 40 RPM（限测试评估，非生产） |
| OVHcloud AI Endpoints | `DeepSeek-V4.1-Flash-1017`、`Qwen3.5-397B-A17B`、`Qwen3.8-27B`、`Qwen3.6-27B`、`qwen3.6-35b-a3b`、`Qwen2.5-VL-72B-Instruct` | 匿名免费：2 次/分钟/IP/模型，无需注册绑卡 |
| Nous Portal | `upstage/solar-mini-4-5:free` | $0 免费档：轮换的 :free 模型（2026-12-31 仅 Solar Mini 4.5） |
| Google Gemini | `gemini-3.8-flash`、`gemini-4-hydrogen`、`gemini-3.5-flash-lite` | 免费层（Flash 类模型，有速率/每日上限） |
| Z.ai 智谱国际站 | `glm-4.7-flash`、`glm-4.5-flash`、`glm-4.6v-flash` | Flash 系列免费（输入/输出/缓存均 ¥0 口径）：约 1 次/秒、约 1,000 次/天（第三方口径） |
| Kilo Gateway | `kilo-auto/free`、`nvidia/nemotron-3-ultra-550b-a55b:free`、`nvidia/nemotron-3.5-lightning:free`、`nvidia/nemotron-3.5-super-vl:free`、`reflection/beam-free` | 免费模型轮换（2026-12-30 共 13 个）：匿名或带 key 均可，约 200 次/小时/IP |
| Vercel AI Gateway | `nvidia/nemotron-3.5-lightning-free`、`recursive/flint-v1.1`、`zai/glm-4.7-flash` | 每月 $5 免费额度（仅限 Free-Tier-eligible 模型子集）；一旦购买额度，免费额度永久停止 |
| Requesty | `nvidia/nemotron-3-ultra-550b-a55b`、`nvidia/nemotron-3.5-lightning-30b-a3b`、`google/gemma-4-31b-it`、`nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | 免费档 $0 无需绑卡：新组织约 200 次/天、20 RPM，仅免费模型 |
| LLM7.io | `gpt-oss:120b`、`gpt-oss:20b`、`gemma-3-27b` | ⚠️ 免费额度已不再公布（2026-12-04 核查限额页 404）：小模型集匿名/免费 token 可用，随时可能取消 |

### 试用额度

| 服务 | 模型目录（前台可选） | 免费额度 |
| --- | --- | --- |
| 阿里云百炼 | `qwen3.8-max`、`qwen3.8-flash` | 试用：约 1M tokens/模型，90 天内有效 |
| 火山方舟 |  | 试用：约 500k tokens/模型 |
| 腾讯 TokenHub | `hy4-flash`、`hunyuan-lite` | 试用：约 1M tokens/模型（2026-12-31 前领取）；hunyuan-lite 永久免费 |
| Moonshot Kimi | `kimi-k3.1-pro`、`kimi-k3`、`kimi-k2.7-code` | 试用：新用户约 ¥15 体验券 |
| 百度千帆 ERNIE | `DeepSeek-V3.1-250821`、`Qwen3-Coder-480B-A35B-Instruct`、`Qwen3-235B-A22B-Instruct-2507`、`Kimi-K2-Instruct`、`DeepSeek-R1-250528`、`ERNIE-4.5-Turbo-128K` | 试用：17 个指定模型各 100 万 tokens，3 个月（首次开通自动发放） |
| MiniMax | `MiniMax-M3`、`MiniMax-M3.1-Flash`、`MiniMax-M2.7` | 试用：新用户约 ¥15 体验金（约 60 天，以控制台为准） |
| Scaleway Generative APIs | `qwen3.5-397b-a17b`、`qwen3-235b-a22b-instruct-2507`、`qwen3.8-27b`、`qwen3.6-35b-a3b`、`deepseek-v4-flash-0731` | 试用：一次性 100 万 tokens（全模型共享） |
| Cerebras | `gpt-oss-120b`、`qwen-3.8-27b`、`inkling-2-small` | 试用：绑卡后 $5 额度，30 天有效（无永久免费层） |
| 百川智能 Baichuan | `Baichuan4-Turbo`、`Baichuan4-Air`、`Baichuan4` | 试用：新用户 ¥80 赠金，3 个月有效（官方折算约 1,000 万 Baichuan2-Turbo tokens） |
| 百度 AI Studio 星河社区 | `ernie-4.5-turbo-128k-preview`、`ernie-5.0-thinking-preview`、`ernie-4.5-turbo-vl`、`deepseek-r1` | 试用：每位开发者 100 万 tokens（千帆后端，OpenAI 兼容） |
| 小米 MiMo | `mimo-v2.6-flash`、`mimo-v2.6-pro`、`mimo-v2.6-pro-ultraspeed` | 试用：实名后新客 ¥5 赠金，40 天有效（另有邀请体验金） |
| 华为云 ModelArts Studio MaaS | `openpangu-2.0-flash`、`openpangu-2.0-pro`、`DeepSeek-V4-Flash` | 试用：新用户预置模型免费 tokens（口径冲突：约 100 万/模型 或 200 万/账号·服务，以控制台为准） |
| 金山云星流 StarFlow | （控制台选模型 ID 填入设置） | 试用：每个文本/视觉模型首次开通赠 100 万 tokens（160+ 模型：MiMo/GLM/DeepSeek/Qwen/MiniMax 等） |
| 七牛云 AI 推理 | `deepseek/deepseek-v4.1-flash`、`z-ai/glm-5.4`、`moonshotai/kimi-k3.1-pro`、`qwen/qwen4-max` | 试用：300 万 tokens 共享包（另有每日额度活动 2026-12-31 截止，以控制台为准） |
| PPIO 派欧云 | `deepseek/deepseek-v4.1-flash`、`deepseek/deepseek-v4-pro`、`zai-org/glm-5.3` | 试用：新用户约 ¥5 体验金（第三方口径，以控制台为准） |
| OpenCSG 传神社区 | `deepseek-v4.1-flash-1214`、`glm-5.2`、`kimi-k2.5` | 试用：新用户赠 50 额度（单位/有效期/能否用于 API 官方未说明，待核实；另有黑客松 Token 券） |
| Inception Labs Mercury | `mercury-3`、`mercury-2.5` | 试用：新账号一次性 1 亿 tokens（全模型共享），无需绑卡，1,000 RPM |
| Lightning AI Model APIs | `glm-5.3`、`lightning-ai/gpt-oss-120b` | 试用：新账号最高 4,000 万免费 tokens（15 RPM、12 万 tokens/分钟；注册送 5 credits，绑卡再送 25，12 个月过期） |
| Fireworks AI | `accounts/fireworks/models/glm-5p3-flash` | 试用：一次性 $1 starter credit；无支付方式时 10 RPM，额度耗尽且未绑卡会停服 |
| Telnyx Inference | `zai-org/GLM-5.3-Flash`、`Kimi-K3.1-Pro`、`DeepSeek-V4.1-Flash-1017` | 试用：新账号 $5 测试额度（口径冲突：另有 100 万 tokens/月说法未见于定价页，以账单为准） |
| AI21 Labs Jamba | `jamba-large`、`jamba-mini` | 试用：新账号 $10 额度，无需绑卡（有效期口径冲突：官网 7 天 / 文档 3 个月） |
| BytePlus ModelArk（字节国际站） | （控制台选模型 ID 填入设置） | 试用：每个语言模型 50 万免费 tokens（合计逾 1,000 万；视觉 200 万/模型），可开 Free Tokens Only 防扣费 |

说明：OpenRouter 的 `openrouter/free` 会自动路由到当下可用的免费模型，
也可点选具体 `:free` 模型（名单轮换）；火山方舟需在控制台选好模型后
把模型 ID 填到前台设置里；NVIDIA 只用标 Free Endpoint 的模型。

---

## 2026-12-31 新增接入（v0.5）

| 服务 | 类型 | 强在哪 | 免费额度 | 国内可用 |
| --- | --- | --- | --- | --- |
| 美团 LongCat | 国内真免费 | MoE 大模型，Thinking 版推理/Agent 强 | 每日约 500 万 tokens（Lite 5000 万，申请提升后） | ✅ 直连 |
| 科大讯飞星火 Lite | 国内真免费 | 永久免费兜底 | 不限总量，QPS 约 2 | ✅ 直连 |
| OVHcloud AI Endpoints | 国际真免费 | DeepSeek-V4.1-Flash、Qwen3.5-397B 等大参数开源模型 | 匿名 2 次/分钟/模型，无需注册 | ⚠️ 欧洲节点，看网络 |
| Nous Portal | 国际真免费 | 轮换 :free 模型（当前 Solar Mini 4.5） | $0 档（可能需绑卡 $0 结账） | ⚠️ 看网络 |
| 百度千帆 | 国内试用 | DeepSeek-V3.1、Qwen3-Coder-480B、Kimi-K2 等 | 17 模型各 100 万 tokens/3 个月 | ✅ 直连，需实名 |
| MiniMax | 国内试用 | MiniMax-M3 长上下文/编程 | 新用户约 ¥15 体验金 | ✅ 直连 |
| Scaleway | 国际试用 | Qwen3.5-397B、GLM/DeepSeek 等 | 一次性 100 万 tokens，需绑卡 | ⚠️ 看网络 |
| Cerebras | 国际试用 | GPT-OSS-120B 极速推理 | 绑卡 $5/30 天 | ⚠️ 看网络 |

同时扩充现有目录：NVIDIA 免费端点新增 Kimi K3.1 Pro、GLM-5.3-Flash、
MiniMax-M3.1-Flash、Step-5-Preview、Nemotron-3-Ultra 等并设为默认可选；
魔搭新增 Nex-N2.5-Pro、ERNIE-4.5-300B、LongCat-Flash-Lite；
腾讯 TokenHub 默认 hy4-flash 并标注 hunyuan-lite 永久免费；
Kimi 新增 K3/K2.7-Code；百炼新增 qwen3.8-flash；
OpenRouter 新增 Nemotron-3-Ultra :free。

⚠️ **防自动扣费**：试用组（百炼、方舟、TokenHub、Kimi、千帆、
MiniMax、Scaleway、Cerebras）额度用完可能转按量计费：百炼开
Free Quota Only；Scaleway/Cerebras 需绑卡；不想付费就不要充值。
OVH 相反：**不要填真实 key**（带 key 按量计费），填 `anonymous`
走匿名免费。Nous 免费档可能要求绑卡（$0 结账）。

**Gemini：中国大陆不在免费层支持地区内**，国内直连通常不可用。
国际服务在国内连通性因网络而异；多配几家，网关会自动绕开连不上的。

## 2026-12-31 新增接入（v0.7：再挖强大免费模型）

联网深挖后新增 **36 家服务、77 个模型**（聊天 26 家 62 个 + 其他类别
10 家 15 个），总数 210 家、331 个模型、31 类。强模型优先：

| 服务 | 类型 | 强在哪 | 免费额度 | 国内可用 |
| --- | --- | --- | --- | --- |
| 小红书 dots3-note | 国内真免费 | 280B MoE 多模态、512K 上下文、Apache 2.0 开源 | Preview 免费约 60 次/分钟、150 万 tokens/分钟 | ✅ 直连 |
| AMD Radeon Token Factory | 国内真免费 | DeepSeek-V4-Flash（1M 上下文）、GLM-5.3-Flash | 每日积分上限（0 点重置），官方未公布 token 数 | ✅ 直连 |
| 商汤 SenseNova | 国内真免费 | Flash-Lite 多模态 262K + DeepSeek-V4-Flash + 生图 | 公测双积分池（数值冲突，以控制台为准） | ✅ 直连 |
| 蚂蚁百灵 Ant Ling | 国内真免费 | Ling-3.3-flash 新一代 | 每日 50 万 tokens/账号 | ✅ 直连 |
| 云知声 U Plan | 国内真免费 | U2-Flash + 医疗/语音/OCR 资源包 | ¥0/月，2,500 积分/周 | ✅ 直连 |
| Gitee 模力方舟 MoArk | 国内真免费 | 100+ 开源模型精选 | 100 次/天/账号 | ✅ 直连 |
| 快手万擎 StreamLake | 国内真免费 | KAT-Coder 代码模型（Pro 官方口径 SWE-bench 73.4%） | Air 长期免费 + Pro 2,000 万 tokens 体验 | ✅ 直连 |
| Kilo Gateway | 国际真免费 | Nemotron-3-Ultra-550B :free 等轮换免费 | 约 200 次/小时/IP（⚠️ 可能记录提示词） | ⚠️ 看网络 |
| Requesty | 国际真免费 | Nemotron-3-Ultra-550B、Gemma-4-31B | 200 次/天、20 RPM，无需绑卡 | ⚠️ 看网络 |
| Vercel AI Gateway | 国际真免费 | Nemotron-3.5-Lightning 零价模型 | $5/月（仅 eligible 子集，买额度后永久停止） | ⚠️ 看网络 |
| Z.ai 智谱国际站 | 国际真免费 | GLM Flash 系列（含视觉） | Flash 免费，约 1,000 次/天 | ⚠️ 看网络 |
| LLM7.io | 国际真免费 | GPT-OSS-120B 等 | ⚠️ 额度已不公布，随时可能取消，只当兜底 | ⚠️ 看网络 |
| Inception Mercury | 国际试用 | 扩散 LLM、1M 上下文、极速 | 一次性 1 亿 tokens，无需绑卡 | ⚠️ 看网络 |
| Lightning AI | 国际试用 | GLM-5.3（753B/1M 上下文）等跨厂商 | 最高 4,000 万 tokens | ⚠️ 看网络 |
| 小米 MiMo | 国内试用 | MiMo-V2.6-Pro 1.02T/1M 上下文、MIT 开源 | 实名 ¥5 赠金/40 天 | ✅ 直连 |
| 百川 / AI Studio / 华为 MaaS / 金山星流 / 七牛 / PPIO / OpenCSG | 国内试用 | Baichuan4、ERNIE-5.0、盘古、160+ 模型广场、Kimi-K3.1-Pro 等 | ¥80 赠金 / 100 万 tokens / 每模型 100 万 / 300 万共享包等，见上表 | ✅ 直连 |
| Fireworks / Telnyx / AI21 / BytePlus | 国际试用 | GLM-5.3-Flash、Kimi-K3.1-Pro、Jamba 256K、Seed 系列 | $1 / $5 / $10 / 每模型 50 万 tokens | ⚠️ 看网络 |
| Pollinations 生图等 10 个类别条目 | 多模态/生图/语音/代码/文档/医疗 | dots/SenseNova 多模态、SenseNova/ERNIE/Pollinations 生图、U2 语音/OCR、百川医疗、KAT-Coder/Kilo 代码 | 见全类别清单 | 混合 |

⚠️ **防自动扣费（v0.7 新增家）**：试用组赠金/赠额用完多会转按量计费
（百川、MiMo、华为、金山、七牛、PPIO、OpenCSG、BytePlus 等），
不想付费就不要充值/绑卡；BytePlus 可开 Free Tokens Only；
Vercel 一旦购买额度免费额度永久停止；Kilo/Requesty 免费端点可能
记录提示词用于评估/训练，敏感内容勿发；LLM7 额度未公布只当兜底。
自动发现的免费判定已同步收紧：聚合网关只认带 free 标记的型号，
Z.ai 只认 Flash、快手只认 Air，积分池/精选子集类只认内置已核查名单，
付费模型不会被误加进免费目录自动调用。

> 未真连验证：本机无任何真实 Key，以上为注册表/前台分组/自动选择
> 接入 + 假传输层测试 + 冒烟；真实连通性、额度与型号以各官网控制台为准，
> 冲突口径已在每家备注里如实标注。

## 明确不接入（查了但不能免费接入，2026-12-31）

- **DeepSeek 官方**：无免费 API 层，预付费（免费的是网页/App；
  DeepSeek 模型可经魔搭/OVH/千帆/TokenHub 免费渠道用）。
- **Mistral 官方**：2026-11 起免费档不含 API 调用（Mistral 模型
  可经 OVH/Scaleway 等渠道用）。
- **阶跃星辰 StepFun 官方**：15 天试用已于 2026-08-24 结束，
  之后按量计费（Step-5 可经 NVIDIA 免费端点用）。小米 MiMo 已凭
  新客 ¥5 赠金进试用组（v0.7）。
- **OpenAI / Anthropic**：无免费 API；GPT-OSS 开源模型可经
  Groq/Cloudflare/SambaNova/Cerebras 免费或试用。
- **Together AI / GitHub Models**：无免费层 / 已退役（Together 的
  Ternary Bonsai 标价 Free 与「先充 $15 才能建 Key」口径冲突，未接入）。
- **OpenCode Zen 免费模型**：限官方客户端内使用，外部拿 public key
  调用属绕过限制，不接入。
- **Hugging Face 免费账号**：无月度免费额度（PRO 才有 $2/月）。
- **ChatAnywhere 等第三方中转/共享 key 站**：逆向代理性质，不接入。
- **微信小程序成长计划 / 银行 AI 权益信用卡**：限小程序场景 / 需办卡
  消费，不是通用 API，不接入。
- **中国电信天翼星辰 / Sybil**：活动已结束（2026-12-25）/ 免费到
  2027-01-01 即止，不接入。

> 🚫 不要用网上所谓「免费 API key」分享站、泄露的 key 或来路不明的
> 反代服务：轻则随时失效、泄露你的对话，重则违反厂商条款导致封号。
> 只用各官网自己申请的 key。


### 顶级模型（自备 Key）

> ⚠️ 顶级大模型（GPT、Claude、Gemini Pro、Grok、DeepSeek 旗舰等）
> **没有正规免费 API**。本组是自备官方 Key 接入：前台可见、设置页
> 粘贴你自己的官方 Key、手动点选才调用；自动选择免费优先，
> 默认绝不调用顶级模型、绝不默认产生费用（除非你显式设置
> `XINYANG_PREMIUM_AUTO=1`）。不用盗 key/共享 key/逆向代理。

| 服务 | 模型目录（前台可选） | 计费说明 |
| --- | --- | --- |
| OpenAI GPT（顶级·自备 Key） | `gpt-6.3-astra`、`gpt-6.2-sol`、`gpt-6-luna` | 无免费 API：付费按量（旗舰约 $8/$40 每百万 tokens） |
| Anthropic Claude（顶级·自备 Key） | `claude-opus-5-6`、`claude-sonnet-5-6` | 无免费 API：付费按量（Opus 约 $4/$20 每百万 tokens） |
| Google Gemini Pro（顶级·自备 Key） | `gemini-4-carbon`、`gemini-4-neon` | Pro/旗舰无免费层：付费按量（Flash 免费层见国际免费组） |
| xAI Grok（顶级·自备 Key） | `grok-4.7`、`grok-4.3` | 无免费层：预付费按量（旗舰约 $2/$6 每百万 tokens） |
| DeepSeek 旗舰（顶级·自备 Key） | `deepseek-v4-pro`、`deepseek-flash` | 官方无免费 API 层：预付费按量（Pro 峰时约 $1.32/$3.96 每百万 tokens） |
| 阿里 Qwen Max（顶级·自备 Key） | `qwen4-max` | 无免费 API：付费按量（Qwen4 Max 约 $1.50/$4.50 每百万 tokens；新用户试用见试用组百炼） |
| 智谱 GLM 旗舰（顶级·自备 Key） | `glm-5.4`、`glm-5.3-flash` | 旗舰无免费：付费按量（GLM-5.4 约 $1.40/$4.40 每百万 tokens；Flash 免费见国内免费组） |
| 月之暗面 Kimi 旗舰（顶级·自备 Key） | `kimi-k3.1-pro` | 无免费层：付费按量（K3.1 Pro 约 $2/$10 每百万 tokens；体验券见试用组） |
| MiniMax 旗舰（顶级·自备 Key） | `MiniMax-M4` | 无免费永久层：付费按量（M4 约 $0.80/$3.10 每百万 tokens；体验金见试用组） |
| 字节豆包 Seed（顶级·自备 Key） | `doubao-seed-2-2-turbo-261215`、`doubao-seed-2-1-pro-260628` | 无免费 API：付费按量（Seed-2.2-turbo 约 ¥3/¥15 每百万 tokens） |
| 百度文心 ERNIE（顶级·自备 Key） | `ernie-5.5-flash-preview` | 无免费 API：付费按量（ERNIE-5.5-Flash-Preview 约 ¥2/¥8 每百万 tokens；试用额度见试用组千帆） |
| 腾讯混元 Hy4（顶级·自备 Key） | `hy4`、`hy4-flash` | 旗舰无免费：付费按量（Hy4 约 ¥6/¥18 每百万 tokens；新人包/Lite 免费见试用组） |
| Mistral Large（顶级·自备 Key） | `mistral-large-4-0` | 无免费 API（2026-11 起免费档不含 API）：付费按量（Large 4 约 $0.70/$2.10 每百万 tokens） |
| Meta Llama（顶级·自备 Key） | `meta-llama/llama-4-maverick` | Meta 无免费官方 API：经 OpenRouter 正规付费渠道（约 $0.35/$1.00 每百万 tokens） |

型号核查于 2026-12-31（各官网/官方文档与当日价格追踪交叉验证）：
GPT-6.3 Astra、Claude Opus 5.6、Gemini 4 Carbon/Neon、Grok 4.7、
DeepSeek V4 Pro、Qwen4 Max、GLM-5.4、Kimi K3.1 Pro、MiniMax M4、
豆包 Seed-2.2-turbo、文心 ERNIE-5.5-Flash-Preview、混元 Hy4、
Mistral Large 4、Llama 4 Maverick（经 OpenRouter 正规付费渠道；
Meta 无官方免费 API，Meta Muse 官方接口待核实未接入）。
价格为核查日参考价，以各官网为准。

## 接口地址与环境变量

- 智谱 BigModel：`https://open.bigmodel.cn/api/paas/v4`，环境变量 `BIGMODEL_API_KEY`，申请入口 <https://open.bigmodel.cn>
- 美团 LongCat：`https://api.longcat.chat/openai/v1`，环境变量 `LONGCAT_API_KEY`，申请入口 <https://longcat.chat/platform>
- ModelScope 魔搭：`https://api-inference.modelscope.cn/v1`，环境变量 `MODELSCOPE_API_KEY`，申请入口 <https://modelscope.cn>
- SiliconFlow 硅基流动：`https://api.siliconflow.cn/v1`，环境变量 `SILICONFLOW_API_KEY`，申请入口 <https://cloud.siliconflow.cn>
- 科大讯飞星火：`https://spark-api-open.xf-yun.com/v1`，环境变量 `SPARK_API_KEY`，申请入口 <https://xinghuo.xfyun.cn>
- OpenRouter：`https://openrouter.ai/api/v1`，环境变量 `OPENROUTER_API_KEY`，申请入口 <https://openrouter.ai/keys>
- Groq：`https://api.groq.com/openai/v1`，环境变量 `GROQ_API_KEY`，申请入口 <https://console.groq.com/keys>
- Cloudflare Workers AI：`https://api.cloudflare.com/client/v4/accounts/{CLOUDFLARE_ACCOUNT_ID}/ai/v1`，环境变量 `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID`，申请入口 <https://dash.cloudflare.com>
- SambaNova：`https://api.sambanova.ai/v1`，环境变量 `SAMBANOVA_API_KEY`，申请入口 <https://cloud.sambanova.ai>
- Cohere：`https://api.cohere.ai/compatibility/v1`，环境变量 `COHERE_API_KEY`，申请入口 <https://dashboard.cohere.com/api-keys>
- NVIDIA NIM：`https://integrate.api.nvidia.com/v1`，环境变量 `NVIDIA_API_KEY`，申请入口 <https://build.nvidia.com>
- OVHcloud AI Endpoints：`https://oai.endpoints.kepler.ai.cloud.ovh.net/v1`，环境变量 `OVH_API_KEY`，申请入口 <https://endpoints.ai.cloud.ovh.net>
- Nous Portal：`https://inference-api.nousresearch.com/v1`，环境变量 `NOUS_API_KEY`，申请入口 <https://portal.nousresearch.com>
- Google Gemini：`https://generativelanguage.googleapis.com/v1beta/openai`，环境变量 `GEMINI_API_KEY`，申请入口 <https://aistudio.google.com/apikey>
- 阿里云百炼：`https://dashscope.aliyuncs.com/compatible-mode/v1`，环境变量 `DASHSCOPE_API_KEY`，申请入口 <https://bailian.console.aliyun.com>
- 火山方舟：`https://ark.cn-beijing.volces.com/api/v3`，环境变量 `ARK_API_KEY`，申请入口 <https://console.volcengine.com/ark>
- 腾讯 TokenHub：`https://tokenhub.tencentmaas.com/v1`，环境变量 `TOKENHUB_API_KEY`，申请入口 <https://cloud.tencent.com>
- Moonshot Kimi：`https://api.moonshot.cn/v1`，环境变量 `MOONSHOT_API_KEY`，申请入口 <https://platform.moonshot.cn>
- 百度千帆 ERNIE：`https://qianfan.baidubce.com/v2`，环境变量 `QIANFAN_API_KEY`，申请入口 <https://console.bce.baidu.com/qianfan>
- MiniMax：`https://api.minimaxi.com/v1`，环境变量 `MINIMAX_API_KEY`，申请入口 <https://platform.minimaxi.com>
- Scaleway Generative APIs：`https://api.scaleway.ai/v1`，环境变量 `SCALEWAY_API_KEY`，申请入口 <https://console.scaleway.com>
- Cerebras：`https://api.cerebras.ai/v1`，环境变量 `CEREBRAS_API_KEY`，申请入口 <https://cloud.cerebras.ai>
- AMD Radeon Token Factory（中国）：`https://developer.amd.com.cn/radeon/api/v1`，环境变量 `AMD_TOKEN_FACTORY_API_KEY`，申请入口 <https://developer.amd.com.cn>
- 小红书 dots3-note：`https://note3-prev-api.askdiandian.com/v1`，环境变量 `DOTS_API_KEY`，申请入口 <https://dots.ai/platform>
- 商汤 SenseNova：`https://token.sensenova.cn/v1`，环境变量 `SENSENOVA_API_KEY`，申请入口 <https://token.sensenova.cn>
- 蚂蚁百灵 Ant Ling：`https://api.ant-ling.com/v1`，环境变量 `ANT_LING_API_KEY`，申请入口 <https://api.ant-ling.com>
- 云知声 Unisound U Plan：`https://maas-api.unisound.com/v1`，环境变量 `UNISOUND_API_KEY`，申请入口 <https://maas.unisound.com>
- Gitee AI 模力方舟 MoArk：`https://api.moark.ai/v1`，环境变量 `MOARK_API_KEY`，申请入口 <https://ai.gitee.com>
- 快手万擎 StreamLake：`https://wanqing.streamlakeapi.com/api/gateway/v1/endpoints`，环境变量 `STREAMLAKE_API_KEY`，申请入口 <https://www.streamlake.com/product/wanqing>
- Z.ai 智谱国际站：`https://api.z.ai/api/paas/v4`，环境变量 `ZAI_API_KEY`，申请入口 <https://z.ai>
- Kilo Gateway：`https://ai-gateway.kilo.ai/api/v1`，环境变量 `KILO_API_KEY`，申请入口 <https://kilo.ai>
- Vercel AI Gateway：`https://ai-gateway.vercel.sh/v1`，环境变量 `VERCEL_AI_GATEWAY_API_KEY`，申请入口 <https://vercel.com/ai-gateway>
- Requesty：`https://router.requesty.ai/v1`，环境变量 `REQUESTY_API_KEY`，申请入口 <https://requesty.ai>
- LLM7.io：`https://api.llm7.io/v1`，环境变量 `LLM7_API_KEY`，申请入口 <https://llm7.io>
- 百川智能 Baichuan：`https://api.baichuan-ai.com/v1`，环境变量 `BAICHUAN_API_KEY`，申请入口 <https://platform.baichuan-ai.com>
- 百度 AI Studio 星河社区：`https://aistudio.baidu.com/llm/lmapi/v3`，环境变量 `BAIDU_AISTUDIO_API_KEY`，申请入口 <https://aistudio.baidu.com/account/accessToken>
- 小米 MiMo：`https://api.xiaomimimo.com/v1`，环境变量 `MIMO_API_KEY`，申请入口 <https://platform.xiaomimimo.com>
- 华为云 ModelArts Studio MaaS：`https://api.modelarts-maas.com/openai/v1`，环境变量 `HUAWEI_MAAS_API_KEY`，申请入口 <https://console.huaweicloud.com/modelarts>
- 金山云星流 StarFlow：`https://kspmas.ksyun.com/v1`，环境变量 `KINGSOFT_STARFLOW_API_KEY`，申请入口 <https://www.ksyun.com>
- 七牛云 AI 推理：`https://api.qnaigc.com/v1`，环境变量 `QINIU_API_KEY`，申请入口 <https://www.qiniu.com/products/ai-token-api>
- PPIO 派欧云：`https://api.ppio.com/openai/v1`，环境变量 `PPIO_API_KEY`，申请入口 <https://ppio.com>
- OpenCSG 传神社区：`https://opencsg.com/aigateway/v1`，环境变量 `OPENCSG_API_KEY`，申请入口 <https://opencsg.com>
- Inception Labs Mercury：`https://api.inceptionlabs.ai/v1`，环境变量 `INCEPTION_API_KEY`，申请入口 <https://platform.inceptionlabs.ai>
- Lightning AI Model APIs：`https://lightning.ai/api/v1`，环境变量 `LIGHTNING_API_KEY`，申请入口 <https://lightning.ai>
- Fireworks AI：`https://api.fireworks.ai/inference/v1`，环境变量 `FIREWORKS_API_KEY`，申请入口 <https://fireworks.ai>
- Telnyx Inference：`https://api.telnyx.com/v2/ai/openai`，环境变量 `TELNYX_API_KEY`，申请入口 <https://telnyx.com>
- AI21 Labs Jamba：`https://api.ai21.com/studio/v1`，环境变量 `AI21_API_KEY`，申请入口 <https://studio.ai21.com>
- BytePlus ModelArk（字节国际站）：`https://ark.ap-southeast.bytepluses.com/api/v3`，环境变量 `BYTEPLUS_API_KEY`，申请入口 <https://ai.byteplus.com/ark>
- OpenAI GPT（顶级·自备 Key）：`https://api.openai.com/v1`，环境变量 `OPENAI_API_KEY`，申请入口 <https://platform.openai.com/api-keys>
- Anthropic Claude（顶级·自备 Key）：`https://api.anthropic.com/v1`，环境变量 `ANTHROPIC_API_KEY`，申请入口 <https://console.anthropic.com>
- Google Gemini Pro（顶级·自备 Key）：`https://generativelanguage.googleapis.com/v1beta/openai`，环境变量 `GEMINI_PRO_API_KEY`，申请入口 <https://aistudio.google.com/apikey>
- xAI Grok（顶级·自备 Key）：`https://api.x.ai/v1`，环境变量 `XAI_API_KEY`，申请入口 <https://console.x.ai>
- DeepSeek 旗舰（顶级·自备 Key）：`https://api.deepseek.com`，环境变量 `DEEPSEEK_API_KEY`，申请入口 <https://platform.deepseek.com>
- 阿里 Qwen Max（顶级·自备 Key）：`https://dashscope.aliyuncs.com/compatible-mode/v1`，环境变量 `QWEN_MAX_API_KEY`，申请入口 <https://bailian.console.aliyun.com>
- 智谱 GLM 旗舰（顶级·自备 Key）：`https://open.bigmodel.cn/api/paas/v4`，环境变量 `GLM_FLAGSHIP_API_KEY`，申请入口 <https://open.bigmodel.cn>
- 月之暗面 Kimi 旗舰（顶级·自备 Key）：`https://api.moonshot.cn/v1`，环境变量 `KIMI_FLAGSHIP_API_KEY`，申请入口 <https://platform.moonshot.cn>
- MiniMax 旗舰（顶级·自备 Key）：`https://api.minimaxi.com/v1`，环境变量 `MINIMAX_FLAGSHIP_API_KEY`，申请入口 <https://platform.minimaxi.com>
- 字节豆包 Seed（顶级·自备 Key）：`https://ark.cn-beijing.volces.com/api/v3`，环境变量 `DOUBAO_API_KEY`，申请入口 <https://console.volcengine.com/ark>
- 百度文心 ERNIE（顶级·自备 Key）：`https://qianfan.baidubce.com/v2`，环境变量 `ERNIE_FLAGSHIP_API_KEY`，申请入口 <https://console.bce.baidu.com/qianfan>
- 腾讯混元 Hy4（顶级·自备 Key）：`https://tokenhub.tencentmaas.com/v1`，环境变量 `HUNYUAN_FLAGSHIP_API_KEY`，申请入口 <https://cloud.tencent.com>
- Mistral Large（顶级·自备 Key）：`https://api.mistral.ai/v1`，环境变量 `MISTRAL_API_KEY`，申请入口 <https://console.mistral.ai>
- Meta Llama（顶级·自备 Key）：`https://openrouter.ai/api/v1`，环境变量 `LLAMA_API_KEY`，申请入口 <https://openrouter.ai/keys>

## 怎么配置

**最简单：网页内一键配置（不用命令行）。** 启动后打开页面 →
右上角「⚙️ 设置」→ 找到一家（推荐智谱或 LongCat）→ 点「去免费申请 Key」
到官网免费注册创建 Key → 粘贴回设置面板 → 保存 → 测试连接。
OVH 填 `anonymous` 即可。Key 只保存在本机 `data/config.json`
（权限 0600，不进仓库，接口不回传明文）；设置接口只允许本机访问，
不要把服务暴露到公网。

推荐申请顺序（国内用户）：智谱 → LongCat → 魔搭/硅基流动 →
OpenRouter/Groq/OVH → 其余真免费 → 试用额度最后（先做好防扣费）。

```bash
export BIGMODEL_API_KEY="你的智谱key"
python3 app.py
curl http://127.0.0.1:8000/api/providers  # 每家状态与目录（不含 key）
```

## v0.1 兼容：自定义接口

`XINYANG_LLM_API_KEY` / `XINYANG_LLM_BASE_URL` / `XINYANG_LLM_MODEL`
仍可用作 `custom` provider，不在免费注册表内，费用自理。
想**只用免费模型**就不要设置它。

## 全类别清单（v0.6 全类别 + v0.7 新增 10 家，聊天之外的 30 类）

核查于 2026-12-31。`chat` 类可直接聊天调用；`media` 类为各家专用
生成/处理接口（目录与 Key 已接入，统一调用待对应功能页）；`local`
为开源权重本地自部署（无 Key 无费用）；`info` 为暂无公开 API，
仅登记研究进展与开源替代。顶级（premium）只能用自己的官方 Key，
自动选择默认绝不调用、绝不默认产生费用。同厂多类别共用一个 Key。

### 多模态（8 家：免费 5 / 试用 0 / 顶级 3）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 智谱 GLM 视觉 | `glm-4.6v-flash`、`glm-4.1v-thinking-flash`、`glm-4v-flash` | 免费/开源 | chat | Flash 视觉系列输入/输出免费（2026-12-26 核查） | 国内直连；与聊天共用智谱 Key。 |
| OVHcloud 视觉（匿名免费） | `Qwen2.5-VL-72B-Instruct` | 免费/开源 | chat | 匿名免费 2 RPM/IP/模型 | 设置页填 anonymous 启用；切勿填真实 OVH Key（会按量计费）。 |
| 硅基流动视觉/OCR | `PaddlePaddle/PaddleOCR-VL-1.5` | 免费/开源 | chat | 价格页标免费（2026-12-25 核查） | 国内直连；偏文档/OCR 理解。 |
| OpenAI GPT 视觉（顶级·自备 Key） | `gpt-6.3-astra` | 顶级·自备Key | chat | 无免费 API；旗舰约 $8/$40 每百万 token | 顶级付费，手动点选才调用；国内网络可用性以官方为准。 |
| Anthropic Claude 视觉（顶级·自备 Key） | `claude-opus-5-6` | 顶级·自备Key | chat | 无免费 API；约 $4/$20 每百万 token | 顶级付费，手动点选才调用。 |
| 阿里 Qwen VL 旗舰（顶级·自备 Key） | （设置里填模型 ID） | 顶级·自备Key | chat | 无免费 API；按量计费，型号以百炼控制台为准（待核实） | 在设置里填控制台的 VL 旗舰模型 ID；国内直连。 |
| 小红书 dots3-note 多模态（v0.7） | `dots3-note-preview` | 免费/开源 | chat | Preview 免费体验：约 60 次/分钟、150 万 tokens/分钟 | 280B MoE，文本/图片/视频/音频输入、512K 上下文；与聊天共用 dots Key；国内直连。 |
| 商汤 SenseNova 多模态（v0.7） | `sensenova-6.8-flash-lite` | 免费/开源 | chat | 公测免费双积分池（数值以控制台为准） | 多模态 262K 上下文；与聊天共用商汤 Key；国内直连。 |

### 图像生成（9 家：免费 4 / 试用 2 / 顶级 3）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 智谱 CogView 生图 | `cogview-3-flash` | 免费/开源 | media | CogView-3-Flash 按次免费（2026-12-14 官方价目核查） | 国内直连；CogView-4/GLM-Image 为付费，别选混。 |
| 硅基流动 Kolors 生图 | `Kwai-Kolors/Kolors` | 免费/开源 | media | 每图片免费（2026-12-14 价格中心核查） | 国内直连；同页 Qwen-Image 收费，别选混。 |
| 阿里百炼生图（试用额度） | `z-image-turbo`、`wan2.7-image`、`qwen-image-3.0` | 试用额度 | media | 新人额度 10–100 张/模型，90 天，仅华北2（2026-12-14 核查） | 试用额度用完转按量计费，注意关自动扣费/设告警。 |
| MiniMax 生图（顶级·自备 Key） | `MiniMax-H3-Image` | 顶级·自备Key | media | 无免费额度；1K 文生图约 ¥0.143/张 | 国内直连。 |
| 字节 Seedream 生图（顶级·自备 Key） | （设置里填模型 ID） | 顶级·自备Key | media | 输出图约 ¥0.12–0.20/张；模型 ID 以方舟控制台为准（待核实） | 在设置里填控制台模型 ID；国内直连。 |
| OpenAI 生图（顶级·自备 Key） | （设置里填模型 ID） | 顶级·自备Key | media | 无免费 API；型号与价格以官方为准（待核实） | 在设置里填官方生图模型 ID。 |
| 商汤 SenseNova 生图（v0.7） | `sensenova-u1-fast`、`sensenova-u1.5-lite` | 免费/开源 | media | 公测免费积分池内（以控制台为准） | 走 /v1/images/generations 专用接口；与聊天共用商汤 Key；国内直连。 |
| 百度 AI Studio ERNIE 生图（v0.7） | `ERNIE-Image-Turbo` | 试用额度 | media | 试用：开发者 100 万 tokens 额度内（以控制台为准） | 走 /images/generations 专用接口；与聊天共用 AI Studio token；国内直连。 |
| Pollinations 免费生图（v0.7） | `sana`、`black-forest-labs/flux.1-schnell` | 免费/开源 | media | Classic 匿名免费：约 45 秒/张/IP、≤768×768、带水印；注册 Quest 额度可解锁 FLUX 等 | 匿名 URL 方式无需 key（image.pollinations.ai/prompt/...）；新 API 需 key。国内连通性因网络而异。 |

### 视频生成（6 家：免费 1 / 试用 1 / 顶级 4）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 智谱 CogVideoX 视频 | `cogvideox-flash` | 免费/开源 | media | CogVideoX-Flash 按次免费（2026-12-25 核查） | 国内直连；最长约 10 秒。 |
| 阿里万相 Wan 视频（试用额度） | `wan2.6-t2v` | 试用额度 | media | 文生/图生视频各约 50 秒新人额度，90 天（2026-08 核查，待复核） | 模型 ID 以百炼控制台为准；开源 Wan 权重可自部署。 |
| MiniMax 海螺视频（顶级·自备 Key） | （设置里填模型 ID） | 顶级·自备Key | media | API 按量计费；国内版 App 免费非 API，型号以控制台为准 | 国内直连。 |
| 字节 Seedance 视频（顶级·自备 Key） | `Seedance 2.0` | 顶级·自备Key | media | 2026 文生视频榜首梯队；API 按量计费，模型 ID 以方舟控制台为准 | 国内直连；即梦 App 每日积分非 API。 |
| Google Veo 视频（顶级·自备 Key） | `Veo 3.1` | 顶级·自备Key | media | API 按秒计费约 $0.10 起；Flow 每日免费额度非 API | 国内不支持 Gemini API；带 SynthID 水印。 |
| 快手可灵 Kling 视频（顶级·自备 Key） | `Kling 3.0` | 顶级·自备Key | media | API 按量计费；App 每日积分非 API，型号以开放平台为准 | 国内直连。 |

### 语音（7 家：免费 4 / 试用 1 / 顶级 2）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 硅基流动语音识别 | `FunAudioLLM/SenseVoiceSmall`、`TeleAI/TeleSpeechASR` | 免费/开源 | media | 价格页标免费（2026-12-25 核查） | 国内直连；中英文识别。 |
| Groq Whisper 语音识别 | `whisper-large-v3-turbo`、`whisper-large-v3` | 免费/开源 | media | 免费层约 2000 次/天、8 小时音频/天（2026-11 核查） | 免绑卡；国内网络可用性以官方为准。 |
| ElevenLabs 语音合成/识别 | `eleven_v3` | 免费/开源 | media | 免费档 10000 credits/月约 10 分钟 TTS，支持中文（2026-12-24 核查） | 免费档非商用需署名；模型 ID 以官网为准（待核实）。 |
| 阿里百炼语音（试用额度） | （设置里填模型 ID） | 试用额度 | media | 新人额度：识别约 36000 秒、合成约 10000 字符，90 天 | 在设置里填控制台语音模型 ID；国内直连。 |
| MiniMax 语音（顶级·自备 Key） | （设置里填模型 ID） | 顶级·自备Key | media | 按量计费；型号以控制台为准（待核实） | 国内直连。 |
| OpenAI 语音（顶级·自备 Key） | （设置里填模型 ID） | 顶级·自备Key | media | 无免费 API；型号以官方为准（待核实） | 在设置里填官方语音模型 ID。 |
| 云知声 U2 语音（v0.7） | `U2-ASR`、`U2-TTS` | 免费/开源 | media | U Plan Free 资源包内（积分口径以控制台为准） | 语音识别/合成专用接口；与聊天共用 tp- Key；国内直连。 |

### 代码（7 家：免费 3 / 试用 2 / 顶级 2）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 百度千帆代码模型（试用额度） | `Qwen3-Coder-480B-A35B-Instruct` | 试用额度 | chat | 每模型 100 万 token/3 个月新人额度 | 国内直连；额度外按量计费。 |
| Kimi 代码模型（试用额度） | `kimi-k2.7-code` | 试用额度 | chat | 新人约 ¥15 代金券（以官网为准） | 国内直连。 |
| NVIDIA 代码模型（免费原型） | `poolside/laguna-xs-2.1`、`stepfun-ai/step-5-preview` | 免费/开源 | chat | 原型免费约 40 RPM，非生产用途 | 国内网络可用性以官方为准。 |
| Anthropic Claude 代码（顶级·自备 Key） | `claude-sonnet-5-6` | 顶级·自备Key | chat | 无免费 API；约 $4/$20 每百万 token | 顶级付费，手动点选才调用。 |
| OpenAI GPT 代码（顶级·自备 Key） | `gpt-6.2-sol` | 顶级·自备Key | chat | 无免费 API；按量计费 | 顶级付费，手动点选才调用。 |
| 快手 KAT-Coder 代码（v0.7） | `kat-coder-air-v1`、`kat-coder-pro-v2.5` | 免费/开源 | chat | Air 长期免费；Pro 新用户约 2,000 万 tokens 体验 | 代码生成/仓库级改代码；model 可能是推理点 ID，以控制台为准；国内直连。 |
| Kilo 免费代码模型（v0.7） | `kilo-auto/free`、`nvidia/nemotron-3.5-lightning:free` | 免费/开源 | chat | 免费模型轮换，约 200 次/小时/IP | ⚠️ 免费端点可能记录提示词；与聊天共用 Kilo Key（匿名亦可）。 |

### 推理（5 家：免费 2 / 试用 1 / 顶级 2）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 智谱 GLM-Z1 推理 | `glm-z1-flash` | 免费/开源 | chat | GLM-Z1-Flash 输入/输出免费（2026-12-26 核查） | 国内直连。 |
| 硅基流动推理小模型 | `THUDM/GLM-Z1-9B-0414` | 免费/开源 | chat | 价格页标免费 | 国内直连；9B 小模型，适合轻量推理。 |
| 百度千帆 DeepSeek-R1（试用额度） | `DeepSeek-R1-250528` | 试用额度 | chat | 每模型 100 万 token/3 个月新人额度 | 国内直连。 |
| DeepSeek 旗舰推理（顶级·自备 Key） | `deepseek-v4-pro` | 顶级·自备Key | chat | 官方无免费 API；峰时约 $1.32/$3.96 每百万 token | 国内直连；手动点选才调用。 |
| OpenAI GPT 推理（顶级·自备 Key） | `gpt-6.3-astra` | 顶级·自备Key | chat | 无免费 API；旗舰按量计费 | 顶级付费，手动点选才调用。 |

### 向量检索（5 家：免费 1 / 试用 2 / 顶级 2）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 硅基流动向量/重排 | `BAAI/bge-m3`、`BAAI/bge-reranker-v2-m3`、`BAAI/bge-large-zh-v1.5` | 免费/开源 | media | bge 系列价格页标免费（2026-12-25 核查） | 国内直连；可用于光枢记忆搜索。 |
| Voyage 向量/重排（试用额度） | `voyage-4-lite`、`rerank-3-lite` | 试用额度 | media | 每账号 2 亿免费 token（2026-12 核查） | 额度外约 $0.02/百万 token。 |
| Jina 向量/重排（试用额度） | `jina-embeddings-v5.1-omni-small`、`jina-reranker-v3.5` | 试用额度 | media | 新 Key 约 1000 万免费 token（2026-12 核查） | 模型 ID 以官网为准。 |
| Cohere Embed/Rerank（顶级·自备 Key） | `embed-5`、`rerank-5` | 顶级·自备Key | media | 按量计费约 $0.02–0.12/百万 token；型号以官网为准 | 顶级付费，手动使用。 |
| OpenAI 向量（顶级·自备 Key） | `text-embedding-3-large`、`text-embedding-3-small` | 顶级·自备Key | media | 无免费 API；约 $0.02–0.13/百万 token | 顶级付费。 |

### 3D生成（5 家：免费 1 / 试用 1 / 顶级 3）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| Meshy 3D（顶级·自备 Key） | `Meshy 7` | 顶级·自备Key | media | 免费档 100 积分/月但 API 需 Pro $20/月起（2026-12-21 核查） | 免费输出 CC BY 4.0；型号以官网为准。 |
| Tripo 3D（顶级·自备 Key） | `Tripo v3.1` | 顶级·自备Key | media | 免费档 200 积分/月非商用；API 约 $0.10–0.20/模型 | 文/图生 3D 榜首梯队。 |
| Rodin Hyper3D（顶级·自备 Key） | `Rodin Gen 2.5` | 顶级·自备Key | media | 免费预览、下载付费；API 需 Business 档起 | PBR 材质强。 |
| 腾讯混元 3D（开源自部署） | `Hunyuan3D` | 免费/开源 | local | 开放权重免费自托管；托管 API 按量计费 | 需自己的 GPU；国内团队开源。 |
| Hi3D（试用额度） | `Hi3D 3.0` | 试用额度 | media | 一次性 100 免费积分（2026-10 核查） | 超高分辨率图生 3D。 |

### 音乐生成（6 家：免费 3 / 试用 0 / 顶级 3）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| ElevenLabs 音乐 | `Eleven Music v2.5` | 免费/开源 | media | 免费档 10000 credits/月约 11 分钟音乐（2026-12 核查） | 免费档仅个人使用需署名；与语音共用 Key。 |
| Stable Audio 音乐 | `Stable Audio 3.0` | 免费/开源 | media | 免费档 50 积分/月约 12 首，含商用授权（2026-11 核查） | 开放权重年收入 <$1M 免费。 |
| MiniMax Music 3（开源自部署） | `MiniMax Music 3` | 免费/开源 | local | 开放权重免费；付费 API 2026-08 起不对新用户开放 | 需 NVIDIA GPU；注明出处可商用。 |
| Google Lyria 音乐（顶级·自备 Key） | `Lyria 4` | 顶级·自备Key | media | Gemini API 约 $0.10/首，无免费 API | 国内不支持 Gemini API。 |
| 阿里 HappyShrimp 音乐（顶级·自备 Key） | `HappyShrimp 2.0` | 顶级·自备Key | media | 约 ¥0.2/首，无免费额度；仅华北2 | 国内直连。 |
| Suno 音乐（暂无公开 API） | `Suno v6`、`Suno v6-mini` | 顶级·自备Key | info | 暂无公开接入：无官方 API；网页免费档 50 积分/天非商用 | 只能网页使用；勿用第三方逆向接口。 |

### 数字人（5 家：免费 2 / 试用 1 / 顶级 2）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| sync. labs 对口型 | `lipsync-2`、`sync-3` | 免费/开源 | media | 免费 3 次/月、每次最长 15 秒，免绑卡（2026-12 核查） | 口型同步专用接口。 |
| 腾讯智影数字人 | `腾讯智影` | 免费/开源 | info | 免费档 10 分钟/月 1080p 无水印；API 仅部分开放 | 国内直连；以网页使用为主。 |
| D-ID 数字人（试用额度） | `D-ID Expressive Avatars` | 试用额度 | media | API 试用 14 天、最多 3 分钟视频带水印 | 图片建数字人、实时对话。 |
| HeyGen 数字人（顶级·自备 Key） | `HeyGen Avatar IV` | 顶级·自备Key | media | 免费档 3 条/月带水印；API 需 Pro 档起 | 口型与表情梯队领先。 |
| 硅基智能数字人（顶级·自备 Key） | （设置里填模型 ID） | 顶级·自备Key | media | 基础版约 ¥399/月起；型号以官网为准 | 国内服务器、中文优化。 |

### 文档（5 家：免费 4 / 试用 0 / 顶级 1）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 硅基流动文档 OCR | `PaddlePaddle/PaddleOCR-VL-1.5` | 免费/开源 | media | 价格页标免费 | 国内直连。 |
| MinerU 文档解析（开源自部署） | `MinerU` | 免费/开源 | local | 开源免费自部署，PDF 转 Markdown/表格 | 上海 AI 实验室开源。 |
| PaddleOCR（开源自部署） | `PaddleOCR` | 免费/开源 | local | 开源免费自部署 | 百度开源。 |
| Mistral OCR（顶级·自备 Key） | （设置里填模型 ID） | 顶级·自备Key | media | 按量计费；型号以官网为准（待核实） | 在设置里填官方 OCR 模型 ID。 |
| 云知声 U2 OCR 文档（v0.7） | `U2-OCR` | 免费/开源 | media | U Plan Free 资源包内（积分口径以控制台为准） | OCR 专用接口；与聊天共用 tp- Key；国内直连。 |

### 翻译（4 家：免费 2 / 试用 2 / 顶级 0）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 硅基流动混元翻译 | `tencent/Hunyuan-MT-7B` | 免费/开源 | chat | 价格页标免费 | 国内直连；专用翻译模型。 |
| 百度翻译 API | `百度翻译通用文本` | 免费/开源 | media | 标准版约 100 万字符/月免费（待官网复核） | 国内直连；QPS 有限。 |
| DeepL 翻译 API（试用额度） | `DeepL API` | 试用额度 | media | API 免费档一次性约 100 万字符（2026-12 核查） | 欧语质量强；免费档禁商用。 |
| Google 翻译 API（试用额度） | `Google Cloud Translation` | 试用额度 | media | 每月前 50 万字符免费，需绑卡开通计费 | 超额自动扣费，设预算告警。 |

### 智能体（5 家：免费 2 / 试用 0 / 顶级 3）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| Browser Use（开源） | `browser-use` | 免费/开源 | local | 开源库免费；云端浏览器约 $0.06/小时 | 配合免费聊天模型即可跑浏览器智能体。 |
| Cua 电脑智能体（开源） | `Cua` | 免费/开源 | local | 开源工具包免费，支持 macOS/Windows/Linux | 自备模型 Key 或免费模型。 |
| Claude Computer Use（顶级·自备 Key） | `claude-sonnet-5-6` | 顶级·自备Key | media | 无免费 API；按 token 计费，无工具费 | 需自备电脑/浏览器执行动作。 |
| OpenAI Computer 工具（顶级·自备 Key） | `gpt-6.2-sol` | 顶级·自备Key | media | 无免费 API；按 token 计费 | Responses API computer 工具。 |
| Gemini Computer Use（顶级·自备 Key） | `gemini-4-hydrogen` | 顶级·自备Key | media | 不在免费层；按 token 计费 | 国内不支持 Gemini API。 |

### 世界模型（6 家：免费 2 / 试用 1 / 顶级 3）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| NVIDIA Cosmos 世界模型（开源自部署） | `Cosmos 3` | 免费/开源 | local | 开放权重可商用（OpenMDW-1.1），自部署免费 | 需大显存 GPU；面向机器人/驾驶仿真。 |
| 腾讯混元世界模型（开源自部署） | `HY-World 2.0` | 免费/开源 | local | 开源权重自部署免费（许可见模型卡） | 可走动 3D 世界生成。 |
| Decart Oasis 世界模型（试用额度） | `Oasis 3` | 试用额度 | media | 有免费起始额度；之后约 $0.02/秒 | 实时可交互世界，API 接入。 |
| World Labs Atlas（顶级·自备 Key） | `Atlas` | 顶级·自备Key | media | 价格未公布（2026-12 核查）；前代 Marble 2027-01-08 退役 | 空间智能世界生成。 |
| Google Genie 世界模型（顶级·自备 Key） | `Genie 4` | 顶级·自备Key | media | AI Ultra 订阅 + API 计量，无免费层 | 国内不支持。 |
| Odyssey 世界模型（暂无公开 API） | `Odyssey-2 Pro` | 顶级·自备Key | info | 暂无公开接入：API 为原型、需单独洽谈；有免费研究预览演示 | 研究阶段。 |

### 具身机器人（6 家：免费 4 / 试用 0 / 顶级 2）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| NVIDIA GR00T 机器人（开源自部署） | `GR00T N1.7` | 免费/开源 | local | 开放权重可商用（NVIDIA Open Model License） | 人形机器人 VLA，需机器人硬件与 GPU。 |
| Physical Intelligence π 系列（开源自部署） | `π0.5`、`π0-FAST`、`π0` | 免费/开源 | local | openpi 开源权重免费 | 最新 π*0.6 权重未公开。 |
| OpenVLA（开源自部署） | `OpenVLA` | 免费/开源 | local | MIT 开源免费 | 学术 VLA 基线。 |
| 宇树 UnifoLM（开源·非商用） | `UnifoLM-VLA-0` | 免费/开源 | local | 开源权重 CC BY-NC-SA，非商用 | 国内团队；商用需另谈。 |
| Gemini Robotics（暂无公开 API） | `Gemini Robotics` | 顶级·自备Key | info | 暂无公开接入：仅合作伙伴与受信测试者 | 开源替代见 GR00T/π0.5。 |
| Figure Helix（暂无公开 API） | `Helix` | 顶级·自备Key | info | 暂无公开接入：完全闭源 | 开源替代见 GR00T/π0.5。 |

### 科学（4 家：免费 4 / 试用 0 / 顶级 0）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| Corollary 科学模型 API | `ESMFold`、`Boltz-2`、`Chai-1` | 免费/开源 | media | 免费账号 30000 credits/月约 1000 次 ESMFold，免绑卡（2026-12 核查） | 217 个开放科学模型统一 API。 |
| AlphaFold Server | `AlphaFold 3` | 免费/开源 | info | 免费服务器 30 任务/天，非商用；权重不开放 | 网页提交，无通用 API。 |
| Boltz-2（开源自部署） | `Boltz-2` | 免费/开源 | local | MIT 开源可商用自部署 | 蛋白-配体复合物与亲和力预测。 |
| ESM 蛋白模型（开源自部署） | `ESMFold`、`ESM3` | 免费/开源 | local | 开源权重免费（版本许可见模型卡） | 单序列快速折叠。 |

### 天气（3 家：免费 3 / 试用 0 / 顶级 0）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| Open-Meteo 天气 API | `Open-Meteo Forecast` | 免费/开源 | media | 非商用免费 API，免 Key（以官网条款为准） | 数值预报数据接口，非大模型本身。 |
| 华为盘古气象（开源自部署） | `Pangu-Weather` | 免费/开源 | local | 开源权重自部署免费（许可见仓库） | 全球中期天气预报。 |
| DeepMind GraphCast（开源自部署） | `GraphCast` | 免费/开源 | local | 开源权重自部署免费 | 需气象再分析数据输入。 |

### 医疗法律金融（8 家：免费 4 / 试用 1 / 顶级 3）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| Google MedGemma 医疗（开源自部署） | `MedGemma` | 免费/开源 | local | 开放权重免费下载 | 研究用途，不作诊断依据。 |
| BioMistral 医疗（开源自部署） | `BioMistral 7B` | 免费/开源 | local | 开源免费 | PubMed 语料续训。 |
| DISC-LawLLM 法律（开源自部署） | `DISC-LawLLM` | 免费/开源 | local | 开源免费（复旦 DISC） | 中文法律咨询/文书。 |
| FinGPT 金融（开源自部署） | `FinGPT` | 免费/开源 | local | 开源框架免费微调 | 金融情感/问答。 |
| Google MedLM 医疗（顶级·企业） | `MedLM` | 顶级·自备Key | info | 暂无公开自助接入：企业医疗渠道 | 开源替代 MedGemma。 |
| BloombergGPT 金融（暂无公开 API） | `BloombergGPT` | 顶级·自备Key | info | 暂无公开接入：仅彭博终端订阅内 | 开源替代 FinGPT。 |
| Harvey 法律（暂无公开 API） | `Harvey` | 顶级·自备Key | info | 暂无公开自助接入：律所企业订阅 | 开源替代 DISC-LawLLM。 |
| 百川医疗 Baichuan-M3（v0.7） | `Baichuan-M3-Plus` | 试用额度 | chat | 试用：新用户 ¥80 赠金内（3 个月） | 医疗大模型，仅供参考非诊断；与聊天共用百川 Key；国内直连。 |

### 端侧小模型（6 家：免费 6 / 试用 0 / 顶级 0）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| Qwen 端侧小模型（本地离线） | `Qwen3.5 2B`、`Qwen3.5 4B`、`Qwen3 1.7B` | 免费/开源 | local | 开源免费，手机本地离线运行（量化后约 1–2.1GB） | 经 Ollama/llama.cpp 本地服务接入光枢。 |
| Gemma 端侧小模型（本地离线） | `Gemma 4 E2B`、`Gemma 4 E4B` | 免费/开源 | local | Apache 2.0 免费，文字/图片/音频多模态 | E2B 适合 8GB 内存手机。 |
| Llama 端侧小模型（本地离线） | `Llama 3.2 3B`、`Llama 3.2 1B` | 免费/开源 | local | 开放权重免费（Llama 许可） | 英语为主。 |
| Phi-4 Mini（本地离线） | `Phi-4 Mini` | 免费/开源 | local | MIT 开源免费 | 数学逻辑强，英语最佳。 |
| MiniCPM 端侧模型（本地离线） | `MiniCPM5` | 免费/开源 | local | 开源免费（面壁智能） | 中文端侧梯队。 |
| Apple 端侧基础模型（暂无公开 API） | `Apple Foundation Models` | 免费/开源 | info | 暂无跨平台接入：仅 iOS/macOS 框架内免费调用 | 苹果设备专属。 |

### 网络安全（5 家：免费 3 / 试用 0 / 顶级 2）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| Groq 安全模型 | `openai/gpt-oss-safeguard-20b` | 免费/开源 | chat | Groq 免费层额度内（2026-12 核查） | 内容安全分类；模型 ID 以 Groq 控制台为准（待核实）。 |
| Semgrep 代码安全扫描（开源本地） | `Semgrep` | 免费/开源 | local | 开源免费本地运行 | 规则扫描找漏洞。 |
| CodeQL 代码分析（开源本地） | `CodeQL` | 免费/开源 | local | 开源免费（GitHub） | 语义代码查询找漏洞。 |
| Claude 安全审计（顶级·自备 Key） | `claude-opus-5-6` | 顶级·自备Key | chat | 无免费 API；按量计费 | 漏洞分析与修复建议。 |
| GPT 安全审计（顶级·自备 Key） | `gpt-6.3-astra` | 顶级·自备Key | chat | 无免费 API；按量计费 | 漏洞分析与修复建议。 |

### 时间序列（5 家：免费 5 / 试用 0 / 顶级 0）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| Amazon Chronos-2（开源自部署） | `Chronos-2` | 免费/开源 | local | Apache 2.0 开源可商用 | 零样本销量/温度等数字预测。 |
| Google TimesFM（开源自部署） | `TimesFM 2.5`、`TimesFM 3.0` | 免费/开源 | local | 2.5 版 Apache 2.0；3.0 权重非商用（2026-10 核查） | 商用请用 2.5 或 BigQuery。 |
| Timer-S1 时序模型（开源自部署） | `Timer-S1` | 免费/开源 | local | Apache 2.0 开源（清华+字节） | 8.3B MoE 大型时序模型。 |
| Datadog Toto（开源自部署） | `Toto 2.0` | 免费/开源 | local | Apache 2.0 开源 | 可观测性/运维指标预测。 |
| Salesforce Moirai（开源·非商用） | `Moirai 2.0` | 免费/开源 | local | CC-BY-NC-4.0 非商用开源 | 任意变量时序预测。 |

### 决策（4 家：免费 3 / 试用 0 / 顶级 1）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| Decision Transformer（开源自部署） | `Decision Transformer` | 免费/开源 | local | 开源免费研究代码 | 离线强化学习序列决策。 |
| MuZero 系（开源复现） | `MuZero (open reimplementation)` | 免费/开源 | local | 官方无公开 API；开源复现免费 | 规划+概率判断研究模型。 |
| Ray RLlib 决策训练（开源本地） | `RLlib` | 免费/开源 | local | 开源免费本地训练 | 强化学习决策工具箱。 |
| GPT 决策分析（顶级·自备 Key） | `gpt-6.3-astra` | 顶级·自备Key | chat | 无免费 API；按量计费 | 选项概率与利弊分析（通用模型承担）。 |

### 全模态实时（3 家：免费 1 / 试用 1 / 顶级 1）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 阿里 Qwen Omni 实时（试用额度） | `qwen3.8-omni-flash-realtime` | 试用额度 | media | 新人 100 万 token/90 天，华北2（2026-12-16 核查） | 音视频实时对话可打断，WebSocket 接入；国内直连。 |
| Gemini Live 实时 | `Gemini 3.8 Live` | 免费/开源 | media | 免费层有输入/输出额度（以官网为准，2026-09 核查） | 国内不支持 Gemini API。 |
| OpenAI Realtime（顶级·自备 Key） | `gpt-realtime-2.1`、`gpt-realtime-2.1-mini` | 顶级·自备Key | media | 无免费 API；音频约 $32/$64 每百万 token | 实时语音对话可打断。 |

### 脑机神经（3 家：免费 1 / 试用 0 / 顶级 2）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| Braindecode 脑电解码（开源本地） | `Braindecode`、`EEGNet` | 免费/开源 | local | 开源免费本地运行 | EEG 信号分类研究工具箱，需脑电设备数据。 |
| Neuralink 脑机（暂无公开 API） | `Neuralink N1` | 顶级·自备Key | info | 暂无公开接入：临床试验阶段，无开发者 API | 开源替代 Braindecode。 |
| Synchron 脑机（暂无公开 API） | `Synchron Stentrode` | 顶级·自备Key | info | 暂无公开接入：临床阶段 | 开源替代 Braindecode。 |

### 触觉力觉（3 家：免费 2 / 试用 0 / 顶级 1）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| LingBot-Touch 触觉基础模型（开源自部署） | `LingBot-Touch Tiny`、`LingBot-Touch Small` | 免费/开源 | local | 开源权重免费（蚂蚁灵波，2026-11 发布） | 跨压阻/磁/视觉触觉传感器统一表征。 |
| HTT 异构触觉模型（开源研究） | `Heterogeneous Tactile Transformer` | 免费/开源 | local | 论文开源研究（2026-06） | 多传感器共享潜空间。 |
| GelSight 触觉传感（硬件） | `GelSight Mini` | 顶级·自备Key | info | 暂无云 API：触觉传感器硬件约 $499/个 | 配合 LingBot-Touch 使用。 |

### 空间智能（3 家：免费 2 / 试用 0 / 顶级 1）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| SpaceDrive 空间推理（开源研究） | `SpaceDrive` | 免费/开源 | local | Apache 2.0 开源代码（CVPR 2026） | 3D 位置编码空间推理。 |
| VGGT 3D 重建（开源自部署） | `VGGT` | 免费/开源 | local | 开源权重自部署（许可见仓库） | 图片到 3D 几何理解；版本待官网复核。 |
| World Labs 空间智能（顶级·自备 Key） | `Atlas` | 顶级·自备Key | media | 价格未公布（2026-12 核查） | 与世界模型共用 Key。 |

### 自动驾驶（4 家：免费 2 / 试用 0 / 顶级 2）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| UniAD 端到端智驾（开源研究） | `UniAD` | 免费/开源 | local | 开源研究代码免费 | 感知-预测-规划统一；研究用途。 |
| DriveVLM 智驾大模型（开源研究） | `DriveVLM` | 免费/开源 | local | 论文开源（清华+理想） | VLM 思维链驾驶推理。 |
| Tesla FSD（暂无公开 API） | `Tesla FSD` | 顶级·自备Key | info | 暂无公开接入：整车闭源系统 | 开源替代 UniAD/DriveVLM。 |
| Waymo Driver（暂无公开 API） | `Waymo Driver` | 顶级·自备Key | info | 暂无公开接入：车队运营系统 | 开源替代 UniAD/DriveVLM。 |

### 嗅觉（2 家：免费 1 / 试用 0 / 顶级 1）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 电子鼻气体识别（开源研究） | `E-Nose ML pipelines` | 免费/开源 | local | 暂无公开云 API：开源机器学习管线+气体传感器阵列自建 | 研究阶段；需电子鼻硬件采集数据。 |
| Osmo 数字嗅觉（暂无公开 API） | `Osmo Principal Odor Map` | 顶级·自备Key | info | 暂无公开接入：研究与企业合作阶段 | 气味分子图谱研究。 |

### 味觉（1 家：免费 1 / 试用 0 / 顶级 0）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 电子舌味觉识别（开源研究） | `E-Tongue ML pipelines` | 免费/开源 | local | 暂无公开云 API：开源机器学习管线+电化学传感器自建 | 研究阶段；需电子舌硬件。 |

### 生理信号（3 家：免费 3 / 试用 0 / 顶级 0）

| 服务 | 模型 | 档位 | 接口 | 额度/价格 | 备注 |
| --- | --- | --- | --- | --- | --- |
| LingSante-Pulse 生理信号（开源自部署） | `LingSante-Pulse-1.0` | 免费/开源 | local | MIT 开源权重免费（蚂蚁百灵，2026-11 发布） | 心电/脉搏/脑电/肌电统一编码；研究用途非医疗诊断。 |
| ECG-FM 心电基础模型（开源自部署） | `ECG-FM` | 免费/开源 | local | 开源权重免费 | 心电信号表征；研究用途。 |
| PaPaGei 脉搏基础模型（开源自部署） | `PaPaGei` | 免费/开源 | local | 开源权重免费 | PPG 脉搏信号表征；研究用途。 |

## v0.8 动态自动接入更新（2026-12-31）

「🔄 模型更新」面板：公开追踪源（OpenRouter 零价模型列表、models.dev
定价为 0 目录）+ 已配置渠道官方 `/models`，定期（默认每天，可开关/改
间隔）或手动「立即检查更新」；新免费模型自动接入注册表目录与自动选择
（免费优先），失效自动下线，更新日志与最近发现（来源/接入状态）前台
可见。付费不自动加入；未知新渠道只登记「待核实」不自动调用；盗
key/共享 key/逆向代理来源永不接入。会记录请求内容的渠道（AMD Token
Factory、Kilo 免费端点）标隐私提醒、只作备用通道排自动选择最后。

动态帖子逐条核对（2026-12-31）：小红书 dots3-note-prev 已接入（Key 放
`api-key` 请求头已适配）；AMD 中国站 Token Factory 已接入（每日重置、
备用+隐私标注）；七牛 Conatus 每日约 1 亿 Token 活动 2026-12-31 停调
（需实名、额度用尽拒绝不扣费，已标注）；E2B 代码沙箱已补接入（代码
类别、一次性约 $100 额度、部分账号 $5 卡验证不可退已标注）；腾讯
TokenHub 已登记通道（每模型 100 万 Tokens、12-31 截止、需冻结余额，
lele 无余额决定不领，不催领）；混元3D 3.6 已接入 3D 生成类别；SCNet
已补接入（新用户约 1000 万 Token、12-31 截止、赠额用完自动扣现金
余额防扣费警告）；OpenRouter 零价格模型约 18 个、每日 50 次上限，已
纳入公开动态自动发现。总数 210 家、331 个模型、31 类。
