# RabbitMQ Client

Графическое приложение на PyQt5 для отправки запросов серверу через RabbitMQ.

## Описание

Клиент позволяет:

- вводить число для обработки;
- задавать задержку обработки (`proccess_time_in_seconds`);
- отправлять запрос на сервер и получать удвоенный результат;
- отменять ожидание ответа;
- наблюдать за статусом соединения через машину состояний;
- просматривать лог событий прямо в интерфейсе.

Взаимодействие с RabbitMQ выполняется в отдельном потоке, поэтому GUI остаётся отзывчивым.

## Технологии

- Python 3.11+
- PyQt5 >= 5.15
- pika >= 1.3 (синхронный RabbitMQ-клиент)
- protobuf >= 4.25
- grpcio-tools (компиляция `.proto`)

## Установка

Из корня проекта:

```bash
pip install --upgrade pip
pip install grpcio-tools
pip install -r client/requirements.txt
pip install -e client
```

## Перед запуском

Должны быть запущены:

1. **RabbitMQ** (см. раздел ниже)
2. **Сервер** (`python -m rabbitmq_server`)

### Запуск RabbitMQ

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
cd client
$env:PYTHONPATH = ".;.."
python -m rabbitmq_client

# Bash
cd client
export PYTHONPATH=".;.."
python -m rabbitmq_client
```

## Машина состояний

```
[Disconnected] ──connect──> [Connecting] ──success──> [Idle]
                                  │                      │
                               error                   send
                                  │                      │
                             [ErrorState]          [Waiting] ──response/cancel──> [Idle]
```

| Состояние      | Описание |
|---------------|----------|
| `Disconnected` | Нет соединения с брокером |
| `Connecting`   | Попытка подключения |
| `Idle`         | Подключён, готов к отправке |
| `Waiting`      | Запрос отправлен, ожидание ответа |
| `Error`        | Ошибка соединения |

## Конфигурация

Настройки хранятся в `configs/client.ini` и редактируются через диалог «Настройки» в интерфейсе.

| Параметр | По умолчанию | Описание |
|----------|-------------|----------|
| `host`   | `localhost` | Адрес брокера |
| `port`   | `5672`      | Порт AMQP |
| `exchange` | `requests_exchange` | Имя exchange |
| `queue`  | `requests_queue`    | Имя очереди запросов |
| `timeout` | `30`       | Таймаут ожидания ответа (сек) |

## Тесты

```bash
# Из корня проекта
PYTHONPATH=. pytest --import-mode=importlib client/tests
```

## Остановка RabbitMQ

```bash
docker stop rabbitmq
```
