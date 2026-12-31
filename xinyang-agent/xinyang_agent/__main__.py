"""启动入口：python3 -m xinyang_agent"""
from __future__ import annotations

from .agent import Agent
from .config import Config
from .memory import Memory
from .providers import ModelGateway
from .settings import SettingsStore
from .server import create_server


def main() -> None:
    config = Config.from_env()
    memory = Memory(config.db_path)
    # 环境变量（优先）+ 网页设置保存的本地 data/config.json
    gateway = ModelGateway(settings_store=SettingsStore(config.config_path))
    agent = Agent(memory=memory, gateway=gateway)
    server = create_server(config.host, config.port, agent)
    agent.updates.start_scheduler(gateway)  # 动态自动更新：到期自动检查接入
    if gateway.is_configured:
        names = "、".join(p.name for p in gateway.configured_providers())
        mode = f"免费模型网关（已配置 {gateway.configured_count} 家：{names}）"
    else:
        mode = "本地演示（mock）——打开页面点「⚙️ 设置」，免费领一个智谱 Key 粘贴进来就能聊"
    print(f"✨ 光枢 Agent 已启动：http://{config.host}:{config.port}")
    print(f"   模式：{mode}｜数据库：{config.db_path}")
    print("   按 Ctrl+C 停止")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n光枢 Agent 已停止，再见，lele。")
    finally:
        server.server_close()
        memory.close()


if __name__ == "__main__":
    main()
