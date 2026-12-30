"""Settings dialog for the SteamGridDB API key and Steam path."""

from __future__ import annotations

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from deckgrid.core.config import Settings

PREFERENCES_URL = "https://www.steamgriddb.com/profile/preferences"


class SettingsDialog(QDialog):
    """Edit the API key, remember-key flag, and optional Steam path."""

    settingsSaved = Signal(object)  # Settings

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.resize(560, 300)

        self._api_key = QLineEdit(settings.api_key)
        self._api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self._api_key.setPlaceholderText("SteamGridDB API key")

        self._get_key = QPushButton("Get API key")
        self._get_key.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(PREFERENCES_URL))
        )

        self._remember = QCheckBox("Remember API key on this device")
        self._remember.setChecked(settings.remember_key)

        self._steam_path = QLineEdit(settings.steam_root_override)
        self._steam_path.setPlaceholderText(
            "Optional custom Steam folder (leave blank to auto-detect)"
        )
        self._browse = QPushButton("Browse...")
        self._browse.clicked.connect(self._browse_steam)

        key_row = QHBoxLayout()
        key_row.addWidget(self._api_key, stretch=1)
        key_row.addWidget(self._get_key)

        path_row = QHBoxLayout()
        path_row.addWidget(self._steam_path, stretch=1)
        path_row.addWidget(self._browse)

        note = QLabel(
            "The key is stored in ~/.config/deckgrid/config.json with "
            "owner-only permissions (0600)."
        )
        note.setWordWrap(True)

        save = QPushButton("Save")
        cancel = QPushButton("Cancel")
        save.clicked.connect(self._save)
        cancel.clicked.connect(self.reject)
        save.setDefault(True)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(save)
        buttons.addWidget(cancel)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("SteamGridDB API key:"))
        layout.addLayout(key_row)
        layout.addWidget(self._remember)
        layout.addWidget(QLabel("Steam folder:"))
        layout.addLayout(path_row)
        layout.addWidget(note)
        layout.addStretch(1)
        layout.addLayout(buttons)

        self._api_key.setFocus()

    def _browse_steam(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Select Steam folder")
        if chosen:
            self._steam_path.setText(chosen)

    def _save(self) -> None:
        settings = Settings(
            api_key=self._api_key.text().strip(),
            remember_key=self._remember.isChecked(),
            steam_root_override=self._steam_path.text().strip(),
        )
        self.settingsSaved.emit(settings)
        self.accept()
