# DeckGrid

Customize **grid, hero, and logo artwork** for non-Steam shortcuts in Steam,
pulling images from [SteamGridDB](https://www.steamgriddb.com).

Works in **Steam Deck Desktop Mode**, **Game Mode** (launched as a non-Steam
shortcut), and regular Linux desktops.

## What it does

- Detects your Steam installation and lists every non-Steam shortcut.
- Lets you match a shortcut to a SteamGridDB game (remembered per shortcut).
- Browses SteamGridDB artwork for four slots and previews each one:
  - **Portrait capsule** (`<appid>p.png`) - the vertical library card
  - **Wide capsule** (`<appid>.png`) - the wide Recent/Play Next card
  - **Hero** (`<appid>_hero.png`) - the game details background
  - **Logo** (`<appid>_logo.png`) - the transparent overlay on the hero
- Writes images atomically into Steam's `config/grid` folder and removes stale
  variants so Steam never shows an old file.
- Backs up whatever was there first, so **Restore** always returns the state
  from before DeckGrid touched the slot.

It only reads `shortcuts.vdf`. It never modifies Steam's shortcut database, so
it cannot corrupt your library.

## Requirements

- Linux (SteamOS / Steam Deck, Fedora, Ubuntu, Arch, ...)
- Python 3.10+ with the `venv` module
- Steam installed, with at least one non-Steam shortcut added
- A free SteamGridDB API key

## Setup

```bash
cd "/path/to/Default Project"
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

## Run

```bash
.venv/bin/python run.py
```

Or `python -m deckgrid` from the project root (with the venv active).

## SteamGridDB API key

1. Sign in at <https://www.steamgriddb.com>.
2. Open **Preferences** and generate an API key.
3. In DeckGrid, click **Settings**, paste the key, and save.

The key is stored in `~/.config/deckgrid/config.json` with owner-only
permissions (`0600`). It is never sent anywhere except to SteamGridDB.

## Using it

1. Pick a Steam profile (only relevant if you have multiple Steam accounts).
2. Select a shortcut in the left list.
3. Click **Match to SteamGridDB...**, search, and confirm the right game.
4. Click **Change** on a slot, pick an image, and press **Apply**.
5. Use **Restore** on a slot to return it to its original artwork.

Filters in the picker (style, animated, NSFW, humor, epilepsy) are off/safe by
default. Style filters map to SteamGridDB's style tags.

Steam usually picks up new grid files immediately. If artwork does not appear,
restart Steam.

## Run in Game Mode

1. In Desktop Mode, add DeckGrid to Steam (right-click `deckgrid.desktop` →
   *Add to Steam*, or use Steam's *Add a Non-Steam Game* and browse to
   `deckgrid.desktop`).
2. Launch it from Game Mode. It opens fullscreen with a larger font.

DeckGrid is a mouse/keyboard UI. In Game Mode, set the game's controller layout
to **Keyboard & Mouse** (or use the trackpad as a mouse) to navigate it.

The `.desktop` file in this project already points at the project's virtualenv.
If you move the project, update the `Exec=` and `Icon=` lines.

## Where files are stored

| Purpose | Path |
| --- | --- |
| Settings / API key | `~/.config/deckgrid/config.json` |
| Saved game matches | `~/.config/deckgrid/matches.json` |
| Artwork backups | `~/.local/share/deckgrid/backups/` |

Steam's own artwork lives in
`~/.local/share/Steam/userdata/<id>/config/grid/` (or the Flatpak/Snap
equivalent).

## Limitations (v1)

- Only artwork for **existing** shortcuts. Adding/removing shortcuts is not
  supported (that requires writing `shortcuts.vdf`).
- Icons are not customizable (the icon path is stored inside `shortcuts.vdf`).
- Logo position is controlled by Steam and cannot be set from a file.
- Animated images are applied as their first frame (static is the default).
- Local image import is not included yet.

## Development

```bash
.venv/bin/python -m pytest tests/ -q
```

Layout:

```
deckgrid/
  core/     # Steam discovery, VDF parsing, artwork, backups, SGDB, config
  ui/       # PySide6 widgets and dialogs
tests/      # unit tests (no network, no real Steam files required)
```

Artwork is sourced from SteamGridDB; please respect their API terms and
attribution requirements if you redistribute anything.
