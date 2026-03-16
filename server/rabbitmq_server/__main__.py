from __future__ import annotations

import asyncio
import sys

from rabbitmq_server.config import ServerConfig
from rabbitmq_server.server import AsyncServer


def main() -> None:
    config_path = sys.argv[1] if len(sys.argv) > 1 else "configs/server_config.yaml"
    config = ServerConfig.from_file(config_path)
    server = AsyncServer(config)
    try:
        asyncio.run(server.run())
    except KeyboardInterrupt:
        asyncio.run(server.stop())


if __name__ == "__main__":
    main()
