#!/usr/bin/env python3
import struct
import zlib
from collections.abc import Mapping, Sequence
from pathlib import Path

import gif
from canvas import SIDE, Color
from characters import CAST
from sprite import Character

PREVIEW_BACKGROUND = (128, 128, 128)
PREVIEW_SCALE = 4
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_RGB = 2
PNG_COMPRESSION = 9


def render(root: Path) -> None:
    for name, character in CAST.items():
        directory = root / "sprites" / name
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "walk.gif").write_bytes(gif.encode(character.walk))
        (directory / "idle.gif").write_bytes(gif.encode(character.idle))
    (root / "preview.png").write_bytes(preview(CAST))


def preview(cast: Mapping[str, Character]) -> bytes:
    columns = max(len(character.walk) + len(character.idle) for character in cast.values())
    rows: list[list[Color]] = []
    for character in cast.values():
        frames = character.walk + character.idle
        for y in range(SIDE):
            row: list[Color] = []
            for column in range(columns):
                pixels = frames[column][y] if column < len(frames) else (None,) * SIDE
                for pixel in pixels:
                    row.extend([PREVIEW_BACKGROUND if pixel is None else pixel] * PREVIEW_SCALE)
            rows.extend([row] * PREVIEW_SCALE)
    return _png(rows)


def _png(rows: Sequence[Sequence[Color]]) -> bytes:
    raw = b"".join(b"\x00" + bytes(part for pixel in row for part in pixel) for row in rows)
    header = struct.pack(">IIBBBBB", len(rows[0]), len(rows), 8, PNG_RGB, 0, 0, 0)
    return (
        PNG_SIGNATURE
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", zlib.compress(raw, PNG_COMPRESSION))
        + _chunk(b"IEND", b"")
    )


def _chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


if __name__ == "__main__":
    render(Path(__file__).parent)
