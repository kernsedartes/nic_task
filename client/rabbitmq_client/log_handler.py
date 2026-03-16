import logging

from PyQt5.QtCore import QObject, pyqtSignal


class QTextEditLogger(logging.Handler, QObject):
    new_log = pyqtSignal(str, int)

    def __init__(self) -> None:
        logging.Handler.__init__(self)
        QObject.__init__(self)
        self.setFormatter(logging.Formatter("%(asctime)s | %(levelname)-8s | %(message)s"))

    def emit(self, record: logging.LogRecord) -> None:
        self.new_log.emit(self.format(record), record.levelno)
