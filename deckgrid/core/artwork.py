"""Artwork slot definitions and safe apply/restore for Steam's grid folder."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .backups import BackupStore
from .steam import SteamProfile

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")
_PREFERRED_ORDER = {".png": 0, ".jpg": 1, ".jpeg": 1, ".webp": 2, ".gif": 3, ".bmp": 4}


@dataclass(frozen=True)
class Slot:
    """One artwork slot Steam keeps in ``config/grid``."""

    key: str
    label: str
    suffix: str
    sgdb_type: str  # "grids", "heroes", "logos"
    dimensions: tuple[str, ...]  # SteamGridDB dimension filter values
    preview_size: tuple[int, int]  # UI thumbnail box (width, height)
    hint: str

    def filename(self, appid: int, ext: str = ".png") -> str:
        return f"{appid}{self.suffix}{ext}"

    @property
    def stem(self) -> str:
        return self.suffix


SLOTS: tuple[Slot, ...] = (
    Slot(
        key="portrait",
        label="Portrait capsule",
        suffix="p",
        sgdb_type="grids",
        dimensions=("600x900", "342x482", "660x930"),
        preview_size=(200, 300),
        hint="600x900 (2:3) - the vertical card in the library grid",
    ),
    Slot(
        key="wide",
        label="Wide capsule",
        suffix="",
        sgdb_type="grids",
        dimensions=("920x430", "460x215"),
        preview_size=(340, 159),
        hint="920x430 - the wide card used in Recent/Play Next",
    ),
    Slot(
        key="hero",
        label="Hero",
        suffix="_hero",
        sgdb_type="heroes",
        dimensions=("1920x620", "3840x1240"),
        preview_size=(340, 110),
        hint="1920x620 - the background on the game details page",
    ),
    Slot(
        key="logo",
        label="Logo",
        suffix="_logo",
        sgdb_type="logos",
        dimensions=(),
        preview_size=(340, 100),
        hint="Transparent PNG overlaid on the hero",
    ),
)

SLOTS_BY_KEY: dict[str, Slot] = {slot.key: slot for slot in SLOTS}


class ArtworkStore:
    """Reads and writes artwork files for one Steam profile."""

    def __init__(self, profile: SteamProfile, backups: BackupStore):
        self.profile = profile
        self.backups = backups
        self.grid_dir = profile.grid_dir
        self.profile_id = profile.userdata_id

    def files_for(self, appid: int, slot: Slot) -> list[Path]:
        """Existing files that belong to this slot (all known extensions)."""
        stem = f"{appid}{slot.suffix}"
        found: list[Path] = []
        for ext in IMAGE_EXTENSIONS:
            path = self.grid_dir / f"{stem}{ext}"
            if path.is_file():
                found.append(path)
        return found

    def current_path(self, appid: int, slot: Slot) -> Path | None:
        """The file Steam currently uses for this slot, if any."""
        files = self.files_for(appid, slot)
        if not files:
            return None
        return sorted(files, key=lambda p: _PREFERRED_ORDER.get(p.suffix, 9))[0]

    def status(self, appid: int) -> dict[str, bool]:
        return {slot.key: self.current_path(appid, slot) is not None for slot in SLOTS}

    def apply_bytes(self, appid: int, slot: Slot, png_bytes: bytes) -> Path:
        """Write *png_bytes* as this slot's artwork, backing up what was there.

        The file is written to a temporary name in the grid folder and then
        atomically renamed so Steam never observes a partial image.  Stale
        variants with other extensions are removed after the backup.
        """
        self.grid_dir.mkdir(parents=True, exist_ok=True)
        current = self.files_for(appid, slot)
        self.backups.snapshot(self.profile_id, appid, slot.key, current)

        target = self.grid_dir / slot.filename(appid, ".png")
        tmp = self.grid_dir / f".deckgrid_{slot.filename(appid, '.png')}.tmp"
        try:
            tmp.write_bytes(png_bytes)
            os.replace(tmp, target)
        finally:
            if tmp.exists():
                tmp.unlink(missing_ok=True)

        for stale in current:
            if stale != target:
                stale.unlink(missing_ok=True)
        return target

    def revert(self, appid: int, slot: Slot) -> bool:
        """Clear current artwork and restore the pre-DeckGrid snapshot.

        Returns ``True`` if a snapshot was restored (it may be empty, which
        simply clears the custom art).
        """
        for path in self.files_for(appid, slot):
            path.unlink(missing_ok=True)
        return self.backups.restore(self.profile_id, appid, slot.key, self.grid_dir)
