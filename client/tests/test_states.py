from rabbitmq_client.states import IdleState, WaitingState


class DummyButton:
    def __init__(self):
        self.enabled = None

    def setEnabled(self, value):
        self.enabled = value


class DummyInput(DummyButton):
    pass


class DummyLabel:
    def __init__(self):
        self.text = ""

    def setText(self, value):
        self.text = value


class DummyUI:
    def __init__(self):
        self.send_button = DummyButton()
        self.cancel_button = DummyButton()
        self.number_input = DummyInput()
        self.process_time_input = DummyInput()
        self.settings_action = DummyButton()
        self.status_label = DummyLabel()
        self.result_label = DummyLabel()


class DummyWorker:
    def __init__(self):
        self.cancel_called = False

    def cancel_request(self):
        self.cancel_called = True


class DummyContext:
    def __init__(self):
        self.ui = DummyUI()
        self.worker = DummyWorker()
        self.transitions = []
        self.current_request_id = None

    def transition_to(self, state):
        self.transitions.append(type(state).__name__)
        self.state = state

    def _do_send_request(self, number, process_time):
        self.sent = (number, process_time)

    def log(self, message):
        self.last_log = message

    def set_busy(self, busy):
        self.busy = busy


def test_idle_state_moves_to_waiting() -> None:
    context = DummyContext()
    state = IdleState(context)
    state.send_request(7, 1.5)
    assert context.transitions[-1] == "WaitingState"
    assert context.sent == (7, 1.5)


def test_waiting_state_can_cancel() -> None:
    context = DummyContext()
    state = WaitingState(context)
    state.cancel_request()
    assert context.worker.cancel_called is True
    assert context.transitions[-1] == "IdleState"
