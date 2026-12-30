# 训练自己的「光枢大模型」：路线与工具

lele 的要求：「自主研发出来自己的强大大模型，自己的产品独一无二，
然后训练大模型，自己品牌」。这份文档说清能做到什么、怎么做。

## 诚实的前提

- **从零预训练前沿大模型做不到**：那需要成千上万张高端显卡跑数月、
  海量高质量数据，成本以亿元计。任何说个人能「从零训出 GPT 级模型」
  的都是骗局。
- **能做到且独一无二的路线**：在开源基座模型（Qwen 等，Apache 等
  开源协议）上，用 lele 自己的对话、记忆、说话风格数据做 **LoRA 微调**，
  得到「光枢大模型」——它懂 lele、是光枢的性格、数据不出本机，
  全世界只有这一份。这就是自己的品牌产品。
- 模型能力上限由基座决定：4B/7B 小模型聊天、写作、代码辅助够用，
  但比不上云端大模型。所以光枢 Agent 的设计是**自己的模型优先 +
  免费云端大模型自动兜底**，两者都用。

## 全流程（每一步都有现成工具）

### 1. 导出训练集（本机）

```bash
python3 training/export_dataset.py
# → training/data/train.jsonl（对话+记忆，自动清洗去重、抹掉疑似 key）
```

个人对话通常几百条，适合人设/风格微调。想更聪明，叠加公开中文
指令数据集（在魔搭/Hugging Face 上搜中文 SFT 数据集，注意其协议），
把 JSONL 合并后一起训。

### 2. 去免费显卡训练（见 FREE_GPU_TRAINING.md）

首选魔搭免费 Notebook（24G 显存）。上传 `train.jsonl` 和
`training/train_lora.py`，在 GPU 环境执行：

```bash
pip install torch transformers peft trl datasets accelerate
python3 train_lora.py --data train.jsonl \
    --base Qwen/Qwen3-4B-Instruct --out guangshu-model --epochs 3 --train
```

先不加 `--train` 跑一遍看配置（dry-run）。基座模型名以官网
最新开源名单为准；显存不够就换更小的基座或调小 `--batch`。

### 3. 下载模型回本机并跑成本地服务

把 `guangshu-model` 文件夹下载回来，任选一种方式跑成
OpenAI-compatible 接口：

- **Ollama**（最简单）：把 LoRA 合并/转 GGUF 后 `ollama create guangshu -f Modelfile`，
  服务地址 `http://127.0.0.1:11434/v1`；
- **vLLM**：`vllm serve guangshu-model --port 8001`，
  地址 `http://127.0.0.1:8001/v1`；
- **llama.cpp**：转 GGUF 后 `llama-server -m guangshu.gguf --port 8080`。

### 4. 接入光枢 Agent 自动选择

```bash
export GUANGSHU_LOCAL_BASE_URL=http://127.0.0.1:11434/v1
export GUANGSHU_LOCAL_MODEL=guangshu
python3 app.py
```

接入后：自动选择**优先用光枢大模型**，它挂了/答不好时自动切
免费云端模型；前台模型目录里会出现「光枢大模型（本地自研）」。

### 5. 评估

```bash
GUANGSHU_LOCAL_BASE_URL=http://127.0.0.1:11434/v1 \
python3 training/eval_model.py
```

关键词粗检 + lele 亲自聊天检查。效果不好就加数据、加 epoch 重训，
免费 GPU 每周/每月都有新额度，可以持续迭代——这就是「自己的模型
越训越懂自己」。

## 文件清单

| 文件 | 作用 |
|---|---|
| `training/export_dataset.py` | 对话/记忆 → 训练集 JSONL（清洗去重） |
| `training/train_lora.py` | LoRA 微调（默认 dry-run，`--train` 真训） |
| `training/eval_model.py` | 本地模型评估（固定问题集） |
| `docs/FREE_GPU_TRAINING.md` | 免费显卡渠道核查与各渠道操作步骤 |
