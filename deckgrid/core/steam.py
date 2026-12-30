"""Locate Steam installations and per-user shortcut profiles on Linux."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


# Common Steam data locations on Linux (including Deck/Flatpak/Snap).
KNOWN_STEAM_ROOTS = (
    "~/.steam/steam",
    "~/.steam/root",
    "~/.local/share/Steam",
    "~/.local/Steam",
    "~/.var/app/com.valvesoftware.Steam/data/Steam",
    "~/.var/app/com.valvesoftware.Steam/.steam/steam",
    "~/snap/steam/common/.local/share/Steam",
    "~/snap/steam/common/.steam/steam",
)


@dataclass(frozen=True)
class SteamProfile:
    """One Steam user account with its shortcuts and artwork folder."""

    steam_root: Path
    userdata_id: str
    config_dir: Path
    grid_dir: Path
    shortcuts_path: Path

    @property
    def label(self) -> str:
        return f"Steam user {self.userdata_id}"


def discover_steam_roots(extra: list[Path] | None = None) -> list[Path]:
    """Return Steam roots that contain a ``userdata`` directory.

    Symlinks are resolved so duplicate locations are de-duplicated.  *extra*
    lets a user point the app at a non-standard install.
    """
    seen: set[Path] = set()
    roots: list[Path] = []

    candidates = list(KNOWN_STEAM_ROOTS)
    if extra:
        candidates.extend(str(p) for p in extra)

    for raw in candidates:
        path = Path(raw).expanduser()
        try:
            real = path.resolve()
        except OSError:
            real = path
        if real in seen:
            continue
        if (real / "userdata").is_dir():
            seen.add(real)
            roots.append(real)
    return roots


def find_profiles(extra_roots: list[Path] | None = None) -> list[SteamProfile]:
    """Find every Steam user profile that has a ``shortcuts.vdf`` file."""
    profiles: list[SteamProfile] = []
    for root in discover_steam_roots(extra_roots):
        userdata = root / "userdata"
        try:
            children = sorted(userdata.iterdir())
        except OSError:
            continue
        for child in children:
            if not child.is_dir():
                continue
            config = child / "config"
            shortcuts = config / "shortcuts.vdf"
            if not shortcuts.is_file():
                continue
            profiles.append(
                SteamProfile(
                    steam_root=root,
                    userdata_id=child.name,
                    config_dir=config,
                    grid_dir=config / "grid",
                    shortcuts_path=shortcuts,
                )
            )
    return profiles
