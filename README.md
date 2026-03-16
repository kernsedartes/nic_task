# 1627-rabbitmq-qt

Распределённая система обмена сообщениями на основе RabbitMQ с графическим клиентом на PyQt5.

## Описание

Проект демонстрирует паттерн «запрос-ответ» через брокер сообщений RabbitMQ:

- **Клиент** — десктопное GUI-приложение на PyQt5, которое отправляет числа на сервер и получает обратно удвоенный результат.
- **Сервер** — асинхронный Python-сервис на `aio-pika`, который принимает запросы, удваивает число и отправляет ответ обратно клиенту.
- Сериализация сообщений выполняется через **Protocol Buffers**.
- Поддерживается одновременная работа **нескольких клиентов**.

## Структура репозитория

```
task/
├── proto/              # Protobuf-схемы и сгенерированный код
├── client/             # GUI-клиент (PyQt5 + pika)
├── server/             # Async-сервер (aio-pika)
├── docs/               # Документация по архитектурным решениям
├── pytest.ini
└── .gitlab-ci.yml
```

## Технологии

| Компонент | Технологии |
|-----------|-----------|
| Клиент    | Python 3.11+, PyQt5, pika, protobuf |
| Сервер    | Python 3.11+, aio-pika, protobuf, PyYAML |
| Транспорт | RabbitMQ (Direct exchange) |
| Сериализация | Protocol Buffers |
| Тесты     | pytest |
| CI/CD     | GitLab CI |

## Быстрый старт

### 1. Запустить RabbitMQ

```bash
# Первый раз — создать и запустить контейнер
docker run -d --hostname rabbit-host --name rabbitmq \
  -p 5672:5672 -p 15672:15672 rabbitmq:3-management

# Повторный запуск уже существующего контейнера
docker start rabbitmq
```

Web-интерфейс: http://localhost:15672 (логин: `guest`, пароль: `guest`)

### 2. Создать виртуальное окружение

```bash
python -m venv venv

# Windows PowerShell
. venv/Scripts/Activate.ps1

# Bash / Linux / macOS
source venv/bin/activate
```

### 3. Установить зависимости

```bash
pip install --upgrade pip
pip install grpcio-tools
pip install -r server/requirements.txt -r client/requirements.txt
pip install -e server -e client
```

### 4. Сгенерировать protobuf-код

```bash
python -m grpc_tools.protoc -I=proto --python_out=proto proto/messages.proto
```

После этого появится файл `proto/messages_pb2.py`.

### 5. Запустить сервер

```bash
# PowerShell
cd server
$env:PYTHONPATH = ".;.."
python -m rabbitmq_server

# Bash
cd server
export PYTHONPATH=".;.."
python -m rabbitmq_server
```

### 6. Запустить клиент

```bash
# PowerShell
cd client
$env:PYTHONPATH = ".;.."
python -m rabbitmq_client

# Bash
cd client
export PYTHONPATH=".;.."
python -m rabbitmq_client
```

## Запуск тестов

```bash
# Из корня проекта
PYTHONPATH=. pytest --import-mode=importlib server/tests client/tests
```

## Как работает система

```
Клиент                      RabbitMQ                    Сервер
  │                            │                            │
  │── Request ────────────────>│── requests_queue ─────────>│
  │   (return_address=UUID)    │                            │── double(n)
  │                            │<── response_queue(UUID) ───│
  │<── Response ───────────────│                            │
```

1. Клиент публикует `Request` в `requests_exchange` с полем `return_address` (уникальный UUID).
2. Сервер читает запрос, удваивает число (и при необходимости делает паузу), затем публикует `Response` в очередь, совпадающую с `return_address`.
3. Клиент получает ответ из своей персональной очереди.

Подробнее об архитектурных решениях: [docs/gitlab_answers.md](docs/gitlab_answers.md).

## Остановка

```bash
docker stop rabbitmq
```
