from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Optional

from typing import TYPE_CHECKING

from rabbitmq_server.config import ServerConfig

if TYPE_CHECKING:
    import aio_pika
    from aio_pika import IncomingMessage
LOGGER = logging.getLogger("rabbitmq_server")


def setup_logging(config: ServerConfig) -> None:
    level = getattr(logging, config.logging.level.upper(), logging.INFO)
    log_path = Path(config.logging.file_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    )

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.setLevel(level)

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    file_handler.setLevel(level)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(level)

    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)


def double_number(value: int) -> int:
    return value * 2


class AsyncServer:
    def __init__(self, config: ServerConfig) -> None:
        self.config = config
        self.connection = None
        self.channel = None
        self.exchange = None
        self.queue = None
        self._stop_event = asyncio.Event()

    async def run(self) -> None:
        setup_logging(self.config)
        LOGGER.info("Server started")
        while not self._stop_event.is_set():
            try:
                await self._connect_and_consume()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # pragma: no cover - integration path
                LOGGER.exception("Broker connection failed: %s", exc)
                await asyncio.sleep(self.config.reconnect_interval_seconds)

    async def stop(self) -> None:
        self._stop_event.set()
        if self.channel and not self.channel.is_closed:
            await self.channel.close()
        if self.connection and not self.connection.is_closed:
            await self.connection.close()
        LOGGER.info("Server stopped")

    async def _connect_and_consume(self) -> None:
        amqp_url = (
            f"amqp://guest:guest@{self.config.broker_host}:{self.config.broker_port}/"
        )
        LOGGER.info("Connecting to broker %s:%s", self.config.broker_host, self.config.broker_port)
        import aio_pika
        from aio_pika import ExchangeType

        self.connection = await aio_pika.connect_robust(amqp_url)
        self.channel = await self.connection.channel()
        await self.channel.set_qos(prefetch_count=16)

        self.exchange = await self.channel.declare_exchange(
            self.config.requests_exchange_name,
            ExchangeType.DIRECT,
            durable=True,
        )
        self.queue = await self.channel.declare_queue(
            self.config.requests_queue_name,
            durable=True,
        )
        await self.queue.bind(self.exchange, routing_key=self.config.requests_queue_name)

        LOGGER.info(
            "Waiting requests on exchange=%s queue=%s",
            self.config.requests_exchange_name,
            self.config.requests_queue_name,
        )

        async with self.queue.iterator() as queue_iter:
            async for message in queue_iter:
                if self._stop_event.is_set():
                    break
                asyncio.create_task(self._handle_message(message))

    async def _handle_message(self, incoming_message) -> None:
        async with incoming_message.process(requeue=False):
            messages_pb2 = __import__("proto.runtime", fromlist=["load_messages_module"]).load_messages_module()
            request = messages_pb2.Request()
            request.ParseFromString(incoming_message.body)
            LOGGER.info(
                "Received request_id=%s request=%s return_address=%s",
                request.request_id,
                request.request,
                request.return_address,
            )

            if request.HasField("proccess_time_in_seconds"):
                await asyncio.sleep(request.proccess_time_in_seconds)

            response = messages_pb2.Response(
                request_id=request.request_id,
                response=double_number(request.request),
            )
            await self._publish_response(request.return_address, response.SerializeToString())
            LOGGER.info("Sent response for request_id=%s", request.request_id)

    async def _publish_response(self, return_address: str, payload: bytes) -> None:
        if self.channel is None:
            raise RuntimeError("Channel is not initialized")

        from aio_pika import DeliveryMode, ExchangeType, Message

        reply_exchange = await self.channel.declare_exchange(
            return_address,
            ExchangeType.DIRECT,
            durable=False,
            auto_delete=True,
        )
        reply_queue = await self.channel.declare_queue(
            return_address,
            durable=False,
            auto_delete=True,
        )
        await reply_queue.bind(reply_exchange, routing_key=return_address)

        message = Message(payload, delivery_mode=DeliveryMode.NOT_PERSISTENT)
        await reply_exchange.publish(message, routing_key=return_address)
