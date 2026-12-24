"""启动入口：python3 -m xinyang_agent"""
from __future__ import annotations

from .agent import Agent
from .config import Config
from .memory import Memory
from .providers import ModelGateway
from .server import create_server


def main() -> None:
    config = Config.from_env()
    memory = Memory(config.db_path)
    gateway = ModelGateway()  # 从环境变量读全部免费模型配置
    agent = Agent(memory=memory, gateway=gateway)
    server = create_server(config.host, config.port, agent)
    if gateway.is_configured:
        names = "、".join(p.name for p in gateway.configured_providers())
        mode = f"免费模型网关（已配置 {gateway.configured_count} 家：{names}）"
    else:
        mode = "本地演示（mock，尚未配置任何免费模型 key，见 docs/FREE_MODELS.md）"
    print(f"✨ 信仰 Agent 已启动：http://{config.host}:{config.port}")
    print(f"   模式：{mode}｜数据库：{config.db_path}")
    print("   按 Ctrl+C 停止")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n信仰 Agent 已停止，再见，lele。")
    finally:
        server.server_close()
        memory.close()


if __name__ == "__main__":
    main()
