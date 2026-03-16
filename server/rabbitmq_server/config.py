from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict

import yaml


@dataclass(slots=True)
class LoggingConfig:
    level: str = "INFO"
    file_path: str = "logs/server.log"


@dataclass(slots=True)
class ServerConfig:
    broker_host: str = "localhost"
    broker_port: int = 5672
    requests_exchange_name: str = "requests_exchange"
    requests_queue_name: str = "requests_queue"
    reconnect_interval_seconds: int = 5
    logging: LoggingConfig = field(default_factory=LoggingConfig)

    @classmethod
    def from_file(cls, path: str | Path) -> "ServerConfig":
        file_path = Path(path)
        data: Dict[str, Any] = {}
        if file_path.exists():
            with file_path.open("r", encoding="utf-8") as fh:
                data = yaml.safe_load(fh) or {}

        logging_data = data.get("logging", {})
        return cls(
            broker_host=data.get("broker_host", cls.broker_host),
            broker_port=int(data.get("broker_port", cls.broker_port)),
            requests_exchange_name=data.get("requests_exchange_name", cls.requests_exchange_name),
            requests_queue_name=data.get("requests_queue_name", cls.requests_queue_name),
            reconnect_interval_seconds=int(
                data.get("reconnect_interval_seconds", cls.reconnect_interval_seconds)
            ),
            logging=LoggingConfig(
                level=str(logging_data.get("level", LoggingConfig.level)),
                file_path=str(logging_data.get("file_path", LoggingConfig.file_path)),
            ),
        )
