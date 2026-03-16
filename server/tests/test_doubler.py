from rabbitmq_server.server import double_number


def test_double_number() -> None:
    assert double_number(2) == 4
    assert double_number(0) == 0
    assert double_number(-5) == -10
