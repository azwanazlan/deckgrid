"""Small Qt/Pillow helpers shared by the UI."""

from __future__ import annotations

from PIL import Image
from PySide6.QtGui import QImage

from deckgrid.core.images import fetch_bytes, pil_from_bytes


def pil_to_qimage(image: Image.Image) -> QImage:
    """Convert a Pillow image to a QImage (RGBA or RGB as appropriate)."""
    has_alpha = image.mode in ("RGBA", "LA") or (
        image.mode == "P" and "transparency" in image.info
    )
    image = image.convert("RGBA" if has_alpha else "RGB")

    width, height = image.size
    if image.mode == "RGBA":
        data = image.tobytes("raw", "RGBA")
        qimage = QImage(data, width, height, width * 4, QImage.Format.Format_RGBA8888)
    else:
        data = image.tobytes("raw", "RGB")
        qimage = QImage(data, width, height, width * 3, QImage.Format.Format_RGB888)
    # Detach from the temporary Python buffer.
    return qimage.copy()


def load_qimage(url: str, timeout: float = 20.0) -> QImage:
    """Download *url* and decode it into a QImage."""
    return pil_to_qimage(pil_from_bytes(fetch_bytes(url, timeout=timeout)))
