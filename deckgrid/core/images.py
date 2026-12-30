"""Download and normalise artwork images into PNG bytes for Steam."""

from __future__ import annotations

import io
from typing import TYPE_CHECKING

import httpx
from PIL import Image

if TYPE_CHECKING:  # pragma: no cover - typing only
    pass

MAX_DOWNLOAD_BYTES = 64 * 1024 * 1024  # 64 MB safety cap
MAX_DIMENSION = 4096  # downscale anything larger than this


class ImageError(Exception):
    """Raised when an image cannot be downloaded or decoded."""


def fetch_bytes(url: str, timeout: float = 45.0) -> bytes:
    """Download *url* and return its bytes, enforcing a size cap."""
    try:
        with httpx.stream(
            "GET", url, timeout=timeout, follow_redirects=True
        ) as response:
            response.raise_for_status()
            chunks: list[bytes] = []
            total = 0
            for chunk in response.iter_bytes():
                total += len(chunk)
                if total > MAX_DOWNLOAD_BYTES:
                    raise ImageError("Image exceeds the 64 MB size limit.")
                chunks.append(chunk)
    except httpx.HTTPError as exc:
        raise ImageError(f"Download failed: {exc}") from exc
    return b"".join(chunks)


def pil_from_bytes(data: bytes) -> Image.Image:
    """Decode image bytes with Pillow (animated images use the first frame)."""
    try:
        image = Image.open(io.BytesIO(data))
        if getattr(image, "n_frames", 1) > 1:
            image.seek(0)
        image.load()
    except Exception as exc:  # Pillow raises many exception types
        raise ImageError(f"Could not decode image: {exc}") from exc
    return image


def image_to_png_bytes(image: Image.Image, force_rgba: bool = False) -> bytes:
    """Encode a Pillow image as PNG, preserving transparency when present."""
    has_alpha = image.mode in ("RGBA", "LA") or (
        image.mode == "P" and "transparency" in image.info
    )
    if force_rgba or has_alpha:
        image = image.convert("RGBA")
    else:
        image = image.convert("RGB")

    width, height = image.size
    if width > MAX_DIMENSION or height > MAX_DIMENSION:
        scale = min(MAX_DIMENSION / width, MAX_DIMENSION / height)
        image = image.resize(
            (max(1, int(width * scale)), max(1, int(height * scale))),
            Image.LANCZOS,
        )

    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def download_png(url: str, force_rgba: bool = False, timeout: float = 45.0) -> bytes:
    """Download *url* and return PNG bytes ready to write to Steam's grid dir."""
    data = fetch_bytes(url, timeout=timeout)
    return image_to_png_bytes(pil_from_bytes(data), force_rgba=force_rgba)
