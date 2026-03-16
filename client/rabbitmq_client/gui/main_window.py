from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Optional

from PyQt5 import uic
from PyQt5.QtCore import QObject, QThread, pyqtSignal
from PyQt5.QtGui import QTextCursor
from PyQt5.QtWidgets import QDialog, QMainWindow, QMessageBox

from rabbitmq_client.config import ClientConfig, ClientSettingsStore
from rabbitmq_client.log_handler import QTextEditLogger
from rabbitmq_client.states import ConnectingState, DisconnectedState, State
from rabbitmq_client.worker import RabbitMqWorker

LOGGER = logging.getLogger("rabbitmq_client")


class SettingsDialog(QDialog):
    def __init__(self, config: ClientConfig, parent=None) -> None:
        super().__init__(parent)
        ui_path = Path(__file__).with_name("settings_dialog.ui")
        uic.loadUi(str(ui_path), self)
        self._fill(config)
        self.generate_uuid_button.clicked.connect(self._generate_uuid)

    def _fill(self, config: ClientConfig) -> None:
        self.host_edit.setText(config.broker_host)
        self.port_spin.setValue(config.broker_port)
        self.exchange_edit.setText(config.requests_exchange_name)
        self.queue_edit.setText(config.requests_queue_name)
        self.uuid_edit.setText(config.client_uuid)
        self.timeout_spin.setValue(config.connection_timeout_seconds)

    def _generate_uuid(self) -> None:
        self.uuid_edit.setText(str(uuid.uuid4()))

    def build_config(self) -> ClientConfig:
        return ClientConfig(
            broker_host=self.host_edit.text().strip(),
            broker_port=self.port_spin.value(),
            requests_exchange_name=self.exchange_edit.text().strip(),
            requests_queue_name=self.queue_edit.text().strip(),
            client_uuid=self.uuid_edit.text().strip(),
            connection_timeout_seconds=self.timeout_spin.value(),
        )


class ClientContext(QObject):
    send_request_signal = pyqtSignal(int, object)
    stop_worker_signal = pyqtSignal()
    cancel_request_signal = pyqtSignal()
    apply_config_signal = pyqtSignal(ClientConfig)

    def __init__(self, ui: "MainWindow", config_store: ClientSettingsStore):
        super().__init__()
        self.ui = ui
        self.config_store = config_store
        self.config = self.config_store.load()
        self.state: State = DisconnectedState(self, "Инициализация")
        self.current_request_id: Optional[str] = None

        self.worker_thread = QThread()
        self.worker = RabbitMqWorker(self.config)
        self.worker.moveToThread(self.worker_thread)

        self.send_request_signal.connect(self.worker.send_request)
        self.cancel_request_signal.connect(self.worker.cancel_request)
        self.stop_worker_signal.connect(self.worker.stop)
        self.apply_config_signal.connect(self.worker.apply_config)
        self.worker_thread.started.connect(self.worker.start)
        self.worker.finished.connect(self.worker_thread.quit)
        self.worker.connected.connect(self._on_connected)
        self.worker.connection_error.connect(self._on_connection_error)
        self.worker.disconnected.connect(self._on_disconnected)
        self.worker.response_received.connect(self._on_response_received)
        self.worker.unexpected_response.connect(self.log)
        self.worker.request_sent.connect(self._on_request_sent)

        self._setup_logging()
        self.transition_to(ConnectingState(self))
        self.worker_thread.start()

    def _setup_logging(self) -> None:
        root_logger = logging.getLogger()
        root_logger.setLevel(logging.DEBUG)
        root_logger.handlers.clear()

        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.DEBUG)
        console_handler.setFormatter(
            logging.Formatter(
                "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
            )
        )
        root_logger.addHandler(console_handler)

        widget_handler = QTextEditLogger()
        widget_handler.setLevel(logging.INFO)
        widget_handler.new_log.connect(self.ui.append_log)
        root_logger.addHandler(widget_handler)

    def transition_to(self, new_state: State) -> None:
        self.state.on_exit()
        self.state = new_state
        self.log(f"Состояние клиента: {self.state.name}")
        self.state.on_enter()

    def send_request(self, number: int, process_time: Optional[float]) -> None:
        self.state.send_request(number, process_time)

    def cancel_request(self) -> None:
        self.state.cancel_request()

    def _do_send_request(
        self, number: int, process_time: Optional[float]
    ) -> None:
        self.ui.result_label.setText("Ответ: —")
        self.send_request_signal.emit(number, process_time)

    def _on_request_sent(self, request_id: str) -> None:
        self.current_request_id = request_id
        self.log(f"Отправлен запрос request_id={request_id}")

    def _on_response_received(
        self, request_id: str, response_value: int
    ) -> None:
        self.state.response_received(request_id, response_value)

    def _on_connected(self) -> None:
        self.log("Подключение к брокеру установлено")
        self.state.connection_ready()

    def _on_connection_error(self, message: str) -> None:
        self.log(f"Ошибка соединения: {message}")
        self.state.connection_error(message)

    def _on_disconnected(self, message: str) -> None:
        self.log(f"Соединение потеряно: {message}")
        self.state.connection_lost(message)

    def set_busy(self, busy: bool) -> None:
        self.ui.progress_label.setVisible(busy)

    def log(self, message: str) -> None:
        LOGGER.info(message)

    def update_config(self, config: ClientConfig) -> None:
        self.config = config
        self.config_store.save(config)
        self.apply_config_signal.emit(config)
        QMessageBox.information(
            self.ui,
            "Настройки сохранены",
            "Чтобы применить новые параметры подключения, перезапустите клиент.",
        )

    def shutdown(self) -> None:
        self.stop_worker_signal.emit()
        self.worker_thread.quit()
        self.worker_thread.wait(3000)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        ui_path = Path(__file__).with_name("main_window.ui")
        uic.loadUi(str(ui_path), self)
        self.progress_label.setVisible(False)
        self.context = ClientContext(self, ClientSettingsStore())
        self._connect_signals()

    def _connect_signals(self) -> None:
        self.send_button.clicked.connect(self._on_send_clicked)
        self.cancel_button.clicked.connect(self.context.cancel_request)
        self.settings_action.triggered.connect(self._open_settings)

    def _on_send_clicked(self) -> None:
        number = self.number_input.value()
        process_time = self.process_time_input.value()
        if process_time <= 0:
            process_time = None
        self.context.send_request(number, process_time)

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self.context.config, self)
        if dialog.exec_() == QDialog.Accepted:
            self.context.update_config(dialog.build_config())

    def append_log(self, message: str, _level: int) -> None:
        self.log_output.appendPlainText(message)
        self.log_output.moveCursor(QTextCursor.End)

    def closeEvent(self, event) -> None:
        self.context.shutdown()
        super().closeEvent(event)
