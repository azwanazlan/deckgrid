"""Safe backups of pre-existing Steam artwork files."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

MANIFEST_NAME = "manifest.json"


class BackupStore:
    """Keeps a first-touch snapshot of each artwork slot.

    The first time DeckGrid overwrites a slot, the files that were already
    there (possibly none) are copied into a backup folder.  Later applies never
    overwrite that snapshot, so "Restore" always returns the state from before
    DeckGrid first touched the slot.
    """

    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def _slot_dir(self, profile_id: str, appid: int, slot: str) -> Path:
        return self.root / str(profile_id) / str(appid) / slot

    def snapshot(
        self, profile_id: str, appid: int, slot: str, files: list[Path]
    ) -> Path | None:
        """Copy *files* into the backup folder unless one already exists."""
        slot_dir = self._slot_dir(profile_id, appid, slot)
        manifest_path = slot_dir / MANIFEST_NAME
        if manifest_path.exists():
            return None  # original snapshot already taken; keep it

        slot_dir.mkdir(parents=True, exist_ok=True)
        names: list[str] = []
        for source in files:
            if not source.is_file():
                continue
            shutil.copy2(source, slot_dir / source.name)
            names.append(source.name)
        manifest_path.write_text(json.dumps(names, indent=2))
        return slot_dir

    def has(self, profile_id: str, appid: int, slot: str) -> bool:
        """Whether an original snapshot exists for this slot."""
        return (self._slot_dir(profile_id, appid, slot) / MANIFEST_NAME).is_file()

    def restore(self, profile_id: str, appid: int, slot: str, grid_dir: Path) -> bool:
        """Restore the snapshot into *grid_dir*, clearing current files first.

        Returns ``True`` if a snapshot existed and was restored.
        """
        slot_dir = self._slot_dir(profile_id, appid, slot)
        manifest_path = slot_dir / MANIFEST_NAME
        if not manifest_path.is_file():
            return False

        names = json.loads(manifest_path.read_text())
        grid_dir.mkdir(parents=True, exist_ok=True)
        for name in names:
            source = slot_dir / name
            if source.is_file():
                shutil.copy2(source, grid_dir / name)
        return True
