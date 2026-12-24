"""启动入口：python3 -m xinyang_agent"""
from __future__ import annotations

from .agent import Agent
from .config import Config
from .llm import LLMClient
from .memory import Memory
from .server import create_server


def main() -> None:
    config = Config.from_env()
    memory = Memory(config.db_path)
    llm = LLMClient(
        api_key=config.llm_api_key,
        base_url=config.llm_base_url,
        model=config.llm_model,
    )
    agent = Agent(memory=memory, llm=llm)
    server = create_server(config.host, config.port, agent)
    mode = f"大模型 {config.llm_model}" if llm.is_configured else "本地演示（mock）"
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
