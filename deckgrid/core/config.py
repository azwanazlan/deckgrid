"""App configuration, API key storage, and SteamGridDB match persistence."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


def _xdg(name: str, default: str) -> Path:
    return Path(os.environ.get(name, str(Path.home() / default)))


CONFIG_DIR = _xdg("XDG_CONFIG_HOME", ".config") / "deckgrid"
DATA_DIR = _xdg("XDG_DATA_HOME", ".local/share") / "deckgrid"
CACHE_DIR = _xdg("XDG_CACHE_HOME", ".cache") / "deckgrid"
BACKUP_ROOT = DATA_DIR / "backups"
MATCHES_PATH = CONFIG_DIR / "matches.json"


@dataclass
class Settings:
    api_key: str = ""
    remember_key: bool = True
    steam_root_override: str = ""


class Config:
    """Reads and writes ``config.json`` with owner-only permissions."""

    def __init__(self, path: Path | None = None):
        self.path = path or (CONFIG_DIR / "config.json")

    def load(self) -> Settings:
        try:
            raw = json.loads(self.path.read_text())
        except (OSError, ValueError):
            return Settings()
        return Settings(
            api_key=str(raw.get("api_key", "")),
            remember_key=bool(raw.get("remember_key", True)),
            steam_root_override=str(raw.get("steam_root_override", "")),
        )

    def save(self, settings: Settings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = asdict(settings)
        if not settings.remember_key:
            payload["api_key"] = ""
        self.path.write_text(json.dumps(payload, indent=2))
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass  # best effort; some filesystems ignore chmod


class MatchStore:
    """Remembers which SteamGridDB game each shortcut was matched to.

    Keyed by ``profile_id:appid`` so a shortcut that is renamed (changing its
    appid) simply loses its saved match rather than mapping to the wrong game.
    """

    def __init__(self, path: Path | None = None):
        self.path = path or MATCHES_PATH
        self._data: dict[str, dict[str, object]] = {}
        self._load()

    @staticmethod
    def _key(profile_id: str, appid: int) -> str:
        return f"{profile_id}:{appid}"

    def _load(self) -> None:
        try:
            raw = json.loads(self.path.read_text())
            if isinstance(raw, dict):
                self._data = raw
        except (OSError, ValueError):
            self._data = {}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self._data, indent=2))

    def get(self, profile_id: str, appid: int) -> dict[str, object] | None:
        return self._data.get(self._key(profile_id, appid))

    def set(self, profile_id: str, appid: int, sgdb_id: int, name: str) -> None:
        self._data[self._key(profile_id, appid)] = {"sgdb_id": sgdb_id, "name": name}
        self._save()

    def clear(self, profile_id: str, appid: int) -> None:
        if self._data.pop(self._key(profile_id, appid), None) is not None:
            self._save()
