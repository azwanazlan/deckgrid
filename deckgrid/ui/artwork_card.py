"""A single artwork slot card (preview + Change/Restore buttons)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from deckgrid.core.artwork import Slot


class ArtworkCard(QFrame):
    """Displays one artwork slot and requests change/restore actions."""

    changeRequested = Signal(str)
    restoreRequested = Signal(str)

    def __init__(self, slot: Slot, parent=None):
        super().__init__(parent)
        self.slot = slot
        self.setFrameShape(QFrame.Shape.StyledPanel)

        self._title = QLabel(slot.label)
        title_font = self._title.font()
        title_font.setBold(True)
        self._title.setFont(title_font)

        self._image = QLabel()
        self._image.setFixedSize(*slot.preview_size)
        self._image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image.setScaledContents(False)
        self._image.setStyleSheet(
            "background-color: #303030; border: 1px solid #555555;"
        )

        self._status = QLabel("No artwork")

        self._change = QPushButton("Change")
        self._restore = QPushButton("Restore")
        self._change.clicked.connect(lambda: self.changeRequested.emit(self.slot.key))
        self._restore.clicked.connect(
            lambda: self.restoreRequested.emit(self.slot.key)
        )

        buttons = QHBoxLayout()
        buttons.addWidget(self._change)
        buttons.addWidget(self._restore)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.addWidget(self._title)
        layout.addWidget(self._image, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._status)
        layout.addLayout(buttons)

    def set_image(self, path: str | None, status: str) -> None:
        """Show *path* in the preview area (or clear it) and set *status*."""
        pixmap = QPixmap(path) if path else QPixmap()
        if pixmap.isNull():
            self._image.clear()
        else:
            scaled = pixmap.scaled(
                self._image.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self._image.setPixmap(scaled)
        self._status.setText(status)
