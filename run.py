#!/usr/bin/env python3
"""Launcher for DeckGrid.

Run with the project virtualenv's interpreter, e.g.:

    .venv/bin/python run.py
"""

import sys
from pathlib import Path

# Make the package importable regardless of the working directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from deckgrid.app import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
