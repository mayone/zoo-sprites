#!/usr/bin/env python3
import struct
import zlib
from collections.abc import Mapping, Sequence
from pathlib import Path

import gif
from canvas import SIDE, Color, Frame
from characters import CAST
from scene import LIGHT_PAGE
from sprite import Character
from turning import SIDE as CELL_SIDE
from turning import SHADED_CAST, TURNING_CAST, Turning, strip

PREVIEW_BACKGROUND = (128, 128, 128)
PREVIEW_SCALE = 4
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_RGB = 2
PNG_COMPRESSION = 9


def render(root: Path) -> None:
    for name, character in CAST.items():
        _write_gifs(root / "sprites" / name, character.walk, character.idle)
        # An animal with depth has the directions of its walk side by side in each frame
        for directory, cast in (("sprites3d", TURNING_CAST), ("sprites3d-shaded", SHADED_CAST)):
            with_depth = cast[name]
            _write_gifs(root / directory / name, strip(with_depth.walk), with_depth.idle)
    (root / "preview.png").write_bytes(preview(CAST))
    (root / "preview3d.png").write_bytes(preview_3d(TURNING_CAST))
    (root / "preview3d-shaded.png").write_bytes(preview_3d(SHADED_CAST, LIGHT_PAGE))


def _write_gifs(directory: Path, walk: Sequence[Frame], idle: Sequence[Frame]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "walk.gif").write_bytes(gif.encode(walk))
    (directory / "idle.gif").write_bytes(gif.encode(idle))


def preview(cast: Mapping[str, Character]) -> bytes:
    return _sheet([character.walk + character.idle for character in cast.values()], SIDE)


def preview_3d(cast: Mapping[str, Turning], background: Color = PREVIEW_BACKGROUND) -> bytes:
    """Each animal with depth in each direction of its walk, on its second walk frame."""
    return _sheet([[walk[1] for walk in with_depth.walk] for with_depth in cast.values()], CELL_SIDE, background)


def _sheet(lines: Sequence[Sequence[Frame]], side: int, background: Color = PREVIEW_BACKGROUND) -> bytes:
    """A line of frames for each character, each pixel enlarged on the background."""
    columns = max(len(frames) for frames in lines)
    rows: list[list[Color]] = []
    for frames in lines:
        for y in range(side):
            row: list[Color] = []
            for column in range(columns):
                pixels = frames[column][y] if column < len(frames) else (None,) * side
                for pixel in pixels:
                    row.extend([background if pixel is None else pixel] * PREVIEW_SCALE)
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
