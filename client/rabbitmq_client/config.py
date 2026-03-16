from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

from PyQt5.QtCore import QSettings


@dataclass(slots=True)
class ClientConfig:
    broker_host: str = "localhost"
    broker_port: int = 5672
    requests_exchange_name: str = "requests_exchange"
    requests_queue_name: str = "requests_queue"
    client_uuid: str = ""
    connection_timeout_seconds: int = 5

    @property
    def return_address(self) -> str:
        return self.client_uuid


def _ensure_uuid(value: str) -> str:
    try:
        return str(uuid.UUID(value))
    except (ValueError, TypeError):
        return str(uuid.uuid4())


class ClientSettingsStore:
    def __init__(self, path: str | Path = "configs/client.ini") -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._settings = QSettings(str(path), QSettings.IniFormat)

    def load(self) -> ClientConfig:
        client_uuid = self._settings.value("broker/client_uuid", "", type=str)
        config = ClientConfig(
            broker_host=self._settings.value("broker/host", "localhost", type=str),
            broker_port=self._settings.value("broker/port", 5672, type=int),
            requests_exchange_name=self._settings.value(
                "broker/requests_exchange_name", "requests_exchange", type=str
            ),
            requests_queue_name=self._settings.value(
                "broker/requests_queue_name", "requests_queue", type=str
            ),
            client_uuid=_ensure_uuid(client_uuid),
            connection_timeout_seconds=self._settings.value(
                "broker/connection_timeout_seconds", 5, type=int
            ),
        )
        self.save(config)
        return config

    def save(self, config: ClientConfig) -> None:
        config.client_uuid = _ensure_uuid(config.client_uuid)
        self._settings.setValue("broker/host", config.broker_host)
        self._settings.setValue("broker/port", config.broker_port)
        self._settings.setValue("broker/requests_exchange_name", config.requests_exchange_name)
        self._settings.setValue("broker/requests_queue_name", config.requests_queue_name)
        self._settings.setValue("broker/client_uuid", config.client_uuid)
        self._settings.setValue(
            "broker/connection_timeout_seconds", config.connection_timeout_seconds
        )
        self._settings.sync()
