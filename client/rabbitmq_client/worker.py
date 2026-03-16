from __future__ import annotations

import logging
import threading
import uuid
from typing import Optional

import pika
from PyQt5.QtCore import QObject, QTimer, pyqtSignal, pyqtSlot

from proto.runtime import load_messages_module
from rabbitmq_client.config import ClientConfig

messages_pb2 = load_messages_module()
LOGGER = logging.getLogger("rabbitmq_client.worker")


class RabbitMqWorker(QObject):
    connected = pyqtSignal()
    disconnected = pyqtSignal(str)
    connection_error = pyqtSignal(str)
    response_received = pyqtSignal(str, int)
    unexpected_response = pyqtSignal(str)
    request_sent = pyqtSignal(str)
    log_message = pyqtSignal(str)
    finished = pyqtSignal()

    def __init__(self, config: ClientConfig) -> None:
        super().__init__()
        self._config = config
        self._connection: Optional[pika.BlockingConnection] = None
        self._channel: Optional[
            pika.adapters.blocking_connection.BlockingChannel
        ] = None
        self._consumer_tag: Optional[str] = None
        self._active_request_id: Optional[str] = None
        self._cancelled_request_ids: set[str] = set()
        self._lock = threading.Lock()
        self._timer: Optional[QTimer] = None

    @pyqtSlot()
    def start(self) -> None:
        try:
            self._connect()

            self._timer = QTimer(self)
            self._timer.timeout.connect(self._poll_broker)
            self._timer.start(100)

            LOGGER.info("Worker started")
        except Exception as exc:
            LOGGER.exception("Worker failed to start")
            self.connection_error.emit(str(exc))

    def _connect(self) -> None:
        params = pika.ConnectionParameters(
            host=self._config.broker_host,
            port=self._config.broker_port,
            blocked_connection_timeout=self._config.connection_timeout_seconds,
            socket_timeout=self._config.connection_timeout_seconds,
        )
        self._connection = pika.BlockingConnection(params)
        self._channel = self._connection.channel()

        self._channel.exchange_declare(
            exchange=self._config.requests_exchange_name,
            exchange_type="direct",
            durable=True,
        )
        self._channel.queue_declare(
            queue=self._config.requests_queue_name,
            durable=True,
        )
        self._channel.queue_bind(
            exchange=self._config.requests_exchange_name,
            queue=self._config.requests_queue_name,
            routing_key=self._config.requests_queue_name,
        )

        self._channel.exchange_declare(
            exchange=self._config.return_address,
            exchange_type="direct",
            durable=False,
            auto_delete=True,
        )
        self._channel.queue_declare(
            queue=self._config.return_address,
            durable=False,
            auto_delete=True,
        )
        self._channel.queue_bind(
            exchange=self._config.return_address,
            queue=self._config.return_address,
            routing_key=self._config.return_address,
        )

        self._consumer_tag = self._channel.basic_consume(
            queue=self._config.return_address,
            on_message_callback=self._on_response,
            auto_ack=True,
        )

        self.connected.emit()

    @pyqtSlot()
    def _poll_broker(self) -> None:
        try:
            if self._connection and self._connection.is_open:
                self._connection.process_data_events(time_limit=0)
        except Exception as exc:
            LOGGER.exception("Broker polling failed")
            self.disconnected.emit(str(exc))
            self.stop()

    def _on_response(
        self, _channel, _method, _properties, body: bytes
    ) -> None:
        response = messages_pb2.Response()
        try:
            response.ParseFromString(body)
        except Exception as exc:
            self.unexpected_response.emit(f"Некорректный protobuf: {exc}")
            return

        request_id = response.request_id
        if request_id in self._cancelled_request_ids:
            self._cancelled_request_ids.discard(request_id)
            self.unexpected_response.emit(
                f"Ответ на отмененный запрос {request_id} проигнорирован"
            )
            return

        if self._active_request_id and request_id != self._active_request_id:
            self.unexpected_response.emit(
                f"Получен неожиданный request_id={request_id}"
            )
            return

        self._active_request_id = None
        self.response_received.emit(request_id, response.response)

    @pyqtSlot(int, object)
    def send_request(self, number: int, process_time: Optional[float]) -> None:
        LOGGER.info(
            "send_request called: number=%s process_time=%s",
            number,
            process_time,
        )

        if self._channel is None:
            self.connection_error.emit("Нет соединения с брокером")
            return

        request_id = str(uuid.uuid4())
        request = messages_pb2.Request(
            return_address=self._config.return_address,
            request_id=request_id,
            request=number,
        )
        if process_time is not None:
            request.proccess_time_in_seconds = float(process_time)

        body = request.SerializeToString()

        with self._lock:
            self._active_request_id = request_id

        self._channel.basic_publish(
            exchange=self._config.requests_exchange_name,
            routing_key=self._config.requests_queue_name,
            body=body,
        )

        self.request_sent.emit(request_id)

    @pyqtSlot()
    def cancel_request(self) -> None:
        with self._lock:
            if self._active_request_id:
                self._cancelled_request_ids.add(self._active_request_id)
                self._active_request_id = None

    @pyqtSlot(ClientConfig)
    def apply_config(self, config: ClientConfig) -> None:
        self._config = config

    @pyqtSlot()
    def stop(self) -> None:
        if self._timer is not None:
            self._timer.stop()
        self._cleanup()
        self.finished.emit()

    def _cleanup(self) -> None:
        try:
            if self._channel and self._channel.is_open and self._consumer_tag:
                self._channel.basic_cancel(self._consumer_tag)
        except Exception:
            pass
        try:
            if self._connection and self._connection.is_open:
                self._connection.close()
        except Exception:
            pass
