"""Tests for the binary VDF parser and shortcut app id handling."""

from pathlib import Path

import pytest

from deckgrid.core.vdf import (
    VDFError,
    Shortcut,
    compute_shortcut_appid,
    parse_binary_vdf,
    read_shortcuts,
)


def _section(key: str) -> bytes:
    return b"\x00" + key.encode("utf-8") + b"\x00"


def _string(key: str, value: str) -> bytes:
    return b"\x01" + key.encode("utf-8") + b"\x00" + value.encode("utf-8") + b"\x00"


def _number(key: str, value: int) -> bytes:
    return b"\x02" + key.encode("utf-8") + b"\x00" + value.to_bytes(4, "little")


_END = b"\x08"


def build_shortcut(appid: int, app_name: str, exe: str, key: str = "0") -> bytes:
    return (
        _section(key)
        + _number("appid", appid)
        + _string("AppName", app_name)
        + _string("Exe", exe)
        + _END
    )


def build_vdf(*shortcuts: bytes) -> bytes:
    body = b"".join(shortcuts)
    return _section("shortcuts") + body + _END + _END


def test_parse_nested_sections():
    data = build_vdf(build_shortcut(123, "My Game", '"/path/game"'))
    root = parse_binary_vdf(data)
    assert root["shortcuts"]["0"]["AppName"] == "My Game"
    assert root["shortcuts"]["0"]["appid"] == 123


def test_read_shortcuts(tmp_path: Path):
    path = tmp_path / "shortcuts.vdf"
    path.write_bytes(
        build_vdf(
            build_shortcut(111, "Alpha", '"/a"', key="0"),
            build_shortcut(222, "Beta", '"/b"', key="1"),
        )
    )
    shortcuts = read_shortcuts(path)
    assert [s.app_name for s in shortcuts] == ["Alpha", "Beta"]
    assert shortcuts[0].appid == 111
    assert shortcuts[1].appid == 222


def test_appid_prefers_stored_value():
    shortcut = Shortcut(app_name="Google Chrome", exe='"/usr/bin/flatpak"', stored_appid=999)
    assert shortcut.appid == 999


def test_appid_falls_back_to_crc32_when_stored_missing():
    shortcut = Shortcut(app_name="Google Chrome", exe='"/usr/bin/flatpak"', stored_appid=None)
    assert shortcut.appid == compute_shortcut_appid(
        '"/usr/bin/flatpak"', "Google Chrome"
    )


def test_compute_appid_known_value():
    # Verified against Steam's grid folder on a real Steam Deck install.
    assert compute_shortcut_appid('"flatpak"', "STAR WARS Jedi Fallen Order") == 2909084462


def test_parse_rejects_unknown_type():
    with pytest.raises(VDFError):
        parse_binary_vdf(b"\x07key\x00value\x00")


def test_parse_rejects_truncated_int():
    with pytest.raises(VDFError):
        parse_binary_vdf(b"\x00shortcuts\x00\x02appid\x00\x01\x02")
