# RabbitMQ Server

Асинхронный сервис на `aio-pika`, который принимает запросы от клиентов через RabbitMQ, удваивает число и отправляет результат обратно.

## Описание

Особенности сервера:

- асинхронная реализация на `aio-pika` (asyncio);
- поддержка нескольких клиентов одновременно (`prefetch_count=16`);
- при наличии `proccess_time_in_seconds` выполняет `asyncio.sleep` перед ответом;
- логирование в консоль и в файл;
- автоматические попытки переподключения к брокеру при потере соединения.

## Технологии

- Python 3.11+
- aio-pika >= 9.4 (асинхронный RabbitMQ-клиент)
- protobuf >= 4.25
- PyYAML >= 6 (конфигурация)
- grpcio-tools (компиляция `.proto`)

## Установка

Из корня проекта:

```bash
pip install --upgrade pip
pip install grpcio-tools
pip install -r server/requirements.txt
pip install -e server
```

## Перед запуском

Должен быть запущен **RabbitMQ**.

```bash
# Первый запуск
docker run -d --hostname rabbit-host --name rabbitmq \
  -p 5672:5672 -p 15672:15672 rabbitmq:3-management

# Повторный запуск
docker start rabbitmq
```

Web-интерфейс: http://localhost:15672 (логин: `guest`, пароль: `guest`)

## Запуск

```bash
# PowerShell
cd server
$env:PYTHONPATH = ".;.."
python -m rabbitmq_server

# Bash
cd server
export PYTHONPATH=".;.."
python -m rabbitmq_server

# С явным указанием конфига
python -m rabbitmq_server configs/server_config.yaml
```

## Конфигурация

Файл: `configs/server_config.yaml`

```yaml
broker:
  host: localhost
  port: 5672
  exchange: requests_exchange
  queue: requests_queue
  reconnect_interval: 5   # секунды между попытками переподключения

logging:
  level: INFO
  file: logs/server.log
```

## Как работает сервер

1. Подключается к RabbitMQ.
2. Объявляет `requests_exchange` (Direct) и `requests_queue`.
3. Слушает очередь запросов.
4. При получении сообщения:
   - десериализует protobuf `Request`;
   - если задан `proccess_time_in_seconds` — делает асинхронную паузу;
   - вычисляет `response = request * 2`;
   - публикует protobuf `Response` в очередь `return_address`, указанную клиентом.
5. При разрыве соединения — повторяет попытку через `reconnect_interval` секунд.

## Протокол сообщений

**Request** (клиент → сервер):

| Поле | Тип | Описание |
|------|-----|----------|
| `return_address` | string | UUID-очередь клиента для ответа |
| `request_id` | string | Идентификатор запроса |
| `request` | int32 | Число для обработки |
| `proccess_time_in_seconds` | float (optional) | Задержка перед ответом |

**Response** (сервер → клиент):

| Поле | Тип | Описание |
|------|-----|----------|
| `request_id` | string | Идентификатор запроса (эхо) |
| `response` | int32 | Удвоенное число |

## Тесты

```bash
# Из корня проекта
PYTHONPATH=. pytest --import-mode=importlib server/tests
```

## Остановка RabbitMQ

```bash
docker stop rabbitmq
```
