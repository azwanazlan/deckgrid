"""Read-only parser for Steam's binary KeyValues (``shortcuts.vdf``).

Steam stores non-Steam shortcuts in a binary format that is a variant of
Valve's KeyValues. Each entry begins with a one-byte type:

* ``0x00`` section - null-terminated key, contents, then ``0x08``
* ``0x01`` string  - null-terminated key and null-terminated value
* ``0x02`` int32   - null-terminated key and a 4-byte little-endian value
* ``0x08`` end     - closes the current section

This module only *reads* the file.  Writing shortcuts is deliberately out of
scope so that the app can never corrupt a Steam library.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class VDFError(Exception):
    """Raised when ``shortcuts.vdf`` cannot be parsed."""


def _read_cstr(data: bytes, offset: int) -> tuple[str, int]:
    """Read a null-terminated UTF-8 string starting at *offset*."""
    try:
        end = data.index(b"\x00", offset)
    except ValueError:
        raise VDFError(f"unterminated string at offset {offset}") from None
    raw = data[offset:end]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        # Fall back to latin-1 so odd bytes never crash the parser.
        text = raw.decode("latin-1")
    return text, end + 1


def parse_binary_vdf(data: bytes) -> dict[str, Any]:
    """Parse binary KeyValues data into nested dictionaries."""
    if not data:
        return {}

    root: dict[str, Any] = {}
    stack: list[dict[str, Any]] = [root]
    pos = 0
    length = len(data)

    while pos < length:
        entry_type = data[pos]
        pos += 1

        if entry_type == 0x00:  # section
            key, pos = _read_cstr(data, pos)
            child: dict[str, Any] = {}
            stack[-1][key] = child
            stack.append(child)
        elif entry_type == 0x01:  # string
            key, pos = _read_cstr(data, pos)
            value, pos = _read_cstr(data, pos)
            stack[-1][key] = value
        elif entry_type == 0x02:  # int32
            key, pos = _read_cstr(data, pos)
            if pos + 4 > length:
                raise VDFError(f"truncated int32 for key {key!r} at offset {pos}")
            value = int.from_bytes(data[pos : pos + 4], "little", signed=False)
            pos += 4
            stack[-1][key] = value
        elif entry_type == 0x08:  # end of section
            if not stack:
                raise VDFError(f"unexpected section end at offset {pos - 1}")
            stack.pop()
            if not stack:
                # The root object is closed by a final end marker; nothing may
                # follow it.
                if pos < length:
                    raise VDFError(f"data after root section end at offset {pos}")
        else:
            raise VDFError(f"unknown VDF type 0x{entry_type:02x} at offset {pos - 1}")

    return root


def compute_shortcut_appid(exe: str, app_name: str) -> int:
    """Compute the 32-bit app id Steam uses for artwork of a shortcut.

    Steam derives it from the exact ``Exe`` and ``AppName`` strings stored in
    ``shortcuts.vdf``: ``crc32(exe + app_name) | 0x80000000``.
    """
    crc = zlib.crc32((exe + app_name).encode("utf-8")) & 0xFFFFFFFF
    return (crc | 0x80000000) & 0xFFFFFFFF


@dataclass
class Shortcut:
    """A single non-Steam shortcut entry."""

    app_name: str
    exe: str
    stored_appid: int | None = None

    @property
    def appid(self) -> int:
        """The app id Steam uses for this shortcut's artwork.

        Steam stores this value in ``shortcuts.vdf`` when the shortcut is
        created (it is normally ``crc32(exe + app_name) | 0x80000000``).  Once
        stored, it is authoritative for artwork files even if the executable or
        name is edited later, so prefer the stored value and only fall back to
        recomputing it when the field is missing.
        """
        if self.stored_appid is not None:
            return self.stored_appid
        return compute_shortcut_appid(self.exe, self.app_name)


def read_shortcuts(path: Path) -> list[Shortcut]:
    """Read every non-Steam shortcut from *path*.

    Raises :class:`VDFError` if the file cannot be parsed.
    """
    data = path.read_bytes()
    root = parse_binary_vdf(data)

    section = root.get("shortcuts", root)
    if not isinstance(section, dict):
        return []

    shortcuts: list[Shortcut] = []
    for entry in section.values():
        if not isinstance(entry, dict):
            continue
        app_name = entry.get("AppName")
        exe = entry.get("Exe")
        if not isinstance(app_name, str) or not app_name:
            continue
        if not isinstance(exe, str):
            exe = ""
        stored = entry.get("appid")
        shortcuts.append(
            Shortcut(
                app_name=app_name,
                exe=exe,
                stored_appid=int(stored) if isinstance(stored, int) else None,
            )
        )
    return shortcuts
