"""Application entry point."""

from __future__ import annotations

import logging
import os
import sys

from PySide6.QtWidgets import QApplication

from deckgrid.ui.main_window import MainWindow


def _running_in_gamescope() -> bool:
    """True when launched inside Steam's Game Mode (Gamescope)."""
    return bool(os.environ.get("GAMESCOPE_WAYLAND_DISPLAY"))


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )

    app = QApplication(sys.argv)
    app.setApplicationName("DeckGrid")
    app.setApplicationDisplayName("DeckGrid")
    app.setOrganizationName("DeckGrid")
    app.setStyle("Fusion")

    in_gamescope = _running_in_gamescope()
    if in_gamescope:
        # Game Mode has a small screen; give text a little more room.
        font = app.font()
        font.setPointSize(max(font.pointSize(), 14))
        app.setFont(font)

    window = MainWindow()
    window.show()
    if in_gamescope:
        window.showFullScreen()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
