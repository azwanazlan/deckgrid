"""Main application window."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThreadPool
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from deckgrid.core.artwork import SLOTS_BY_KEY, ArtworkStore
from deckgrid.core.backups import BackupStore
from deckgrid.core.config import BACKUP_ROOT, Config, MatchStore, Settings
from deckgrid.core.sgdb import SGDBClient
from deckgrid.core.steam import SteamProfile, find_profiles
from deckgrid.core.vdf import Shortcut, VDFError, read_shortcuts
from deckgrid.ui.artwork_card import ArtworkCard
from deckgrid.ui.match_dialog import MatchDialog
from deckgrid.ui.picker_dialog import PickerDialog
from deckgrid.ui.settings_dialog import SettingsDialog


class MainWindow(QMainWindow):
    """Lists non-Steam shortcuts and lets the user customize their artwork."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("DeckGrid")
        self.resize(1180, 800)

        self._pool = QThreadPool.globalInstance()
        self._workers: set = set()

        self.config = Config()
        self.settings = self.config.load()
        self.match_store = MatchStore()

        self.profiles: list[SteamProfile] = []
        self.profile: SteamProfile | None = None
        self.store: ArtworkStore | None = None
        self.shortcuts: list[Shortcut] = []
        self._shortcuts_by_appid: dict[int, Shortcut] = {}
        self.current_shortcut: Shortcut | None = None

        self._build_ui()
        self._reload_profiles()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        self._build_toolbar()

        sidebar = QWidget()
        sidebar.setFixedWidth(300)

        self._search = QLineEdit()
        self._search.setPlaceholderText("Search shortcuts...")
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(self._apply_filter)

        self._list = QListWidget()
        self._list.currentItemChanged.connect(self._on_selection)

        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(6, 6, 6, 6)
        sidebar_layout.addWidget(self._search)
        sidebar_layout.addWidget(self._list, stretch=1)

        self._stack = QStackedWidget()
        self._stack.addWidget(self._build_placeholder())
        self._stack.addWidget(self._build_detail())

        central = QWidget()
        central_layout = QHBoxLayout(central)
        central_layout.setContentsMargins(6, 6, 6, 6)
        central_layout.addWidget(sidebar)
        central_layout.addWidget(self._stack, stretch=1)
        self.setCentralWidget(central)

        self.statusBar().showMessage("Ready")

    def _build_toolbar(self) -> None:
        toolbar = QToolBar()
        toolbar.setMovable(False)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.addToolBar(toolbar)

        toolbar.addWidget(QLabel("Profile: "))
        self._profile_combo = QComboBox()
        self._profile_combo.setMinimumWidth(220)
        self._profile_combo.currentIndexChanged.connect(self._on_profile_changed)
        toolbar.addWidget(self._profile_combo)

        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self._reload_profiles)
        toolbar.addWidget(refresh)

        fullscreen = QPushButton("Fullscreen")
        fullscreen.clicked.connect(self._toggle_fullscreen)
        toolbar.addWidget(fullscreen)

        settings = QPushButton("Settings")
        settings.clicked.connect(self._open_settings)
        toolbar.addWidget(settings)

        # Keyboard shortcuts (F11 / Ctrl+R / Ctrl+Q).
        fullscreen_action = QAction(self)
        fullscreen_action.setShortcut("F11")
        fullscreen_action.triggered.connect(self._toggle_fullscreen)
        self.addAction(fullscreen_action)

        refresh_action = QAction(self)
        refresh_action.setShortcut("Ctrl+R")
        refresh_action.triggered.connect(self._reload_profiles)
        self.addAction(refresh_action)

        quit_action = QAction(self)
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)
        self.addAction(quit_action)

    def _build_placeholder(self) -> QWidget:
        widget = QWidget()
        label = QLabel(
            "No Steam shortcuts found.\n\n"
            "Add a non-Steam game in Steam first, or set a custom Steam "
            "folder in Settings."
        )
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setWordWrap(True)

        button = QPushButton("Open Settings")
        button.clicked.connect(self._open_settings)

        layout = QVBoxLayout(widget)
        layout.addStretch(1)
        layout.addWidget(label)
        layout.addWidget(button, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addStretch(1)
        return widget

    def _build_detail(self) -> QWidget:
        widget = QWidget()

        self._title = QLabel(" ")
        title_font = self._title.font()
        title_font.setPointSize(title_font.pointSize() + 6)
        title_font.setBold(True)
        self._title.setFont(title_font)

        self._match_btn = QPushButton("Match to SteamGridDB...")
        self._match_btn.clicked.connect(self._on_match_clicked)

        header = QHBoxLayout()
        header.addWidget(self._title, stretch=1)
        header.addWidget(self._match_btn)

        self._cards: dict[str, ArtworkCard] = {}
        portrait = ArtworkCard(SLOTS_BY_KEY["portrait"])
        wide = ArtworkCard(SLOTS_BY_KEY["wide"])
        hero = ArtworkCard(SLOTS_BY_KEY["hero"])
        logo = ArtworkCard(SLOTS_BY_KEY["logo"])
        for card in (portrait, wide, hero, logo):
            card.changeRequested.connect(self._on_change)
            card.restoreRequested.connect(self._on_restore)
            self._cards[card.slot.key] = card

        right = QVBoxLayout()
        right.addWidget(wide)
        right.addWidget(hero)
        right.addWidget(logo)
        right.addStretch(1)
        right_widget = QWidget()
        right_widget.setLayout(right)

        body = QHBoxLayout()
        body.addWidget(portrait)
        body.addWidget(right_widget, stretch=1)

        self._hint = QLabel(
            "Artwork is written to Steam's grid folder. If it does not "
            "appear, restart Steam."
        )
        self._hint.setWordWrap(True)

        layout = QVBoxLayout(widget)
        layout.addLayout(header)
        layout.addLayout(body)
        layout.addWidget(self._hint)
        return widget

    # ------------------------------------------------------------------
    # Profile / shortcut loading
    # ------------------------------------------------------------------
    def _reload_profiles(self) -> None:
        extra = (
            [Path(self.settings.steam_root_override)]
            if self.settings.steam_root_override
            else None
        )
        self.profiles = find_profiles(extra)

        self._profile_combo.blockSignals(True)
        self._profile_combo.clear()
        for profile in self.profiles:
            self._profile_combo.addItem(profile.label, profile)

        index = 0
        if self.profiles:
            try:
                mtimes = [p.shortcuts_path.stat().st_mtime for p in self.profiles]
                index = mtimes.index(max(mtimes))
            except OSError:
                index = 0
            self._profile_combo.setCurrentIndex(index)
        self._profile_combo.blockSignals(False)

        if self.profiles:
            self._load_profile(self.profiles[index])
        else:
            self.profile = None
            self.store = None
            self.shortcuts = []
            self.current_shortcut = None
            self._list.clear()
            self._stack.setCurrentIndex(0)
            self.statusBar().showMessage(
                "No Steam profiles with shortcuts.vdf found."
            )

    def _on_profile_changed(self, index: int) -> None:
        if 0 <= index < len(self.profiles):
            self._load_profile(self.profiles[index])

    def _load_profile(self, profile: SteamProfile) -> None:
        self.profile = profile
        self.store = ArtworkStore(profile, BackupStore(BACKUP_ROOT))
        try:
            self.shortcuts = read_shortcuts(profile.shortcuts_path)
        except (VDFError, OSError) as exc:
            self.shortcuts = []
            self.statusBar().showMessage(f"Could not read shortcuts: {exc}")
        self._populate_shortcuts()

    def _populate_shortcuts(self) -> None:
        self._list.clear()
        self._shortcuts_by_appid = {s.appid: s for s in self.shortcuts}
        for shortcut in sorted(self.shortcuts, key=lambda s: s.app_name.lower()):
            item = QListWidgetItem(shortcut.app_name)
            item.setData(Qt.ItemDataRole.UserRole, shortcut.appid)
            self._list.addItem(item)

        if self._list.count():
            self._list.setCurrentRow(0)
        else:
            self.current_shortcut = None
            self._stack.setCurrentIndex(0)
            self.statusBar().showMessage("No non-Steam shortcuts in this profile.")
        self._apply_filter()

    def _apply_filter(self) -> None:
        text = self._search.text().strip().lower()
        for i in range(self._list.count()):
            item = self._list.item(i)
            item.setHidden(bool(text) and text not in item.text().lower())

    def _on_selection(self, current, _previous) -> None:
        if current is None:
            self.current_shortcut = None
            self._stack.setCurrentIndex(0)
            return
        appid = current.data(Qt.ItemDataRole.UserRole)
        self.current_shortcut = self._shortcuts_by_appid.get(appid)
        self._update_detail()
        self._stack.setCurrentIndex(1)

    def _update_detail(self) -> None:
        shortcut = self.current_shortcut
        if shortcut is None or self.store is None or self.profile is None:
            return

        self._title.setText(shortcut.app_name)
        match = self.match_store.get(self.profile.userdata_id, shortcut.appid)
        if match:
            self._match_btn.setText(f"Matched: {match.get('name', '')}")
        else:
            self._match_btn.setText("Match to SteamGridDB...")

        status = self.store.status(shortcut.appid)
        for key, card in self._cards.items():
            slot = SLOTS_BY_KEY[key]
            path = self.store.current_path(shortcut.appid, slot)
            text = "Custom artwork set" if status[key] else "No artwork"
            card.set_image(str(path) if path else None, text)

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def _on_change(self, slot_key: str) -> None:
        shortcut = self.current_shortcut
        if shortcut is None or self.store is None or self.profile is None:
            return
        if not self.settings.api_key:
            self.statusBar().showMessage(
                "Add a SteamGridDB API key in Settings first.", 5000
            )
            self._open_settings()
            return

        slot = SLOTS_BY_KEY[slot_key]
        match = self.match_store.get(self.profile.userdata_id, shortcut.appid)
        if match:
            self._open_picker(slot, int(match["sgdb_id"]), str(match.get("name", "")))
        else:
            self._open_match(shortcut, slot)

    def _on_match_clicked(self) -> None:
        shortcut = self.current_shortcut
        if shortcut is None:
            return
        self._open_match(shortcut, slot=None)

    def _open_match(self, shortcut: Shortcut, slot) -> None:
        client = SGDBClient(self.settings.api_key)
        dialog = MatchDialog(client, default_term=shortcut.app_name, parent=self)

        def on_match(sgdb_id: int, name: str) -> None:
            if self.profile is None:
                return
            if sgdb_id:
                self.match_store.set(
                    self.profile.userdata_id, shortcut.appid, sgdb_id, name
                )
                self._update_detail()
                if slot is not None:
                    self._open_picker(slot, sgdb_id, name)
            else:
                self.match_store.clear(self.profile.userdata_id, shortcut.appid)
                self._update_detail()

        dialog.matchSelected.connect(on_match)
        dialog.exec()

    def _open_picker(self, slot, sgdb_id: int, game_name: str) -> None:
        if self.store is None or self.current_shortcut is None:
            return
        client = SGDBClient(self.settings.api_key)
        dialog = PickerDialog(
            client,
            slot,
            sgdb_id,
            game_name,
            self.store,
            self.current_shortcut.appid,
            parent=self,
        )
        dialog.applied.connect(self._on_applied)
        dialog.exec()

    def _on_applied(self) -> None:
        self._update_detail()
        self.statusBar().showMessage("Artwork applied.", 4000)

    def _on_restore(self, slot_key: str) -> None:
        shortcut = self.current_shortcut
        if shortcut is None or self.store is None:
            return
        slot = SLOTS_BY_KEY[slot_key]
        restored = self.store.revert(shortcut.appid, slot)
        self._update_detail()
        message = "Restored original artwork." if restored else "Cleared custom artwork."
        self.statusBar().showMessage(message, 4000)

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self.settings, parent=self)
        dialog.settingsSaved.connect(self._on_settings_saved)
        dialog.exec()

    def _on_settings_saved(self, settings: Settings) -> None:
        self.settings = settings
        self.config.save(settings)
        self._reload_profiles()
        self.statusBar().showMessage("Settings saved.", 4000)

    def _toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()
