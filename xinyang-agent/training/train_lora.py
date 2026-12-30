#!/usr/bin/env python3
"""「光枢大模型」LoRA 微调脚本：在免费 GPU 上把开源小模型训成自己的模型。

诚实说明（先看 docs/TRAINING.md 与 docs/FREE_GPU_TRAINING.md）：
- 从零预训练前沿大模型需要海量算力与数据（成千上万张显卡跑数月），
  个人和免费 GPU 做不到，本项目不假装能做到。
- 可行路线：在开源小模型（如 Qwen3-4B / Qwen2.5-7B-Instruct，
  以官网最新开源名单为准）基础上，用 lele 自己的对话/记忆数据做
  LoRA 微调，得到独一无二的「光枢大模型」——懂 lele、是光枢的说话方式。
- 本脚本默认 --dry-run 只打印配置与命令，不真训练；真训练需在
  免费 GPU 环境（魔搭/Kaggle/Colab 等）安装 torch/transformers/peft/trl。

用法（免费 GPU Notebook 里）：
    pip install torch transformers peft trl datasets accelerate
    python3 train_lora.py --data train.jsonl --base Qwen/Qwen3-4B-Instruct \
        --out guangshu-model --epochs 3
    # 训练完把 guangshu-model 下载回本机，再按 docs/TRAINING.md 接入系统
"""
from __future__ import annotations

import argparse
import json
import sys


def build_config(args) -> dict:
    return {
        "base_model": args.base,
        "data": args.data,
        "output_dir": args.out,
        "method": "LoRA SFT（只训适配器，免费 GPU 可行）",
        "lora": {"r": args.lora_r, "alpha": args.lora_r * 2,
                 "dropout": 0.05,
                 "target_modules": ["q_proj", "k_proj", "v_proj", "o_proj",
                                    "gate_proj", "up_proj", "down_proj"]},
        "training": {"epochs": args.epochs, "lr": args.lr,
                     "batch_size": args.batch, "grad_accum": 4,
                     "max_len": args.max_len, "bf16": True,
                     "logging_steps": 10, "save_each_epoch": True},
        "note": "显存参考：4B 模型 LoRA 约需 12-16GB，7B 约需 16-24GB；"
                "免费 GPU 选型见 docs/FREE_GPU_TRAINING.md",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="光枢大模型 LoRA 微调")
    parser.add_argument("--data", default="training/data/train.jsonl")
    parser.add_argument("--base", default="Qwen/Qwen3-4B-Instruct",
                        help="开源基座模型（以官网最新名单为准）")
    parser.add_argument("--out", default="guangshu-model")
    parser.add_argument("--epochs", type=float, default=3.0)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--batch", type=int, default=2)
    parser.add_argument("--max-len", type=int, default=1024)
    parser.add_argument("--lora-r", type=int, default=16)
    parser.add_argument("--dry-run", action="store_true",
                        help="只打印配置，不真训练（默认行为）")
    parser.add_argument("--train", action="store_true",
                        help="真训练（需在 GPU 环境装好 torch 等依赖）")
    args = parser.parse_args()
    config = build_config(args)
    print(json.dumps(config, ensure_ascii=False, indent=2))
    if not args.train:
        print("\n这是 dry-run，没有真训练。在免费 GPU 环境里加 --train 运行。")
        return
    try:
        import torch  # noqa: F401
        from datasets import load_dataset
        from peft import LoraConfig
        from transformers import AutoModelForCausalLM, AutoTokenizer
        from trl import SFTConfig, SFTTrainer
    except ImportError as exc:
        sys.exit(f"缺少训练依赖：{exc}\n请先在 GPU 环境执行："
                 "pip install torch transformers peft trl datasets accelerate")
    tokenizer = AutoTokenizer.from_pretrained(args.base)
    model = AutoModelForCausalLM.from_pretrained(
        args.base, torch_dtype="bfloat16", device_map="auto")
    dataset = load_dataset("json", data_files=args.data, split="train")
    trainer = SFTTrainer(
        model=model, train_dataset=dataset, processing_class=tokenizer,
        peft_config=LoraConfig(**config["lora"], task_type="CAUSAL_LM"),
        args=SFTConfig(
            output_dir=args.out, num_train_epochs=args.epochs,
            per_device_train_batch_size=args.batch,
            gradient_accumulation_steps=4, learning_rate=args.lr,
            bf16=True, logging_steps=10, save_strategy="epoch",
            max_length=args.max_len, report_to=[]),
    )
    trainer.train()
    trainer.save_model(args.out)
    tokenizer.save_pretrained(args.out)
    print(f"训练完成，模型已保存到 {args.out}，下载回本机后见 docs/TRAINING.md 接入。")


if __name__ == "__main__":
    main()
