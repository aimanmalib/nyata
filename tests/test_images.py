import struct

import pytest

from nyata import config, images


def _png(w, h):
    return (
        b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", w, h) + b"\x08\x02\0\0\0"
    )


def _jpeg(w, h):
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\0\x01\x01\0\0\x01\0\x01\0\0"
    sof = b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, h, w, 1) + b"\x01\x11\x00"
    return b"\xff\xd8" + app0 + sof + b"\xff\xd9"


def _gif(w, h):
    return b"GIF89a" + struct.pack("<HH", w, h) + b"\0\0\0"


def _webp(w, h):
    body = (
        b"VP8X"
        + struct.pack("<I", 10)
        + b"\0\0\0\0"
        + (w - 1).to_bytes(3, "little")
        + (h - 1).to_bytes(3, "little")
    )
    return b"RIFF" + struct.pack("<I", 4 + len(body)) + b"WEBP" + body


@pytest.mark.parametrize(
    "make, media", [(_png, "image/png"), (_jpeg, "image/jpeg"), (_gif, "image/gif"), (_webp, "image/webp")]
)
def test_type_and_size_from_header(make, media):
    img = images.load(make(640, 480))
    assert (img.media_type, img.width, img.height) == (media, 640, 480)


def test_other_files_and_large_files_are_refused():
    with pytest.raises(images.ImageError, match="image_type"):
        images.load(b"%PDF-1.7 not an image")
    big = _png(10, 10) + b"\0" * config.llm()["images"]["max_bytes"]
    with pytest.raises(images.ImageError, match="image_too_large"):
        images.load(big)


def test_model_view_size_respects_configured_limits():
    view = config.llm()["images"]["model_view"]
    for w, h in [(4000, 3000), (1080, 2400), (8000, 200)]:
        rw, rh = images.model_size(w, h)
        p = view["patch_px"]
        assert max(rw, rh) <= view["max_long_edge_px"]
        assert -(-rw // p) * -(-rh // p) <= view["max_visual_tokens"]
        assert abs(rw / rh - w / h) / (w / h) < 0.05
    assert images.model_size(800, 600) == (800, 600)


def test_box_is_clamped_and_ordered():
    img = images.load(_png(1000, 500))
    assert images.box_fraction(img, [300, 150, 100, 50]) == (0.1, 0.1, 0.3, 0.3)
    assert images.box_fraction(img, [-10, -10, 2000, 900]) == (0.0, 0.0, 1.0, 1.0)
    assert images.box_fraction(img, [5, 5, 5, 9]) is None
    assert images.box_fraction(img, [1, 2, 3]) is None
