"""Run blocking work on the thread pool; deliver results on the GUI thread."""
from PyQt6.QtCore import QObject, QRunnable, QThreadPool, pyqtSignal


class _Bus(QObject):
    done = pyqtSignal(object, object)

    def __init__(self):
        super().__init__()
        self.done.connect(self._call)

    def _call(self, cb, res):
        if cb:
            cb(res)


_bus = None


class _Task(QRunnable):
    def __init__(self, fn, cb):
        super().__init__()
        self.fn, self.cb = fn, cb

    def run(self):
        try:
            res = self.fn()
        except Exception as e:  # delivered to the callback
            res = e
        _bus.done.emit(self.cb, res)


def run_async(fn, cb=None, pool=None):
    global _bus
    if _bus is None:
        _bus = _Bus()
    (pool or QThreadPool.globalInstance()).start(_Task(fn, cb))
