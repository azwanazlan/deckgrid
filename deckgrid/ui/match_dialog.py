"""Dialog for matching a non-Steam shortcut to a SteamGridDB game."""

from __future__ import annotations

from PySide6.QtCore import Qt, QThreadPool, QTimer, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from deckgrid.core.sgdb import Game, SGDBClient, SGDBError
from deckgrid.ui.workers import FunctionWorker, start_worker


class MatchDialog(QDialog):
    """Search SteamGridDB and pick the game a shortcut belongs to."""

    matchSelected = Signal(int, str)  # (sgdb_id, name); id 0 means "clear"

    def __init__(self, client: SGDBClient, default_term: str = "", parent=None):
        super().__init__(parent)
        self.client = client
        self._pool = QThreadPool.globalInstance()
        self._workers: set = set()
        self._selected: Game | None = None
        self._search_token = 0

        self.setWindowTitle("Match to SteamGridDB game")
        self.resize(520, 480)

        self._search = QLineEdit(default_term)
        self._search.setPlaceholderText("Search SteamGridDB by name...")
        self._status = QLabel(" ")
        self._list = QListWidget()

        self._use = QPushButton("Use selected")
        self._use.setEnabled(False)
        self._clear = QPushButton("Clear match")
        self._cancel = QPushButton("Cancel")

        top = QHBoxLayout()
        top.addWidget(self._search, stretch=1)

        bottom = QHBoxLayout()
        bottom.addWidget(self._use)
        bottom.addStretch(1)
        bottom.addWidget(self._clear)
        bottom.addWidget(self._cancel)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self._list, stretch=1)
        layout.addWidget(self._status)
        layout.addLayout(bottom)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(350)
        self._timer.timeout.connect(self._search_now)

        self._search.textChanged.connect(self._schedule)
        self._list.currentItemChanged.connect(self._on_current_changed)
        self._list.itemDoubleClicked.connect(self._use_selected)
        self._use.clicked.connect(self._use_selected)
        self._clear.clicked.connect(self._clear_match)
        self._cancel.clicked.connect(self.reject)

        if default_term:
            self._search_now()

    def _schedule(self) -> None:
        self._timer.start()

    def _search_now(self) -> None:
        term = self._search.text().strip()
        if not term:
            self._list.clear()
            self._status.setText(" ")
            return
        self._search_token += 1
        token = self._search_token
        self._status.setText("Searching...")
        worker = FunctionWorker(self.client.search_games, term)
        start_worker(
            self._pool,
            worker,
            self._workers,
            on_finished=lambda games, tok=token: self._on_results(games, tok),
            on_error=lambda message, tok=token: self._on_error(message, tok),
        )

    def _on_results(self, games: list[Game], token: int) -> None:
        if token != self._search_token:
            return  # a newer search replaced this one
        self._list.clear()
        self._selected = None
        self._use.setEnabled(False)
        if not games:
            self._status.setText("No matches found.")
            return
        self._status.setText(f"{len(games)} match(es) - pick one.")
        for game in games:
            label = game.name
            if game.verified:
                label += "  \u2713"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, game)
            self._list.addItem(item)
        self._list.setCurrentRow(0)

    def _on_error(self, message: str, token: int) -> None:
        if token != self._search_token:
            return
        self._status.setText(f"Error: {message}")

    def _on_current_changed(self, current, _previous) -> None:
        self._selected = current.data(Qt.ItemDataRole.UserRole) if current else None
        self._use.setEnabled(self._selected is not None)

    def _use_selected(self, _item=None) -> None:
        if self._selected is None:
            return
        self.matchSelected.emit(self._selected.id, self._selected.name)
        self.accept()

    def _clear_match(self) -> None:
        self.matchSelected.emit(0, "")
        self.accept()
