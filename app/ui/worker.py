"""Виконання довгих обчислень у фоновому потоці, щоб вікно не "зависало"."""
from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal


class _Signals(QObject):
    progress = Signal(int, str)     # відсоток, підпис
    finished = Signal(object)       # результат
    failed = Signal(str)            # текст помилки


class Task(QRunnable):
    """
    Запускає fn(progress, *args) у фоновому потоці.
    progress(percent, text) -- функція для оновлення індикатора виконання.
    """

    def __init__(self, fn, *args):
        super().__init__()
        self.fn, self.args = fn, args
        self.signals = _Signals()

    def run(self):
        try:
            result = self.fn(self.signals.progress.emit, *self.args)
        except Exception as e:      # помилку передаємо у вікно
            self.signals.failed.emit(f"{type(e).__name__}: {e}")
        else:
            self.signals.finished.emit(result)

    def start(self):
        QThreadPool.globalInstance().start(self)
