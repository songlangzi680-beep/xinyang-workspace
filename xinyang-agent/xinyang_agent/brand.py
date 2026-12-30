"""光枢 Agent 品牌：产品名、口号、品牌色、Logo 路径（v0.4 更名）。

v0.4 起产品品牌更名为「光枢 Agent」（英文 LumenCore），由 lele 要求
重新起名、独一无二；自研/微调模型叫「光枢大模型」。
品牌标志（web/logo.png）：深蓝底上金色光轨环绕枢纽星核、汇成字母 G，
一道光束向上升起——光之枢纽，连接所有免费大模型与自主研发。
代码目录与环境变量仍保留 xinyang 前缀以兼容旧配置，品牌以「光枢」为准。
"""
from __future__ import annotations

BRAND = {
    "name": "光枢 Agent",
    "name_en": "LumenCore Agent",
    "owner": "lele",
    "slogan": "愿每一次记录，都有光；每一次出发，都有方向。",
    "tagline": "lele 的个人智能体 · 免费大模型自动更新 · 自主研发",
    "logo": "/logo.png",
    "favicon": "/favicon.png",
    "colors": {
        "deep_blue": "#12275c",   # 品牌深蓝（Logo 底色）
        "gold": "#e8b64c",        # 品牌金（Logo 主体）
        "light_gold": "#f6d488",
        "ink": "#1f2430",
        "paper": "#f7f8fc",
    },
    "model_name": "光枢大模型",      # 自研/微调模型的品牌名
    "local_model_id": "guangshu-local",
}
