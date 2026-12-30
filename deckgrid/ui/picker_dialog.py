"""Dialog for browsing and applying SteamGridDB artwork for one slot."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QThreadPool, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from deckgrid.core.artwork import Slot
from deckgrid.core.images import download_png
from deckgrid.core.sgdb import ImageResult, SGDBClient
from deckgrid.ui.qtutil import load_qimage
from deckgrid.ui.workers import FunctionWorker, GalleryWorker, start_worker

STYLES: tuple[tuple[str, str], ...] = (
    ("", "All styles"),
    ("alternate", "Alternate"),
    ("blurred", "Blurred"),
    ("no_logo", "No logo"),
    ("white_logo", "White logo"),
    ("material", "Material"),
)

_MAX_ICON = 150


class PickerDialog(QDialog):
    """Browse SteamGridDB results for a slot and apply the chosen image."""

    applied = Signal()

    def __init__(
        self,
        client: SGDBClient,
        slot: Slot,
        game_id: int,
        game_name: str,
        store,
        appid: int,
        parent=None,
    ):
        super().__init__(parent)
        self.client = client
        self.slot = slot
        self.game_id = game_id
        self.game_name = game_name
        self.store = store
        self.appid = appid

        self._pool = QThreadPool.globalInstance()
        self._workers: set = set()
        self._preview_token = 0
        self._gallery_token = 0
        self._results: list[ImageResult] = []

        self.setWindowTitle(f"Choose {slot.label} for {game_name}")
        self.resize(980, 720)

        self._styles = QComboBox()
        for value, label in STYLES:
            self._styles.addItem(label, value)
        self._animated = QCheckBox("Animated")
        self._nsfw = QCheckBox("NSFW")
        self._humor = QCheckBox("Humor")
        self._epilepsy = QCheckBox("Epilepsy")

        filters = QHBoxLayout()
        filters.addWidget(QLabel("Style:"))
        filters.addWidget(self._styles)
        filters.addWidget(self._animated)
        filters.addWidget(self._nsfw)
        filters.addWidget(self._humor)
        filters.addWidget(self._epilepsy)
        filters.addStretch(1)

        self._list = QListWidget()
        self._list.setViewMode(QListView.ViewMode.IconMode)
        self._list.setIconSize(QSize(*self._icon_size()))
        self._list.setResizeMode(QListView.ResizeMode.Adjust)
        self._list.setMovement(QListView.Movement.Static)
        self._list.setSpacing(10)
        self._list.setUniformItemSizes(True)

        self._preview = QLabel()
        self._preview.setMinimumSize(420, 300)
        self._preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview.setStyleSheet(
            "background-color: #303030; border: 1px solid #555555;"
        )
        self._info = QLabel(" ")
        self._apply = QPushButton("Apply")
        self._apply.setEnabled(False)
        self._close = QPushButton("Close")

        right = QVBoxLayout()
        right.addWidget(self._preview, stretch=1)
        right.addWidget(self._info)
        right.addWidget(self._apply, alignment=Qt.AlignmentFlag.AlignRight)
        right_widget = QWidget()
        right_widget.setLayout(right)

        split = QSplitter()
        split.addWidget(self._list)
        split.addWidget(right_widget)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)

        bottom = QHBoxLayout()
        bottom.addStretch(1)
        bottom.addWidget(self._close)

        layout = QVBoxLayout(self)
        layout.addLayout(filters)
        layout.addWidget(split, stretch=1)
        layout.addLayout(bottom)

        self._styles.currentIndexChanged.connect(self._reload)
        self._animated.toggled.connect(self._reload)
        self._nsfw.toggled.connect(self._reload)
        self._humor.toggled.connect(self._reload)
        self._epilepsy.toggled.connect(self._reload)
        self._list.currentItemChanged.connect(self._on_selection)
        self._apply.clicked.connect(self._apply_selected)
        self._close.clicked.connect(self.reject)

        self._reload()

    def _icon_size(self) -> tuple[int, int]:
        width, height = self.slot.preview_size
        scale = min(_MAX_ICON / width, _MAX_ICON / height)
        return max(1, int(width * scale)), max(1, int(height * scale))

    def _reload(self) -> None:
        self._preview_token += 1
        self._gallery_token += 1
        token = self._gallery_token
        self._list.clear()
        self._preview.clear()
        self._info.setText("Loading...")
        self._apply.setEnabled(False)

        worker = GalleryWorker(self._fetch, load_qimage)
        start_worker(
            self._pool,
            worker,
            self._workers,
            on_item=lambda result, thumb, tok=token: self._on_item(
                result, thumb, tok
            ),
            on_finished=lambda results, tok=token: self._on_loaded(results, tok),
            on_error=lambda message, tok=token: self._on_error(message, tok),
        )

    def _fetch(self) -> list[ImageResult]:
        types = ("static", "animated") if self._animated.isChecked() else ("static",)
        style = self._styles.currentData() or ""
        styles = (style,) if style else ()
        kwargs = dict(
            types=types,
            styles=styles,
            nsfw=self._nsfw.isChecked(),
            humor=self._humor.isChecked(),
            epilepsy=self._epilepsy.isChecked(),
        )
        if self.slot.sgdb_type == "grids":
            return self.client.grids(self.game_id, self.slot.dimensions, **kwargs)
        if self.slot.sgdb_type == "heroes":
            return self.client.heroes(self.game_id, self.slot.dimensions, **kwargs)
        return self.client.logos(self.game_id, **kwargs)

    def _on_item(self, result: ImageResult, thumbnail, token: int) -> None:
        if token != self._gallery_token:
            return  # a newer query replaced this one
        item = QListWidgetItem()
        if thumbnail is not None and not thumbnail.isNull():
            item.setIcon(QIcon(QPixmap.fromImage(thumbnail)))
        item.setText(f"{result.width}x{result.height}")
        item.setData(
            Qt.ItemDataRole.UserRole, {"result": result, "thumb": thumbnail}
        )
        self._list.addItem(item)

    def _on_loaded(self, results: list[ImageResult], token: int) -> None:
        if token != self._gallery_token:
            return
        self._results = results
        if not results:
            self._info.setText("No artwork found for these filters.")
            return
        self._info.setText(f"{len(results)} image(s). Select one to preview.")
        if self._list.count():
            self._list.setCurrentRow(0)

    def _on_error(self, message: str, token: int) -> None:
        if token != self._gallery_token:
            return
        self._info.setText(f"Error: {message}")

    def _on_selection(self, current, _previous) -> None:
        if current is None:
            self._apply.setEnabled(False)
            self._preview.clear()
            return

        data = current.data(Qt.ItemDataRole.UserRole)
        result: ImageResult = data["result"]
        thumbnail = data.get("thumb")
        self._apply.setEnabled(True)
        author = result.author or "unknown"
        self._info.setText(
            f"{result.width}x{result.height}  score {result.score}  by {author}"
        )

        if thumbnail is not None and not thumbnail.isNull():
            self._show_preview(QPixmap.fromImage(thumbnail))

        self._preview_token += 1
        token = self._preview_token
        if result.url:
            worker = FunctionWorker(load_qimage, result.url)
            start_worker(
                self._pool,
                worker,
                self._workers,
                on_finished=lambda image, t=token: self._preview_ready(image, t),
            )

    def _preview_ready(self, qimage, token: int) -> None:
        if token != self._preview_token:
            return  # the selection changed while loading
        if qimage is not None and not qimage.isNull():
            self._show_preview(QPixmap.fromImage(qimage))

    def _show_preview(self, pixmap: QPixmap) -> None:
        if pixmap.isNull():
            self._preview.clear()
            return
        scaled = pixmap.scaled(
            self._preview.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._preview.setPixmap(scaled)

    def _apply_selected(self) -> None:
        item = self._list.currentItem()
        if item is None:
            return
        result: ImageResult = item.data(Qt.ItemDataRole.UserRole)["result"]
        force_rgba = self.slot.key == "logo"
        self._apply.setEnabled(False)
        self._info.setText("Downloading and applying...")

        def do_apply():
            png = download_png(result.url, force_rgba=force_rgba)
            return self.store.apply_bytes(self.appid, self.slot, png)

        worker = FunctionWorker(do_apply)
        start_worker(
            self._pool,
            worker,
            self._workers,
            on_finished=self._on_applied,
            on_error=self._on_apply_error,
        )

    def _on_applied(self, _path) -> None:
        self.applied.emit()
        self.accept()

    def _on_apply_error(self, message: str) -> None:
        self._apply.setEnabled(True)
        self._info.setText(" ")
        QMessageBox.warning(self, "Apply failed", message)
