"""Tests for the artwork store, apply/restore, and backups."""

from pathlib import Path

from deckgrid.core.artwork import SLOTS_BY_KEY, ArtworkStore
from deckgrid.core.backups import BackupStore
from deckgrid.core.steam import SteamProfile

# Minimal valid 1x1 transparent PNG.
PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
    b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


def make_store(tmp_path: Path) -> tuple[ArtworkStore, Path]:
    grid = tmp_path / "userdata" / "12345" / "config" / "grid"
    grid.mkdir(parents=True)
    profile = SteamProfile(
        steam_root=tmp_path,
        userdata_id="12345",
        config_dir=grid.parent,
        grid_dir=grid,
        shortcuts_path=grid.parent / "shortcuts.vdf",
    )
    backups = BackupStore(tmp_path / "backups")
    return ArtworkStore(profile, backups), grid


def test_apply_writes_png_and_removes_stale(tmp_path: Path):
    store, grid = make_store(tmp_path)
    slot = SLOTS_BY_KEY["portrait"]
    appid = 424242

    stale = grid / f"{appid}p.jpg"
    stale.write_bytes(b"old-jpg")

    target = store.apply_bytes(appid, slot, PNG_BYTES)

    assert target == grid / f"{appid}p.png"
    assert target.read_bytes() == PNG_BYTES
    assert not stale.exists()


def test_apply_creates_backup_of_original(tmp_path: Path):
    store, grid = make_store(tmp_path)
    slot = SLOTS_BY_KEY["wide"]
    appid = 7

    original = grid / f"{appid}.png"
    original.write_bytes(b"original")

    store.apply_bytes(appid, slot, PNG_BYTES)

    backup_dir = store.backups._slot_dir(store.profile_id, appid, slot.key)
    assert (backup_dir / f"{appid}.png").read_bytes() == b"original"


def test_revert_restores_original_and_clears_new(tmp_path: Path):
    store, grid = make_store(tmp_path)
    slot = SLOTS_BY_KEY["hero"]
    appid = 99

    original = grid / f"{appid}_hero.jpg"
    original.write_bytes(b"original-hero")

    store.apply_bytes(appid, slot, PNG_BYTES)
    assert (grid / f"{appid}_hero.png").exists()

    restored = store.revert(appid, slot)
    assert restored is True
    assert not (grid / f"{appid}_hero.png").exists()
    assert original.read_bytes() == b"original-hero"


def test_revert_clears_when_no_backup(tmp_path: Path):
    store, grid = make_store(tmp_path)
    slot = SLOTS_BY_KEY["logo"]
    appid = 5

    # Artwork that DeckGrid never touched (no snapshot yet).
    (grid / f"{appid}_logo.png").write_bytes(b"manual")

    store.revert(appid, slot)
    assert not (grid / f"{appid}_logo.png").exists()


def test_status_reports_all_slots(tmp_path: Path):
    store, grid = make_store(tmp_path)
    appid = 31337
    (grid / f"{appid}p.png").write_bytes(PNG_BYTES)
    (grid / f"{appid}_hero.png").write_bytes(PNG_BYTES)

    status = store.status(appid)
    assert status["portrait"] is True
    assert status["hero"] is True
    assert status["wide"] is False
    assert status["logo"] is False
