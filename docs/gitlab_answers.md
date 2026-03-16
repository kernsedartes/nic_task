# Ответы для комментария в GitLab

## Почему точки входа названы `__main__.py`

Файл `__main__.py` позволяет запускать пакет командой `python -m rabbitmq_client` и `python -m rabbitmq_server`. Это стандартный способ объявления точки входа для python-пакета.

## Какой тип exchange выбран и почему

Выбран `direct exchange`.

Причина: в задаче требуется простая адресная маршрутизация. Запрос клиента всегда идет в одну серверную очередь по конкретному routing key, а ответ идет в очередь конкретного клиента по его `return_address`. Для такого сценария `direct` подходит лучше всего.

## Как обеспечивается поддержка нескольких клиентов

У всех клиентов общая точка отправки запросов: `requests_exchange` + `requests_queue`. У каждого клиента свой `return_address`, совпадающий с UUID клиента. Сервер читает запросы из общей очереди и отвечает в индивидуальную очередь клиента. Поэтому несколько клиентов могут одновременно отправлять запросы, а сервер асинхронно обрабатывает несколько сообщений параллельно.

## Нештатные ситуации

### Клиент отправил запрос, а сервер не запущен

Если клиент смог подключиться к брокеру и опубликовать сообщение в существующий `requests_queue`, запрос останется в очереди брокера до запуска сервера. Клиент будет ждать ответ до отмены ожидания пользователем.

### Пока сервер обрабатывал запрос, клиент закрыли

Клиент завершает свой поток и закрывает соединение. Сервер завершит обработку и попытается отправить ответ в очередь клиента. Если клиентская очередь уже удалена, ответ не будет доставлен. Если очередь еще существует, сообщение может попасть в нее, но прочитать его уже будет некому.

### Сервер не запущен, клиент отправил запрос, через 5 секунд запустили сервер

Если запрос уже лежит в очереди брокера, то после запуска сервер его прочитает, обработает и отправит ответ клиенту.

## Sequence diagram

```mermaid
sequenceDiagram
    participant C as Client
    participant B as RabbitMQ
    participant S as Server

    C->>B: declare requests_exchange (direct)
    C->>B: declare requests_queue
    C->>B: bind requests_queue to requests_exchange
    C->>B: declare reply exchange = client_uuid
    C->>B: declare reply queue = client_uuid
    C->>B: bind reply queue to reply exchange

    S->>B: declare requests_exchange (direct)
    S->>B: declare requests_queue
    S->>B: bind requests_queue to requests_exchange

    C->>B: publish Request(return_address=client_uuid, request_id, request)
    B->>S: deliver request from requests_queue
    S->>S: async processing / optional sleep
    S->>B: publish Response(request_id, response) to client_uuid
    B->>C: deliver response from client_uuid queue

    C->>B: cancel consumer and close connection
    B-->>B: auto-delete client reply exchange/queue
```

## State diagram

```mermaid
stateDiagram-v2
    [*] --> Connecting
    Connecting --> Idle: connected
    Connecting --> Error: connection_error
    Error --> Idle: connected
    Idle --> Waiting: send_request
    Waiting --> Idle: response_received
    Waiting --> Idle: cancel_request
    Idle --> Disconnected: connection_lost
    Waiting --> Disconnected: connection_lost
    Error --> Disconnected: connection_lost
    Disconnected --> Idle: connected
```
