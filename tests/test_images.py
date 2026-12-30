"""Tests for image decoding and PNG conversion."""

import pytest
from PIL import Image

from deckgrid.core.images import ImageError, image_to_png_bytes, pil_from_bytes


def test_rgb_image_becomes_png():
    image = Image.new("RGB", (10, 10), (255, 0, 0))
    data = image_to_png_bytes(image)
    decoded = pil_from_bytes(data)
    assert decoded.format == "PNG"
    assert decoded.size == (10, 10)


def test_alpha_is_preserved():
    image = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    data = image_to_png_bytes(image)
    decoded = pil_from_bytes(data)
    assert decoded.mode == "RGBA"


def test_oversized_image_is_downscaled():
    image = Image.new("RGB", (5000, 1000), (0, 0, 255))
    data = image_to_png_bytes(image)
    decoded = pil_from_bytes(data)
    assert max(decoded.size) <= 4096


def test_invalid_bytes_raise_image_error():
    with pytest.raises(ImageError):
        pil_from_bytes(b"this is not an image")
