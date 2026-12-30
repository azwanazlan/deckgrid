"""Background workers for network and image work so the UI stays responsive."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

from deckgrid.core.sgdb import ImageResult
from deckgrid.ui.qtutil import load_qimage


class WorkerSignals(QObject):
    """Signals emitted by background workers.

    ``finished`` carries the worker's result, ``error`` carries a message, and
    ``item`` is used by the gallery worker to stream thumbnails as they load.
    """

    finished = Signal(object)
    error = Signal(str)
    item = Signal(object, object)


class FunctionWorker(QRunnable):
    """Runs a callable in the thread pool and reports its result or error."""

    def __init__(self, fn: Callable[..., Any], *args: Any, **kwargs: Any):
        super().__init__()
        self.setAutoDelete(False)
        self._fn = fn
        self._args = args
        self._kwargs = kwargs
        self.signals = WorkerSignals()

    @Slot()
    def run(self) -> None:
        try:
            result = self._fn(*self._args, **self._kwargs)
        except Exception as exc:  # noqa: BLE001 - report any worker failure
            self.signals.error.emit(str(exc))
        else:
            self.signals.finished.emit(result)


class GalleryWorker(QRunnable):
    """Fetches an image list, then streams a thumbnail for each result."""

    def __init__(
        self,
        fetch_fn: Callable[[], list[ImageResult]],
        thumb_fn: Callable[[str], Any] = load_qimage,
    ):
        super().__init__()
        self.setAutoDelete(False)
        self._fetch_fn = fetch_fn
        self._thumb_fn = thumb_fn
        self.signals = WorkerSignals()

    @Slot()
    def run(self) -> None:
        try:
            results = self._fetch_fn()
        except Exception as exc:  # noqa: BLE001
            self.signals.error.emit(str(exc))
            return

        for result in results:
            url = result.thumb or result.url
            thumbnail = None
            if url:
                try:
                    thumbnail = self._thumb_fn(url)
                except Exception:  # noqa: BLE001 - a missing thumb is not fatal
                    thumbnail = None
            self.signals.item.emit(result, thumbnail)

        self.signals.finished.emit(results)


def start_worker(
    pool: QThreadPool,
    worker: QRunnable,
    owner: set,
    *,
    on_finished: Callable[[Any], None] | None = None,
    on_error: Callable[[str], None] | None = None,
    on_item: Callable[[ImageResult, Any], None] | None = None,
) -> None:
    """Start *worker* and keep it referenced in *owner* until it finishes."""
    owner.add(worker)

    def drop(*_args: Any) -> None:
        owner.discard(worker)

    if on_item is not None:
        worker.signals.item.connect(on_item)  # type: ignore[union-attr]
    if on_finished is not None:
        worker.signals.finished.connect(on_finished)
    worker.signals.finished.connect(drop)
    if on_error is not None:
        worker.signals.error.connect(on_error)
    worker.signals.error.connect(drop)

    pool.start(worker)
