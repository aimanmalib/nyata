"""Uploaded listing images: type sniffing, pixel size and the size the model sees.

Images live only in memory for one reading and are never written to disk (PRD §3.1 item 3). No image
library is needed: the four accepted formats carry their size in a short header.
"""

from __future__ import annotations

import hashlib
import math
import struct
from dataclasses import dataclass

from nyata import config


class ImageError(ValueError):
    def __init__(self, key: str, **details: object):
        super().__init__(key)
        self.key, self.details = key, details


@dataclass(frozen=True)
class Image:
    data: bytes
    media_type: str
    width: int
    height: int

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.data).hexdigest()


def _png(b: bytes) -> tuple[int, int] | None:
    if b[:8] == b"\x89PNG\r\n\x1a\n" and len(b) >= 24 and b[12:16] == b"IHDR":
        return struct.unpack(">II", b[16:24])
    return None


def _gif(b: bytes) -> tuple[int, int] | None:
    if b[:6] in (b"GIF87a", b"GIF89a") and len(b) >= 10:
        return struct.unpack("<HH", b[6:10])
    return None


def _webp(b: bytes) -> tuple[int, int] | None:
    if b[:4] != b"RIFF" or b[8:12] != b"WEBP" or len(b) < 30:
        return None
    chunk = b[12:16]
    if chunk == b"VP8X":
        w = int.from_bytes(b[24:27], "little") + 1
        h = int.from_bytes(b[27:30], "little") + 1
        return w, h
    if chunk == b"VP8L":
        bits = int.from_bytes(b[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if chunk == b"VP8 ":
        w, h = struct.unpack("<HH", b[26:30])
        return w & 0x3FFF, h & 0x3FFF
    return None


_SOF = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def _jpeg(b: bytes) -> tuple[int, int] | None:
    if b[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 9 < len(b):
        if b[i] != 0xFF:
            i += 1
            continue
        marker = b[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7 or marker == 0xFF:
            i += 1 if marker == 0xFF else 2
            continue
        (length,) = struct.unpack(">H", b[i + 2 : i + 4])
        if marker in _SOF:
            h, w = struct.unpack(">HH", b[i + 5 : i + 9])
            return w, h
        i += 2 + length
    return None


_SNIFFERS = (("image/png", _png), ("image/jpeg", _jpeg), ("image/gif", _gif), ("image/webp", _webp))


def load(data: bytes) -> Image:
    """Check one upload against config/llm.json limits and read its type and size from the bytes."""
    lim = config.llm()["images"]
    if len(data) > lim["max_bytes"]:
        raise ImageError("image_too_large", max_mb=lim["max_bytes"] // (1024 * 1024))
    for media_type, sniff in _SNIFFERS:
        if media_type not in lim["media_types"]:
            continue
        size = sniff(data)
        if size and size[0] > 0 and size[1] > 0:
            return Image(data, media_type, int(size[0]), int(size[1]))
    raise ImageError("image_type", allowed=", ".join(lim["media_types"]))


def load_all(blobs: list[bytes]) -> list[Image]:
    lim = config.llm()["images"]
    if len(blobs) > lim["max_count"]:
        raise ImageError("too_many_images", max=lim["max_count"])
    return [load(b) for b in blobs]


def model_size(width: int, height: int) -> tuple[int, int]:
    """The size the model resizes an image to before reading it (limits in config/llm.json).

    Box coordinates the model returns are pixels on this resized image.
    """
    tier = config.llm()["images"]["model_view"]
    edge, tokens, patch = tier["max_long_edge_px"], tier["max_visual_tokens"], tier["patch_px"]

    def fits(w: int, h: int) -> bool:
        return (
            math.ceil(w / patch) * patch <= edge
            and math.ceil(h / patch) * patch <= edge
            and math.ceil(w / patch) * math.ceil(h / patch) <= tokens
        )

    if fits(width, height):
        return width, height
    if height > width:
        h, w = model_size(height, width)
        return w, h
    aspect = width / height
    lo, hi = 1, width
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if fits(mid, max(round(mid / aspect), 1)):
            lo = mid
        else:
            hi = mid
    return lo, max(round(lo / aspect), 1)


def box_fraction(img: Image, box_px: list[float]) -> tuple[float, float, float, float] | None:
    """Model pixel box (x0, y0, x1, y1) on the resized image as fractions of the image, or None."""
    if len(box_px) != 4 or not all(isinstance(v, int | float) and math.isfinite(v) for v in box_px):
        return None
    w, h = model_size(img.width, img.height)
    x0, y0, x1, y1 = (float(v) for v in box_px)
    fx0, fx1 = sorted((min(max(x0 / w, 0.0), 1.0), min(max(x1 / w, 0.0), 1.0)))
    fy0, fy1 = sorted((min(max(y0 / h, 0.0), 1.0), min(max(y1 / h, 0.0), 1.0)))
    if fx0 >= fx1 or fy0 >= fy1:
        return None
    return (round(fx0, 4), round(fy0, 4), round(fx1, 4), round(fy1, 4))
