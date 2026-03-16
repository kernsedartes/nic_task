from __future__ import annotations

from abc import ABC
from typing import Optional


class State(ABC):
    name = "base"

    def __init__(self, context):
        self.context = context

    def on_enter(self) -> None:
        pass

    def on_exit(self) -> None:
        pass

    def send_request(self, number: int, process_time: Optional[float]) -> None:
        self.context.log("Отправка запроса сейчас недоступна")

    def cancel_request(self) -> None:
        self.context.log("Отмена запроса сейчас недоступна")

    def response_received(self, request_id: str, response_value: int) -> None:
        self.context.log(
            f"Получен ответ вне ожидаемого состояния: {request_id}"
        )

    def connection_ready(self) -> None:
        pass

    def connection_lost(self, message: str) -> None:
        self.context.transition_to(DisconnectedState(self.context, message))

    def connection_error(self, message: str) -> None:
        self.context.transition_to(ErrorState(self.context, message))


class DisconnectedState(State):
    name = "disconnected"

    def __init__(self, context, reason: str = "Нет подключения к брокеру"):
        super().__init__(context)
        self.reason = reason

    def on_enter(self) -> None:
        self.context.ui.send_button.setEnabled(False)
        self.context.ui.cancel_button.setEnabled(False)
        self.context.ui.number_input.setEnabled(True)
        self.context.ui.process_time_input.setEnabled(True)
        self.context.ui.settings_action.setEnabled(True)
        self.context.ui.status_label.setText(f"Нет подключения: {self.reason}")

    def connection_ready(self) -> None:
        self.context.transition_to(IdleState(self.context))


class ConnectingState(State):
    name = "connecting"

    def on_enter(self) -> None:
        self.context.ui.send_button.setEnabled(False)
        self.context.ui.cancel_button.setEnabled(False)
        self.context.ui.number_input.setEnabled(False)
        self.context.ui.process_time_input.setEnabled(False)
        self.context.ui.settings_action.setEnabled(False)
        self.context.ui.status_label.setText("Подключение к брокеру...")

    def connection_ready(self) -> None:
        self.context.transition_to(IdleState(self.context))


class IdleState(State):
    name = "idle"

    def on_enter(self) -> None:
        self.context.ui.send_button.setEnabled(True)
        self.context.ui.cancel_button.setEnabled(False)
        self.context.ui.number_input.setEnabled(True)
        self.context.ui.process_time_input.setEnabled(True)
        self.context.ui.settings_action.setEnabled(True)
        self.context.ui.status_label.setText("Готов к отправке")
        self.context.set_busy(False)

    def send_request(self, number: int, process_time: Optional[float]) -> None:
        self.context.transition_to(WaitingState(self.context))
        self.context._do_send_request(number, process_time)


class WaitingState(State):
    name = "waiting"

    def on_enter(self) -> None:
        self.context.ui.send_button.setEnabled(False)
        self.context.ui.cancel_button.setEnabled(True)
        self.context.ui.number_input.setEnabled(False)
        self.context.ui.process_time_input.setEnabled(False)
        self.context.ui.settings_action.setEnabled(False)
        self.context.ui.status_label.setText("Ожидание ответа...")
        self.context.set_busy(True)

    def cancel_request(self) -> None:
        self.context.cancel_request_signal.emit()
        self.context.log("Ожидание ответа отменено пользователем")
        self.context.transition_to(IdleState(self.context))
        self.context.ui.status_label.setText("Ожидание отменено")

    def response_received(self, request_id: str, response_value: int) -> None:
        if self.context.current_request_id != request_id:
            self.context.log(
                f"Игнорирован ответ с чужим request_id={request_id}"
            )
            return
        self.context.ui.result_label.setText(f"Ответ: {response_value}")
        self.context.log(f"Получен ответ: {response_value}")
        self.context.current_request_id = None
        self.context.transition_to(IdleState(self.context))


class ErrorState(State):
    name = "error"

    def __init__(self, context, error_message: str):
        super().__init__(context)
        self.error_message = error_message

    def on_enter(self) -> None:
        self.context.ui.send_button.setEnabled(False)
        self.context.ui.cancel_button.setEnabled(False)
        self.context.ui.number_input.setEnabled(True)
        self.context.ui.process_time_input.setEnabled(True)
        self.context.ui.settings_action.setEnabled(True)
        self.context.ui.status_label.setText(f"Ошибка: {self.error_message}")
        self.context.set_busy(False)

    def connection_ready(self) -> None:
        self.context.transition_to(IdleState(self.context))
