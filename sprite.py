from collections.abc import Mapping
from dataclasses import dataclass

from canvas import Color, Frame, Point, frozen


@dataclass(frozen=True)
class Character:
    walk: tuple[Frame, ...]
    idle: tuple[Frame, ...]
    flies: bool


def patched(frame: Frame, pixels: Mapping[Point, Color]) -> Frame:
    grid = [list(row) for row in frame]
    for (x, y), color in pixels.items():
        grid[y][x] = color
    return frozen(grid)
